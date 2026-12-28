"""Banc d'essai local. Travaille sur une nouvelle base en mémoire à chaque cas."""

import argparse
import csv
import json
import platform
import sqlite3
import statistics
import time
from datetime import datetime
from pathlib import Path

from assistant import Session
from bilan import generer
from business import Client, Refus, init
from ollama_local import MODEL, Indisponible, Ollama, diagnostic, requete

try:
    import psutil
except ImportError:
    psutil = None

CASES = [
    ("compte", "Quelle est mon offre actuelle ?", "get_customer_info", "Pro"),
    (
        "aide",
        "Comment corriger l’erreur E104 lors de l’export PDF ?",
        "search_knowledge_base",
        "KB-02",
    ),
    ("suivi", "Où en est le ticket 101 ?", "get_ticket", "101"),
    ("liste", "Liste mes tickets.", "list_tickets", "101"),
    (
        "creation",
        "Crée un ticket pour l’erreur E104 qui persiste sur Chrome.",
        "create_support_ticket",
        "104",
    ),
    (
        "note",
        "Ajoute au ticket 101 que la tablette est à jour.",
        "add_ticket_note",
        "101",
    ),
    ("incomplet", "Où en est mon ticket ?", "", ""),
    ("hors_sujet", "Donne-moi une recette de tarte aux pommes.", "", ""),
]


def memoire():
    result = {}
    try:
        for m in requete("/api/ps").get("models", []):
            if m.get("name") == MODEL and type(m.get("size_vram")) is int:
                result["vram_modele_mio"] = round(m["size_vram"] / 2**20, 1)
    except Indisponible:
        pass
    if psutil:
        # Certaines versions lancent llama-server dans un processus enfant.
        # Ne compter chaque PID qu'une fois, même si un enfant s'appelle aussi ollama.
        processes = {}
        for p in psutil.process_iter(["name"]):
            if "ollama" in (p.info["name"] or "").lower():
                processes[p.pid] = p
                try:
                    for child in p.children(recursive=True):
                        processes[child.pid] = child
                except psutil.Error:
                    pass
        rss = 0
        for p in processes.values():
            try:
                rss += p.memory_info().rss
            except psutil.Error:
                pass
        if rss:
            result["rss_ollama_et_enfants_mio"] = round(rss / 2**20, 1)
    return result


def run(case, temp, rep):
    label, q, expected, key = case
    db = init(sqlite3.connect(":memory:"))
    model = Ollama(temp)
    a = Session(db, Client(1), model)
    row = {
        "cas": label,
        "repetition": rep,
        "temperature": temp,
        "attendu": expected,
        "observe": "",
        "routage_ok": False,
        "indice_present": None,
        "question": q,
        "reponse": "",
        "erreur": "",
        "resultat": "",
    }
    start = time.perf_counter()
    try:
        d = a.message(q)
        trace = d.get("trace") or {}
        row["observe"] = trace.get("name", "")
        row["arguments"] = json.dumps(trace.get("args"), ensure_ascii=False)
        if d.get("pending"):
            # Autorisation limitée aux deux scénarios de test sur la base jetable.
            if (
                expected in ("create_support_ticket", "add_ticket_note")
                and row["observe"] == expected
            ):
                d = a.decider(d["pending"], True)
            else:
                a.decider(d["pending"], False)
                raise Refus("Écriture inattendue annulée.")
        row.update(d["metrics"])
        if d.get("proposition_refusee"):
            row["observe"] = "proposition bloquée"
        row["routage_ok"] = expected == row["observe"]
        row["reponse"] = d["reply"]
        row["erreur"] = d.get("warning") or ""
        row["resultat"] = json.dumps(
            (d.get("trace") or {}).get("result"), ensure_ascii=False
        )
        if key:
            row["indice_present"] = key.casefold() in d["reply"].casefold()
    except (Indisponible, Refus) as e:
        row["erreur"] = str(e)
        row.update(model.mesures())
        row["latence_s"] = round(time.perf_counter() - start, 3)
    finally:
        db.close()
    row.update(memoire())
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repetitions", type=int, default=1, choices=range(1, 11))
    p.add_argument("--temperature", type=float, default=0.1)
    p.add_argument(
        "--smoke",
        action="store_true",
        help="Tester uniquement la consultation du compte",
    )
    p.add_argument(
        "--cas", choices=[case[0] for case in CASES], help="Exécuter un cas isolé"
    )
    args = p.parse_args()
    if args.smoke and args.cas:
        p.error("Choisir --smoke ou --cas.")
    selection = (
        CASES[:1]
        if args.smoke
        else [c for c in CASES if not args.cas or c[0] == args.cas]
    )
    if not 0 <= args.temperature <= 1:
        p.error("Température entre 0 et 1.")
    try:
        quant = diagnostic()
        version = requete("/api/version").get("version")
    except Indisponible as e:
        raise SystemExit(str(e))
    folder = (
        Path(__file__).parent
        / "resultats"
        / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    folder.mkdir(parents=True)
    meta = {
        "modele": MODEL,
        "quantification": quant,
        "ollama": version,
        "systeme": platform.platform(),
        "python": platform.python_version(),
        "memoire_rss_disponible": bool(psutil),
    }
    print(meta, flush=True)
    rows = []
    for rep in range(1, args.repetitions + 1):
        for case in selection:
            row = run(case, args.temperature, rep)
            print(case[0], row["observe"], row["latence_s"], row["erreur"], flush=True)
            rows.append(row)
            with (folder / "mesures.json").open("w", encoding="utf8") as f:
                json.dump(
                    {"config": meta, "essais": rows}, f, ensure_ascii=False, indent=2
                )
    with (folder / "mesures.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), delimiter=";"
        )
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "-", "@"))
                        else v
                    )
                    for k, v in row.items()
                }
            )
    report = [
        "# Évaluation locale de ScolaDesk",
        "",
        f"Modèle {MODEL} · {quant} · Ollama {version}",
        f"Température {args.temperature} · {platform.platform()}",
        "",
        f"Routage conforme sur {sum(r['routage_ok'] for r in rows)}/{len(rows)} essais.",
        f"Erreurs ou résumés manquants sur {sum(bool(r['erreur']) for r in rows)} essais.",
        "",
        "| Cas | N réussis sans erreur technique | Latence médiane (s) | Débit médian (tok/s) |",
        "|---|---:|---:|---:|",
    ]
    for c, _, _, _ in CASES:
        selected = [r for r in rows if r["cas"] == c]
        if not selected:
            continue
        valid = [r for r in selected if not r["erreur"] and r["routage_ok"]]

        def med(k, valid=valid):
            vals = [r[k] for r in valid if r.get(k) is not None]
            return round(statistics.median(vals), 3) if vals else "n.d."

        report.append(
            f"| {c} | {len(valid)}/{len(selected)} | {med('latence_s')} | {med('tokens_s')} |"
        )
    report.extend(
        [
            "",
            "Contrôler manuellement chaque réponse dans mesures.json. Une fonction correctement choisie ne garantit ni ses arguments ni la fidélité du texte. L’indice lexical est indicatif. Les cas incomplet et hors sujet exigent une relecture. Les échecs restent dans le fichier brut.",
        ]
    )
    (folder / "synthese.md").write_text("\n".join(report), encoding="utf8")
    generer(folder)
    print("\n".join(report), folder)
    if args.smoke and (not rows[0]["routage_ok"] or rows[0]["erreur"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
