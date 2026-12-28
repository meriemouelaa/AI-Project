import http.client
import json
import sqlite3
import threading
import unittest
from unittest.mock import patch

from app import serveur
from assistant import Session
from business import (
    Client,
    Refus,
    get_ticket,
    init,
    list_tickets,
    schemas,
    search_knowledge_base,
    valider,
)
from ollama_local import Indisponible, Ollama, diagnostic
from simulation import CAS, Simulation

PROMPTS = list(CAS)


class Cas(unittest.TestCase):
    def setUp(self):
        self.db = init(sqlite3.connect(":memory:"))
        self.addCleanup(self.db.close)
        self.user = Client(1)
        self.s = Session(self.db, self.user, Simulation())

    def talk(self, i):
        return self.s.message(PROMPTS[i])

    def nb(self):
        return len(list_tickets(self.db, self.user)["tickets"])

    def test_suivi_incomplet_sans_lecture(self):
        proposition = {
            "tool_calls": [{"function": {"name": "get_customer_info", "arguments": {}}}]
        }
        with (
            patch.object(self.s.model, "chat", return_value=proposition),
            patch("assistant.valider") as verifier,
        ):
            r = self.talk(7)
            verifier.assert_not_called()
            self.assertTrue(r["proposition_refusee"])
            self.assertIsNone(r["trace"])
            self.assertIn("numéro", r["reply"])

    def test_precision_creation(self):
        # Le rappel de priorité ne doit pas forcer le choix de la fonction.
        with patch.object(
            self.s.model, "chat", return_value={"content": "Pouvez-vous préciser ?"}
        ) as chat:
            self.talk(3)
            messages, tools = chat.call_args.args
            self.assertIn("Priorité", messages[0]["content"])
            self.assertEqual(len(tools), 6)
            self.assertIsNone(self.s.pending)
            self.assertEqual(self.nb(), 2)
            self.talk(0)
            self.assertNotIn("Priorité", chat.call_args.args[0][0]["content"])

    def test_recherche(self):
        self.assertEqual(self.talk(0)["trace"]["result"]["articles"][0]["ref"], "KB-02")
        self.assertFalse(search_knowledge_base(self.db, self.user, "xyzzy")["articles"])

    def test_compte(self):
        self.assertEqual(self.talk(1)["trace"]["result"]["offre"], "Pro")

    def test_cloisonnement(self):
        self.assertEqual(self.talk(2)["trace"]["result"]["id"], 101)
        self.assertRaises(Refus, self.talk, 6)
        self.assertEqual(
            {x["id"] for x in self.talk(5)["trace"]["result"]["tickets"]}, {101, 102}
        )
        self.assertRaises(
            Refus,
            valider,
            self.db,
            self.user,
            "add_ticket_note",
            {"ticket_id": 103, "message": "Exemple"},
        )

    def test_resolu(self):
        self.assertRaises(
            Refus,
            valider,
            self.db,
            self.user,
            "add_ticket_note",
            {"ticket_id": 102, "message": "Exemple"},
        )

    def test_note(self):
        token = self.talk(4)["pending"]
        self.assertFalse(get_ticket(self.db, self.user, 101)["notes"])
        self.s.decider(token, True)
        self.assertEqual(len(get_ticket(self.db, self.user, 101)["notes"]), 1)

    def test_confirmation_unique(self):
        token = self.talk(3)["pending"]
        self.assertEqual(self.nb(), 2)
        self.assertRaises(Refus, self.s.decider, "faux", True)
        self.assertRaises(Refus, self.s.decider, token, 1)
        self.assertRaises(Refus, self.talk, 0)
        self.assertIn("#104", self.s.decider(token, True)["receipt"])
        self.assertRaises(Refus, self.s.decider, token, True)
        self.assertEqual(self.nb(), 3)

    def test_annulation(self):
        token = self.talk(3)["pending"]
        self.s.decider(token, False)
        self.assertRaises(Refus, self.s.decider, token, True)
        self.assertEqual(self.nb(), 2)

    def test_expiration(self):
        token = self.talk(3)["pending"]
        self.s.pending["expire"] = 0
        self.assertRaises(Refus, self.s.decider, token, True)
        self.assertEqual(self.nb(), 2)

    def test_lecture_seule(self):
        self.s.client = Client(1, False)
        self.assertEqual(len(schemas(self.s.client)), 4)
        self.assertRaises(Refus, self.talk, 3)
        self.assertEqual(self.nb(), 2)

    def test_revalidation(self):
        token = self.talk(3)["pending"]
        self.s.client = Client(1, False)
        self.assertRaises(Refus, self.s.decider, token, True)
        self.assertEqual(self.nb(), 2)

    def test_liste_blanche(self):
        for name, args in [
            ("delete_all", {}),
            ("get_customer_info", {"client_id": 2}),
            ("get_ticket", {"ticket_id": True}),
            ("get_ticket", {"ticket_id": "101"}),
            ("get_ticket", {"ticket_id": -1}),
            ("create_support_ticket", {"description": "x"}),
            ("search_knowledge_base", {}),
            ("search_knowledge_base", {"query": "x" * 125}),
        ]:
            with self.subTest(name=name, args=args):
                self.assertRaises(Refus, valider, self.db, self.user, name, args)

    def test_entree_vide(self):
        for q in ("  ", "a" * 601, None):
            self.assertRaises(Refus, self.s.message, q)

    def test_precision(self):
        self.assertIsNone(self.talk(7)["trace"])
        self.assertEqual(self.nb(), 2)

    def test_historique(self):
        for i in range(5):
            self.talk(1)
        self.assertEqual(len(self.s.history), 6)

    def test_panne_apres_commit(self):
        token = self.talk(3)["pending"]
        with patch.object(self.s.model, "chat", side_effect=Indisponible("Panne")):
            result = self.s.decider(token, True)
        self.assertIn("#104", result["receipt"])
        self.assertEqual(result["warning"], "Panne")
        self.assertEqual(self.nb(), 3)

    @patch("ollama_local.requete", side_effect=Indisponible("Absent"))
    def test_ollama_absent(self, fake):
        self.s.model = Ollama()
        self.assertRaises(Indisponible, self.talk, 1)
        self.assertEqual(self.nb(), 2)

    @patch("ollama_local.requete", return_value={"capabilities": ["completion"]})
    def test_sans_support_outils(self, fake):
        self.assertRaises(Indisponible, diagnostic)

    def test_appels_multiples(self):
        with patch.object(self.s.model, "chat", return_value={"tool_calls": [{}, {}]}):
            self.assertRaises(Refus, self.talk, 3)
        self.assertEqual(self.nb(), 2)

    @patch("ollama_local.requete")
    def test_cycle_ollama_simule(self, fake):
        stat = {"done": True, "eval_count": 10, "eval_duration": 500000000}
        fake.side_effect = [
            dict(
                stat,
                message={
                    "tool_calls": [
                        {"function": {"name": "get_customer_info", "arguments": {}}}
                    ]
                },
            ),
            dict(stat, message={"content": "Offre Pro"}),
        ]
        self.s.model = Ollama()
        result = self.talk(1)
        self.assertEqual(result["metrics"]["tokens_s"], 20)
        self.assertEqual(result["metrics"]["tokens"], 20)
        first, second = [call.args[1] for call in fake.call_args_list]
        self.assertEqual(len(first["tools"]), 6)
        self.assertNotIn("tools", second)
        self.assertEqual(second["messages"][-1]["role"], "tool")
        self.assertEqual(json.loads(second["messages"][-1]["content"])["offre"], "Pro")


class HTTP(unittest.TestCase):
    def test_api(self):
        with serveur(0, demo=True) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:

                def post(path, obj, origin=None):
                    with_connection = http.client.HTTPConnection(
                        "127.0.0.1", server.server_port, timeout=3
                    )
                    headers = {"Content-Type": "application/json"}
                    if origin:
                        headers["Origin"] = origin
                    with_connection.request("POST", path, json.dumps(obj), headers)
                    r = with_connection.getresponse()
                    data = json.load(r)
                    with_connection.close()
                    return r.status, data

                self.assertEqual(
                    post("/chat", {"message": PROMPTS[0]}, "https://example.com")[0],
                    403,
                )
                self.assertEqual(
                    post("/chat", {"message": PROMPTS[0], "client": 2})[0], 400
                )
                code, d = post("/chat", {"message": PROMPTS[3]})
                self.assertEqual(code, 200)
                self.assertEqual(
                    post("/decision", {"token": d["pending"], "accord": True})[0], 200
                )
                self.assertEqual(
                    post("/decision", {"token": d["pending"], "accord": True})[0], 400
                )
            finally:
                server.shutdown()
                thread.join()
                server.session.db.close()
