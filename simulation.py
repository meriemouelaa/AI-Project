"""Scénarios prédéfinis pour la démonstration hors modèle."""

import json

from business import Refus
from ollama_local import Ollama

CAS = {
    "Comment corriger l’erreur E104 lors de l’export PDF ?": (
        "search_knowledge_base",
        {"query": "E104 export PDF"},
    ),
    "Quelle est mon offre actuelle ?": ("get_customer_info", {}),
    "Où en est le ticket 101 ?": ("get_ticket", {"ticket_id": 101}),
    "Crée un ticket pour l’erreur E104 qui persiste sur Chrome.": (
        "create_support_ticket",
        {"description": "Erreur E104 persistante lors de l’export PDF sur Chrome."},
    ),
    "Ajoute au ticket 101 que la tablette est à jour.": (
        "add_ticket_note",
        {"ticket_id": 101, "message": "La tablette est à jour."},
    ),
    "Liste mes tickets.": ("list_tickets", {}),
    "Affiche le ticket 103.": ("get_ticket", {"ticket_id": 103}),
    "Où en est mon ticket ?": (None, {}),
}


class Simulation(Ollama):
    def chat(self, messages, tools=None):
        last = messages[-1]
        if tools is not None:
            if last["content"] not in CAS:
                raise Refus("Simulation guidée. Utilisez l’un des exemples proposés.")
            name, args = CAS[last["content"]]
            if not name:
                return {"content": "Quel est le numéro de votre ticket ?"}
            return {"tool_calls": [{"function": {"name": name, "arguments": args}}]}
        data = json.loads(last["content"])
        name = last["tool_name"]
        if name == "search_knowledge_base":
            a = data["articles"][0]
            text = a["solution"] + " (" + a["ref"] + ")"
        elif name == "get_customer_info":
            text = f"{data['nom']} utilise l’offre {data['offre']}. État du compte : {data['etat']}."
        elif name == "list_tickets":
            text = "\n".join(
                f"#{r['id']} · {r['description']} — {r['statut']}"
                for r in data["tickets"]
            )
        elif name == "get_ticket":
            text = f"Ticket #{data['id']} — {data['description']}. Statut : {data['statut']}."
        elif name == "add_ticket_note":
            text = f"La note a été ajoutée au ticket #{data['id']}."
        else:
            text = f"Votre ticket #{data['id']} est ouvert. Vous pourrez le retrouver dans Mes tickets."
        return {"content": text}
