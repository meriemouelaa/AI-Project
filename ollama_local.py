"""Adaptateur HTTP pour un seul modèle local autorisé."""

import http.client
import json
import urllib.error
import urllib.request

MODEL = "qwen3.5:4b"
BASE = "http://127.0.0.1:11434"


class Indisponible(Exception):
    pass


def requete(route, body=None, timeout=5):
    req = urllib.request.Request(
        BASE + route,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            req, timeout=timeout
        ) as r:
            data = json.load(r)
        if not isinstance(data, dict) or data.get("error"):
            raise ValueError
        return data
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise Indisponible("Modèle absent. Lancez ollama pull " + MODEL) from None
        raise Indisponible(
            f"Erreur Ollama {e.code}. Vérifiez la version, les outils et la mémoire disponible."
        ) from None
    except TimeoutError:
        raise Indisponible(
            "Délai dépassé. Réessayez avec une demande plus courte."
        ) from None
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        raise Indisponible(
            "Ollama indisponible. Ouvrez Ollama sur ce PC puis réessayez."
        ) from None


def diagnostic():
    info = requete("/api/show", {"model": MODEL}, 15)
    if "tools" not in (info.get("capabilities") or []):
        raise Indisponible(
            "Outils non déclarés. Vérifiez Ollama et le modèle " + MODEL + "."
        )
    return (info.get("details") or {}).get("quantization_level") or "inconnue"


class Ollama:
    def __init__(self, temperature=0.1):
        self.temperature = temperature
        self.stats = []

    def chat(self, messages, tools=None):
        body = {
            "model": MODEL,
            "messages": messages,
            "stream": False,
            "think": False,
            "options": {
                "temperature": self.temperature,
                "num_ctx": 8192,
                "num_predict": 420,
            },
        }
        if tools is not None:
            body["tools"] = tools
        data = requete("/api/chat", body, 180)
        self.stats.append(
            {
                k: data.get(k)
                for k in (
                    "eval_count",
                    "eval_duration",
                    "prompt_eval_count",
                    "load_duration",
                )
            }
        )
        msg = data.get("message")
        if (
            not data.get("done")
            or not isinstance(msg, dict)
            or data.get("done_reason") == "length"
        ):
            raise Indisponible(
                "Réponse incomplète du modèle. Reformulez votre demande."
            )
        return {
            "role": "assistant",
            "content": msg.get("content") or "",
            "tool_calls": msg.get("tool_calls", []),
        }

    def mesures(self):
        if not self.stats:
            return {}

        def total(k):
            values = [s[k] for s in self.stats]
            return sum(values) if all(type(v) is int for v in values) else None

        n = total("eval_count")
        ns = total("eval_duration")
        return {
            "appels": len(self.stats),
            "tokens": n,
            "tokens_entree": total("prompt_eval_count"),
            "tokens_s": round(n * 1e9 / ns, 2) if n is not None and ns else None,
            "chargement_ns": total("load_duration"),
        }
