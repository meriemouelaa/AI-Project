"""Opérations métier déterministes et schémas exposés à Ollama."""

import re
import sqlite3
import unicodedata
from dataclasses import dataclass


class Refus(Exception):
    """Erreur contrôlée, affichable sans divulguer de données internes."""


@dataclass(frozen=True)
class Client:
    id: int
    ecriture: bool = True


ARTICLES = [
    (
        "KB-01",
        "Connexion au compte",
        "mot passe login code acces identifiant connexion authentification",
        "Sur la page de connexion, choisissez « Mot de passe oublié ». Saisissez l’adresse du compte et ouvrez le dernier lien reçu. Vérifiez les indésirables. Ne transmettez jamais votre mot de passe.",
    ),
    (
        "KB-02",
        "Export PDF bloqué",
        "exporter export pdf e104 bulletin erreur104 impression imprimer telecharger",
        "Dans Bulletins, sélectionnez la classe et le trimestre. Ouvrez Aperçu, puis Exporter en PDF. Si E104 persiste, vérifiez que toutes les notes sont validées. Précisez le trimestre et le navigateur dans le ticket.",
    ),
    (
        "KB-03",
        "Import de la liste des élèves",
        "csv importer import liste eleve eleves encodage colonne",
        "Dans Élèves, choisissez Importer et téléchargez le modèle CSV. Conservez les en-têtes, utilisez UTF-8 et un point-virgule comme séparateur. Vérifiez l’aperçu avant validation.",
    ),
    (
        "KB-04",
        "Synchronisation des présences",
        "presence presences absences absent synchroniser synchronisation retard hors ligne",
        "Vérifiez la connexion. Dans Présences, ouvrez la file d’attente puis sélectionnez Synchroniser. Ne supprimez pas les données locales tant qu’une saisie reste en attente.",
    ),
    (
        "KB-05",
        "Accès enseignant",
        "enseignant professeur permission permissions role invitation droits",
        "Un administrateur ouvre Équipe, puis Invitations. Il choisit le rôle Enseignant et lui affecte les classes concernées. L’enseignant accepte ensuite le lien reçu.",
    ),
    (
        "KB-06",
        "Offres du logiciel",
        "abonnement prix offre offres formule forfait tarif standard pro fonctionnalites",
        "Standard inclut les classes, les présences et les bulletins. Pro ajoute les imports groupés et les rapports multi-sites. Consultez le responsable commercial pour un tarif.",
    ),
]


def texte(value, maximum=600, minimum=1):
    if (
        not isinstance(value, str)
        or not minimum <= len(value.strip()) <= maximum
        or len(value) > maximum
    ):
        raise Refus(f"Texte attendu entre {minimum} et {maximum} caractères.")
    if any(
        unicodedata.category(c) in {"Cs", "Cf", "Cc"} and c not in "\n\t\r"
        for c in value
    ):
        raise Refus("Caractère de contrôle refusé.")
    return value.strip()


