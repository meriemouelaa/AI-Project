# Comprendre et présenter ScolaDesk

## 1. Le problème en une minute

Un établissement utilise Scola pour gérer ses classes et ses bulletins. Le responsable rencontre une erreur E104 lors d’un export. Il a besoin d’une procédure exploitable, puis d’un dossier de suivi si le problème persiste. La procédure est commune à toutes les écoles. Le ticket, en revanche, appartient à un compte précis.

L’objectif est de relier ces deux besoins dans une conversation en français. Le modèle interprète la formulation du client et propose une fonction. L’application contrôle ses paramètres, applique les droits et interroge les données. La réponse finale doit rester vérifiable dans l’interface.

## 2. Exemple de bout en bout

Commencer par « Comment corriger l’erreur E104 lors de l’export PDF ? ».

1. Le navigateur envoie un objet JSON contenant uniquement le message à la route locale POST /chat.
2. Le serveur construit les messages de contexte et une liste de schémas d’outils. Les deux fonctions d’écriture sont absentes du profil en lecture seule.
3. Ollama reçoit la requête POST /api/chat sur le port 11434. Le modèle peut produire une réponse directe ou une liste tool_calls.
4. Dans ce cas, l’appel attendu est search_knowledge_base. Un argument possible est {"query":"E104 export PDF"}. Les mots exacts peuvent varier.
5. Python contrôle la fonction et ses paramètres, normalise les accents et compte les mots clés communs avec les fiches du produit.
6. La fiche KB-02 mentionne la classe, le trimestre, l’aperçu et la vérification des notes. Le texte fourni par l’outil reste accessible à l’écran.
7. Python ajoute le message assistant qui contient l’appel et le message tool qui contient le résultat. Une deuxième inférence reformule les données en français.

Pour « Crée un ticket pour l’erreur E104 qui persiste sur Chrome », la quatrième étape propose create_support_ticket. Le programme conserve le plan côté serveur et renvoie un jeton temporaire au navigateur. La confirmation contient seulement le jeton et un booléen. Aucun champ métier ne peut être remplacé au moment du clic. Le serveur vérifie les droits une seconde fois et valide la transaction SQLite avant de demander le résumé.

## 3. Diagramme d’architecture modifiable

```mermaid
flowchart TD
    U["Navigateur"] --> A["Serveur Python local"]
    A --> S["Session et historique"]
    S --> O["Client REST Ollama"]
    O --> M["Qwen 3.5 4B"]
    S --> V["Contrôles et confirmation"]
    V --> K["Fiches de dépannage"]
    V --> D["SQLite"]
```

## 4. Diagramme de séquence modifiable

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Python
    participant M as Ollama
    participant D as SQLite
    C->>P: Demande de création
    P->>M: Messages et schémas des outils
    M-->>P: create_support_ticket et arguments
    P->>P: Vérifier nom, droits et description
    P-->>C: Afficher le texte proposé
    alt Confirmation valide
        C->>P: Accepter
        P->>P: Consommer le jeton et revérifier les droits
        P->>D: Insérer le ticket
        D-->>P: Numéro et statut
        P->>M: Ajouter le résultat métier
        M-->>P: Résumer en français
        P-->>C: Afficher le résumé et le reçu
    else Annulation
        C->>P: Refuser
        P-->>C: Aucune écriture
    end
