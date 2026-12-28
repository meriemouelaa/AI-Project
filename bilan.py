"""Version HTML autonome des mesures. Aucun accès réseau ni nouveau calcul par IA."""

import json
import statistics
from html import escape
from pathlib import Path

STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#f5f7f6;color:#183537;font:16px/1.55 'Segoe UI',Arial,sans-serif}
header{padding:36px 0 26px;background:#123e39;color:white}
.wrap{width:min(1060px,92%);margin:auto}
header b{color:#d3f5ae;letter-spacing:.1em;font-size:12px}
h1{font-size:clamp(26px,4vw,42px);letter-spacing:-.04em;margin:10px 0}
header p{color:#d0e1db;margin:8px 0}
h2{font-size:21px;line-height:1.35;margin:4px 0 20px}
h3{font-size:13px;color:#286453;letter-spacing:.03em;margin:18px 0 7px}
main{padding:24px 0 50px}
article,.scroll{background:#fff;border:1px solid #d9e4df;border-radius:14px;margin:18px 0;overflow:hidden}
article{padding:24px;scroll-margin-top:12px}
article:target{border-color:#438562}
.scroll{overflow:auto}
table{width:100%;font-size:14px;text-align:left;border-collapse:collapse;white-space:nowrap}
th,td{padding:12px 16px;border-bottom:1px solid #e5ece9}
th{background:#e4f0e8}tr:last-child td{border:0}
tr:hover td{background:#f2f9f4}
a{color:#125b4d;font-weight:600}
small,.help{color:#506564;font-size:14px}
.columns{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.columns>*{min-width:0}
pre,.answer{white-space:pre-wrap;overflow-wrap:anywhere;margin:0;padding:15px;border-radius:8px}
pre{background:#f1f5f3;font:13px/1.6 Consolas,monospace}
.answer{background:#ecf5ee}
.bad{color:#a83b1c}.good{color:#17644f}
footer{margin-top:18px;display:flex;justify-content:space-between;gap:20px;font-size:14px}
@media(max-width:740px){.columns{grid-template-columns:1fr;gap:4px}article{padding:16px}}
@media print{body{background:white}article{break-inside:avoid}.scroll{overflow:visible}th,td{padding:6px;font-size:10px}footer a{display:none}}
"""


def generer(folder):
    folder = Path(folder)
    data = json.loads((folder / "mesures.json").read_text(encoding="utf-8"))
    cfg, rows = data["config"], data["essais"]
    if not rows:
        return

    def e(t):
        return escape(str(t if t is not None else "n.d."))

    def valeur(n):
        return e(n).replace(".", ",")

    median = statistics.median(r["latence_s"] for r in rows)
    count = sum(r["routage_ok"] for r in rows)
    tables = []
    articles = []
    for i, r in enumerate(rows, 1):
        status = (
            '<b class="good">Conforme</b>'
            if r["routage_ok"]
            else '<b class="bad">À revoir</b>'
        )
        actual = e(r["observe"] or ("Indéterminé" if r["erreur"] else "Aucun outil"))
        expected = e(r["attendu"] or "Aucun outil")
        tables.append(f"""
        <tr><td><a href="#cas{i}">{i:02} · {e(r["cas"])}</a></td>
        <td>{actual}</td><td>{status}</td><td>{valeur(r["latence_s"])}</td>
        <td>{e(r.get("tokens"))}</td><td>{valeur(r.get("tokens_s"))}</td></tr>""")
        raw = json.loads(r["resultat"] or "null")
        evidence = (
            e(json.dumps(raw, ensure_ascii=False, indent=2))
            if raw is not None
            else "Aucun résultat métier."
        )
        err = f'<p class="bad">{e(r["erreur"])}</p>' if r["erreur"] else ""
        articles.append(f"""
        <article id="cas{i}">
        <small>ESSAI {i:02} &nbsp; / &nbsp; TEMPÉRATURE {valeur(r["temperature"])} &nbsp; / &nbsp; PASSAGE {e(r["repetition"])}</small>
        <h2>{e(r["question"])}</h2>
        <div>Outil attendu <strong>{expected}</strong> &nbsp; · &nbsp; Outil observé <strong>{actual}</strong></div>
        <div class="columns">
        <section><h3>Résultat de la fonction Python</h3><pre>{evidence}</pre></section>
        <section><h3>Réponse affichée</h3><p class="answer">{e(r["reponse"] or "Aucune réponse.")}</p>{err}</section>
        </div><footer><span>{e(r.get("appels"))} appel(s) &nbsp; · &nbsp; {e(r.get("tokens_entree"))} tokens en entrée &nbsp; · &nbsp;
        {e(r.get("tokens"))} tokens en sortie &nbsp; · &nbsp; {valeur(r["latence_s"])} s</span>
        <a href="#index">Retour au tableau</a></footer></article>""")
    score = f"Choix conformes · {count} / {len(rows)}"
    html = f"""<!doctype html><html lang="fr"><head>
    <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ScolaDesk · Essais du modèle</title><style>{STYLE}</style></head>
    <body><header><div class="wrap"><b>SCOLADESK &nbsp; / &nbsp; ÉVALUATION LOCALE</b>
    <h1>Les réponses du modèle à l’épreuve des données</h1>
    <p>{e(cfg["modele"])} &nbsp; · &nbsp; {e(cfg["quantification"])} &nbsp; · &nbsp; Ollama {e(cfg["ollama"])} &nbsp; · &nbsp; Python {e(cfg["python"])}</p>
    </div></header><main class="wrap" id="index">
    <h2>{score} &nbsp; · &nbsp; Latence médiane de {valeur(round(median, 1))} s</h2>
    <p>Ouvrez un cas pour comparer le résultat de la fonction avec la réponse du modèle. La conformité porte sur le choix d’appeler ou non la fonction attendue. Vérifiez les données et la formulation avant de conclure sur la qualité.</p>
    <div class="scroll"><table><thead><tr><th>Cas</th><th>Fonction observée</th><th>Choix</th><th>Durée (s)</th><th>Tokens</th><th>Tok/s</th></tr></thead>
    <tbody>{"".join(tables)}</tbody></table></div>
    <p class="help">Mesures enregistrées sur des comptes fictifs. Chaque cas démarre sans historique sur une base indépendante. Le temps de confirmation humaine est exclu. Le débit ne comprend que la génération. La médiane porte sur tous les essais, erreurs comprises.</p>
    {"".join(articles)}</main></body></html>"""
    (folder / "bilan.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    import sys

    generer(sys.argv[1])
