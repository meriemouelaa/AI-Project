"""Serveur local pour un seul poste de TP. Ne pas exposer sur un réseau."""

import argparse
import json
import sqlite3
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import Session
from business import Client, Refus, get_customer_info, init, list_tickets
from ollama_local import MODEL, Indisponible, Ollama, diagnostic
from simulation import CAS, Simulation

ROOT = Path(__file__).resolve().parent
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


class Handler(BaseHTTPRequestHandler):
    def send_data(self, data, code=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        host = "127.0.0.1:" + str(self.server.server_port)
        return (
            self.headers.get("Host") == host
            and self.headers.get("Origin", "http://" + host) == "http://" + host
        )

    def do_GET(self):
        if not self.allowed():
            return self.send_data({}, 403)
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self.send_data((ROOT / "web" / name).read_bytes(), mime=mime)
        if self.path == "/status":
            s = self.server
            data = {
                "demo": s.demo,
                "model": MODEL,
                "examples": list(CAS),
                "readonly": not s.session.client.ecriture,
            }
            if not s.demo:
                try:
                    data["quant"] = diagnostic()
                except Indisponible as e:
                    data["error"] = str(e)
            return self.send_data(data)
        if self.path == "/account":
            with self.server.lock:
                a = self.server.session
                return self.send_data(
                    {
                        **get_customer_info(a.db, a.client),
                        **list_tickets(a.db, a.client),
                    }
                )
        self.send_data({}, 404)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type() != "application/json":
            return self.send_data({}, 403)
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 8192:
                raise ValueError
            obj = json.loads(self.rfile.read(size))
            if not isinstance(obj, dict):
                raise TypeError
        except (ValueError, TypeError, RecursionError):
            return self.send_data({"error": "Requête invalide."}, 400)
        if not self.server.lock.acquire(blocking=False):
            return self.send_data({"error": "Une opération est déjà en cours."}, 429)
        try:
            a = self.server.session
            if self.path == "/chat" and set(obj) == {"message"}:
                data = a.message(obj["message"])
            elif self.path == "/decision" and set(obj) == {"token", "accord"}:
                data = a.decider(obj["token"], obj["accord"])
            elif self.path == "/reset" and not obj:
                a.history.clear()
                a.pending = None
                data = {"ok": True}
            else:
                raise Refus("Requête non autorisée.")
            if self.server.demo:
                data.pop("metrics", None)
            self.send_data(data)
        except Refus as e:
            self.send_data({"error": str(e)}, 400)
        except Indisponible as e:
            self.send_data({"error": str(e)}, 503)
        except sqlite3.Error:
            self.send_data(
                {
                    "error": "Base indisponible. Consultez vos tickets avant de réessayer."
                },
                500,
            )
        finally:
            self.server.lock.release()


def serveur(port=8765, demo=False, readonly=False):
    s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    s.lock = threading.Lock()
    s.demo = demo
    db = init(
        sqlite3.connect(
            ":memory:" if demo else ROOT / "scola.db", check_same_thread=False
        )
    )
    s.session = Session(db, Client(1, not readonly), Simulation() if demo else Ollama())
    return s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--demo", action="store_true")
    p.add_argument("--readonly", action="store_true")
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()
    with serveur(args.port, args.demo, args.readonly) as s:
        url = "http://127.0.0.1:" + str(s.server_port)
        print("ScolaDesk", "SIMULATION" if s.demo else MODEL, url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            s.session.db.close()


if __name__ == "__main__":
    main()