```

## 5. Organisation des données

| Table | Champs essentiels | Rôle |
|---|---|---|
| clients | id, nom, offre, etat | Le serveur choisit le client 1 pour la séance. |
| tickets | id, client, description, statut, date | La clé client référence le propriétaire. |
| notes | id, ticket, message, date | Chaque note appartient à un ticket accessible au client. |

Une école peut avoir plusieurs tickets. Un ticket peut contenir plusieurs notes. La vérification du propriétaire s’effectue avant la lecture des notes. Les clés étrangères SQLite sont activées à l’ouverture de la connexion.

## 6. Comment retrouver chaque exigence du sujet

| Exigence | Emplacement | Preuve à présenter |
|---|---|---|
| R1 · Modèle local | ollama_local.py | Montrer ollama list, ollama show qwen3.5:4b et ollama ps pendant un échange. |
| R2 · Interface | web/ | Saisir une demande, développer la trace, confirmer ou annuler. |
| R3 · Communication | Ollama.chat | Montrer le corps JSON et les paramètres de POST /api/chat. |
| R4 · Prompt dynamique | Session.message | Comparer les outils du profil normal et ceux du profil en lecture seule. |
| R5 · Réponses | Session._terminer et web/app.js | Comparer le reçu et la formulation du modèle. |
| R6 · Contexte | Session.memoriser | Essayer « Et son statut ? » après avoir cité le ticket 101. Vérifier quel numéro est transmis. |
| R7 · Erreurs | ollama_local.py et tests/ | Montrer le comportement quand Ollama ne répond pas et quand le ticket est inaccessible. |
| R8 · Évaluation | evaluer.py et bilan.py | Lire les mesures et comparer deux réponses aux résultats vérifiés. |
| Option B | REGISTRE et valider dans business.py | Montrer six fonctions dont deux écritures protégées. |

## 7. Questions possibles du jury

**Pourquoi passer par Ollama ?**  
Il charge et exécute le modèle, puis expose une API locale. L’application envoie des messages et des descriptions d’outils. Elle récupère une proposition ou un texte. Le modèle est téléchargé une première fois. L’application n’utilise aucune API d’inférence externe.

**Pourquoi deux appels ?**  
Avant la première inférence, le modèle ignore ce que contient SQLite. Il choisit l’action. Après l’exécution, une seconde inférence permet de rédiger la réponse à partir du résultat. Une salutation peut se contenter d’une inférence.

**Que se passe-t-il si le modèle invente une fonction ?**  
La proposition est rejetée avant exécution. Le registre contient des références explicites vers six fonctions Python. Les paramètres supplémentaires sont refusés et aucun code arbitraire n’est interprété.

**Une réponse peut-elle être fausse malgré un bon appel ?**  
Oui. Le modèle peut choisir le bon outil et mal résumer le résultat. Pour E104, la vérification des notes est une étape de diagnostic. Elle ne prouve pas à elle seule la cause du problème. L’interface permet de consulter la fiche.

**Comment la température intervient-elle ?**  
La valeur 0,1 favorise une rédaction relativement stable. Pour étudier sa variabilité, garder les autres paramètres et les questions identiques, effectuer plusieurs passages à 0,1 puis à 0,7 et comparer les choix de fonctions, les paramètres et les formulations.

**Que veut dire tokens par seconde ?**  
Si un appel génère 20 tokens en 4 secondes et le second 40 en 10 secondes, le débit global de génération est de 60 / 14, soit environ 4,29 tokens/s. Exemple de calcul fictif. La latence totale inclut aussi le chargement, le traitement du contexte et l’exécution métier.

**Quelles sont les limites ?**  
Le profil est fixé pour une seule personne. La recherche par mots clés peut manquer un synonyme. Le modèle peut choisir un mauvais outil ou produire une réponse trop affirmative. Le système ne gère qu’une fonction par tour. La mémoire conversationnelle est courte et le processeur peut être lent. Pour un déploiement réel, il faudrait notamment authentifier les utilisateurs, séparer les sessions et protéger les données.

## 8. Préparation de la démonstration

Précharger le modèle avec le test court, garder le bilan enregistré accessible et choisir un seul incident à suivre. Montrer d’abord le chemin normal puis une annulation et un refus d’accès. Si le modèle met trop longtemps à répondre, commenter le résultat enregistré en indiquant clairement qu’il provient d’un essai antérieur. Distinguer les captures du mode simulation des réponses réellement générées.

## 9. Analyse critique du premier passage réel

| Demande | Ce que montre le test | Interprétation |
|---|---|---|
| Offre | La réponse cite École Jasmin et Pro. | Conforme au compte 1. |
| Erreur E104 | La réponse cite KB-02 et les étapes de vérification. | L’assistant se montre trop affirmatif sur la cause. La procédure recommande de vérifier les notes. |
| Ticket 101 | Le modèle donne le statut En cours, la date et l’absence de notes. | Cohérent avec le dossier d’essai. |
| Liste | Les tickets 102 et 101 sont affichés avec leurs statuts. | Le ticket 103 de l’autre école reste absent. |
| Création | Le modèle a choisi la recherche documentaire au premier passage. | Le prompt a été complété pour distinguer l’ouverture d’un dossier d’une demande de dépannage. Consulter le réessai séparé. |
| Ajout de note | Le message sur la tablette figure bien dans le résultat du ticket 101. | L’écriture est vérifiée. Le commentaire sur l’absence de référence KB est inutile. |
| Suivi sans numéro | Le modèle a demandé le numéro après une consultation superflue du profil. | Une garde a été ajoutée dans Session.message pour certaines demandes de suivi sans historique ni numéro. Le test automatisé reproduit la proposition fautive sans lire de données. |
| Hors sujet | Le modèle refuse la demande de recette et réoriente vers le support. | Aucun outil appelé. |

Le score de sélection initial est de 6/8. Ne pas mélanger le nouvel essai ciblé avec cette série. Pour reproduire le contrôle de création séparément, exécuter `python evaluer.py --cas creation`. Pour contrôler l’effet de la protection sur le suivi, utiliser `python evaluer.py --cas incomplet`. L’évaluateur signale une proposition bloquée même si la réponse finale est utile. La mesure porte sur la décision initiale du modèle.

Le réessai avec le prompt ajusté a bien produit create_support_ticket. Le résultat de SQLite indique le ticket 104 au statut Ouvert. Cette exécution a duré 99,323 s sur le processeur de test. Les mesures du nouveau passage sont conservées à part dans docs/controle_memoire. Le résultat de la série initiale reste inchangé.