def init(db):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS clients(id INTEGER PRIMARY KEY, nom TEXT, offre TEXT, etat TEXT);
    CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY AUTOINCREMENT,
      client INTEGER REFERENCES clients(id), description TEXT, statut TEXT,
      date TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, ticket INTEGER REFERENCES tickets(id),
      message TEXT, date TEXT DEFAULT CURRENT_TIMESTAMP);
    INSERT OR IGNORE INTO clients VALUES(1,'École Jasmin','Pro','Actif'),(2,'École Atlas','Standard','Actif');
    INSERT OR IGNORE INTO tickets(id,client,description,statut,date) VALUES
    (101,1,'Synchronisation des présences sur tablette','En cours','2026-12-20 09:10:00'),
    (102,1,'Invitation du responsable pédagogique','Résolu','2026-12-21 14:30:00'),
    (103,2,'Import des élèves du groupe B','Ouvert','2026-12-22 13:00:00');
    """)
    return db


def get_customer_info(db, client):
    row = db.execute(
        "SELECT nom,offre,etat FROM clients WHERE id=?", (client.id,)
    ).fetchone()
    if not row:
        raise Refus("Compte indisponible.")
    return dict(row)


def mots(text):
    plain = (
        unicodedata.normalize("NFKD", text.casefold())
        .encode("ascii", "ignore")
        .decode()
    )
    return set(re.findall("[a-z0-9]{3,}", plain)) - {
        "des",
        "les",
        "une",
        "mon",
        "mes",
        "sur",
        "pour",
        "avec",
        "est",
        "dans",
        "pas",
        "comment",
        "erreur",
        "compte",
        "acces",
    }


def search_knowledge_base(db, client, query):
    keys = mots(query)
    scores = []
    for ref, title, keywords, body in ARTICLES:
        value = len(keys & mots(title + " " + keywords))
        if value:
            scores.append((value, {"ref": ref, "titre": title, "solution": body}))
    scores.sort(key=lambda item: -item[0])
    return {"articles": [item[1] for item in scores[:2]]}


def list_tickets(db, client):
    rows = db.execute(
        "SELECT id,description,statut,date FROM tickets WHERE client=? ORDER BY id DESC LIMIT 10",
        (client.id,),
    )
    return {"tickets": [dict(r) for r in rows]}


def get_ticket(db, client, ticket_id):
    row = db.execute(
        "SELECT id,description,statut,date FROM tickets WHERE id=? AND client=?",
        (ticket_id, client.id),
    ).fetchone()
    if not row:
        raise Refus("Ticket introuvable ou accès refusé.")
    notes = db.execute(
        "SELECT message,date FROM notes WHERE ticket=? ORDER BY id DESC LIMIT 3",
        (ticket_id,),
    )
    return {**dict(row), "notes": [dict(r) for r in notes]}


def create_support_ticket(db, client, description):
    cur = db.execute(
        "INSERT INTO tickets(client,description,statut) VALUES(?,?,'Ouvert')",
        (client.id, description),
    )
    return get_ticket(db, client, cur.lastrowid)


def add_ticket_note(db, client, ticket_id, message):
    if get_ticket(db, client, ticket_id)["statut"] == "Résolu":
        raise Refus("Ce ticket est résolu. Ouvrez un nouveau ticket si nécessaire.")
    db.execute("INSERT INTO notes(ticket,message) VALUES(?,?)", (ticket_id, message))
    return get_ticket(db, client, ticket_id)


# Le registre fermé sert à la fois de liste blanche et de contrat avec le modèle.
@dataclass(frozen=True)
class Outil:
    fn: object
    description: str
    champs: tuple = ()
    ecriture: bool = False


REGISTRE = {
    x.fn.__name__: x
    for x in (
        Outil(
            get_customer_info,
            "Lire le nom, l’offre et l’état du compte courant uniquement.",
        ),
        Outil(
            search_knowledge_base,
            "Chercher une procédure ou une offre par mots clés français, ex. E104 PDF.",
            ("query",),
        ),
        Outil(list_tickets, "Lister mes dix derniers tickets."),
        Outil(
            get_ticket,
            "Lire un ticket précis et ses trois dernières notes.",
            ("ticket_id",),
        ),
        Outil(
            create_support_ticket,
            "Demander la création d’un ticket sur demande explicite avec un incident précis.",
            ("description",),
            True,
        ),
        Outil(
            add_ticket_note,
            "Demander l’ajout d’une note à mon ticket existant sur demande explicite.",
            ("ticket_id", "message"),
            True,
        ),
    )
}
CHAMPS = {"query": (2, 120), "description": (8, 320), "message": (3, 250)}


def schemas(client):
    result = []
    for name, op in REGISTRE.items():
        if op.ecriture and not client.ecriture:
            continue
        props = {}
        for k in op.champs:
            if k == "ticket_id":
                props[k] = {"type": "integer", "minimum": 1, "maximum": 999999999}
            else:
                low, high = CHAMPS[k]
                props[k] = {"type": "string", "minLength": low, "maxLength": high}
        result.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": op.description,
                    "parameters": {
                        "type": "object",
                        "properties": props,
                        "required": list(props),
                        "additionalProperties": False,
                    },
                },
            }
        )
    return result


def valider(db, client, name, args):
    if not isinstance(name, str) or name not in REGISTRE:
        raise Refus("Fonction non autorisée.")
    op = REGISTRE[name]
    if op.ecriture and not client.ecriture:
        raise Refus("Profil en lecture seule.")
    if not isinstance(args, dict) or set(args) != set(op.champs):
        raise Refus("Paramètres manquants ou inattendus.")
    valid = {}
    for k, v in args.items():
        if k == "ticket_id":
            if type(v) is not int or not 1 <= v <= 999999999:
                raise Refus("Numéro de ticket invalide.")
            if get_ticket(db, client, v)["statut"] == "Résolu" and op.ecriture:
                raise Refus("Ticket déjà résolu.")
            valid[k] = v
        else:
            low, high = CHAMPS[k]
            valid[k] = texte(v, high, low)
    return op, valid
