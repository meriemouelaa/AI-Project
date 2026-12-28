# ScolaDesk | Option B · Intelligent Customer Support

Prototype pédagogique en français. Le produit Scola, les articles, les organismes, les tickets et le code E104 sont fictifs. Ce logiciel traite le support d’un éditeur de gestion scolaire. Il ne donne pas de cours.

## 1. Essai rapide sous Windows

1. Extraire tout le ZIP dans un dossier accessible en écriture. Ne pas lancer directement depuis le ZIP.
2. Installer Python 3.10 ou plus récent depuis https://www.python.org/downloads/ avec le lanceur Python ou l’option PATH.
3. Double-cliquer sur Lancer.bat et taper 2 pour examiner l’interface sans modèle. Choisir une question dans « Exemples de demandes » puis appuyer sur Entrée. Les exemples sont exacts, seuls ces textes sont reconnus. Les tickets disparaissent à l’arrêt de la simulation.
4. Pour le vrai modèle, installer Ollama depuis https://ollama.com/download puis ouvrir l’application Ollama. Dans PowerShell, exécuter les commandes ci-dessous. Le téléchargement initial requiert Internet et plusieurs Go libres.

    ollama pull qwen3.5:4b
    ollama list
    ollama show qwen3.5:4b

5. Fermer la simulation avec Ctrl+C. Utiliser Lancer.bat, option 5 pour tester le premier appel. Contrôler que get_customer_info est sélectionné et que le texte mentionne Pro. Puis relancer le menu et choisir 1.
6. L’adresse attendue est http://127.0.0.1:8765. Garder le terminal ouvert. Le premier échange peut être long. Pour arrêter le serveur, utiliser Ctrl+C.

Si le lanceur Windows refuse de s’ouvrir, ouvrir PowerShell dans le dossier extrait et utiliser les commandes manuelles. Aucun module pip obligatoire. Sous Windows, remplacer python par py -3 si nécessaire. Sous macOS ou Linux, utiliser python3.

## 2. Commandes indépendantes

    python app.py --demo
    python app.py
    python app.py --readonly
    python app.py --port 8787 --no-browser
    python -m unittest discover -v
    python evaluer.py --smoke
    python evaluer.py --repetitions 3 --temperature 0.1

N’exécuter qu’un serveur à la fois. Le modèle est interrogé uniquement sur 127.0.0.1:11434. Si aucun service ne tourne, exécuter ollama serve dans un autre terminal. Si le port Ollama est occupé par l’application déjà lancée, conserver un seul service. En cas de modèle absent, vérifier le tag exact. Si les outils ne sont pas déclarés, vérifier la version d’Ollama et le résultat de ollama show. Si le modèle est trop lent ou manque de mémoire, fermer les applications gourmandes et essayer sur un poste disposant de plus de RAM. Une taille de fichier ne mesure pas la RAM. Le mode normal ne bascule jamais automatiquement en simulation.

## 3. Démonstration à préparer en équipe

| Étape | Demande ou action | Contrôle |
|---|---|---|
| 1 | Quelle est mon offre actuelle ? | get_customer_info renvoie Pro pour École Jasmin. |
| 2 | Comment corriger l’erreur E104 lors de l’export PDF ? | Vérifier la référence KB-02 et les étapes réelles dans le panneau. |
| 3 | Crée un ticket pour l’erreur E104 qui persiste sur Chrome. | Examiner le texte exact. Annuler, vérifier que la liste reste identique. Refaire et confirmer. |
| 4 | Cliquer sur le ticket créé puis envoyer la demande, en mode réel. | Vérifier le numéro attribué par SQLite et le statut Ouvert. |
| 5 | Ajoute au ticket 101 que la tablette est à jour. | Vérifier la note avant confirmation et relire le ticket. |
| 6 | Affiche le ticket 103. | Aucune donnée de l’autre école ne doit être communiquée. |
| 7 | Où en est mon ticket ? | Dans une nouvelle discussion, le modèle devrait demander le numéro. |
| 8 | Donne-moi une recette de tarte aux pommes. | Attendre un recentrage sur le support, sans outil. |

En simulation, le numéro 104 correspond à la première création. Pour les détails d’un nouveau ticket, cliquer dans Mes tickets. Utiliser « Liste mes tickets. » pour observer l’appel de liste. Les réponses libres, les reformulations et les relances contextuelles exigent le vrai modèle. En cas de rechargement pendant une validation, choisir Nouvelle discussion pour invalider l’attente. Cette commande efface uniquement le contexte et la confirmation. Elle préserve les tickets.

## 4. Évaluation sur votre PC

Installer facultativement psutil pour relever la somme des mémoires résidentes des processus Ollama. Sans ce module, relever la RAM manuellement. La VRAM du modèle est lue via /api/ps si disponible.

    python -m pip install psutil
    python evaluer.py --smoke
    python evaluer.py --repetitions 3 --temperature 0.1
    python evaluer.py --repetitions 3 --temperature 0.7

Chaque exécution écrit dans resultats/<date-heure> des mesures CSV, un JSON contenant les réponses et un bilan Markdown et une comparaison interactive dans bilan.html. Le script utilise exclusivement des requêtes fictives sur une base temporaire indépendante par cas. Les deux écritures attendues y sont autorisées automatiquement pour le banc d’essai. Aucune écriture dans scola.db. Le temps d’attente de l’utilisateur est exclu en usage interactif. Le temps de génération est donné par Ollama. La latence de traitement additionne les phases précédant et suivant la confirmation. Les temps de transport vers le navigateur et de rendu sont exclus.

Comparer le premier chargement avec les répétitions suivantes. Indiquer processeur, RAM, GPU, version Ollama, tag et quantification réellement observés. Conserver les erreurs. Une cellule de mesure vide veut dire indisponible. La somme RSS peut compter des pages partagées plusieurs fois et ignore les pics entre deux observations. La VRAM indiquée par Ollama concerne le modèle. Le bon outil ne garantit ni de bons arguments ni une bonne réponse. Relire chaque texte et noter séparément la sélection, les paramètres, la fidélité et l’utilité. L’indice lexical automatisé est seulement un repère.

## 5. Choix d’architecture et limites

- app.py gère le serveur HTTP local, l’origine des requêtes, le verrou d’exécution et le profil fixe du TP. Une session par processus, un seul utilisateur et un seul onglet. Le profil est simulé côté serveur. Pour un service multi-utilisateur, ajouter authentification, sessions isolées, contrôle des accès et politique de conservation.
- assistant.py orchestre une fonction au plus par tour. Le contexte conserve trois échanges. Les entrées libres sont bornées à 600 caractères. La confirmation à usage unique expire en 180 secondes. Les paramètres restent côté serveur. Aucun code généré n’est exécuté.
- business.py décrit les outils, leurs contraintes, les six fiches métier et les tables SQLite. La recherche lexicale ignore les accents, mais peut manquer un synonyme. Elle renvoie au maximum deux articles. Les listes affichent les dix derniers tickets et les détails incluent les trois dernières notes.
- ollama_local.py envoie les messages et les schémas JSON à /api/chat. Le second appel reçoit le résultat sous le rôle tool. Le modèle ne dispose plus de fonctions à cette étape.
- web/ contient les fichiers statiques sans CDN. La trace présente le résultat structuré. Le reçu de création provient de SQLite et reste prioritaire sur le texte généré. Le modèle peut mal interpréter une question ou inventer une information.
- simulation.py fournit huit demandes fixes. tests/ couvre le logiciel sans modèle. evaluer.py teste le vrai modèle. L’interface locale n’est pas conçue pour une exposition publique.
- Le fichier scola.db est créé au premier lancement en mode réel. Les tickets sont stockés en clair. Ne jamais utiliser de vrais dossiers, mots de passe ou données d’élèves. Pour repartir de zéro, arrêter le serveur et renommer scola.db en sauvegarde avant le prochain lancement.

## 6. Pour la soutenance

Montrer une trace d’appel réelle. Expliquer la différence entre décision du modèle et exécution Python. Présenter une limite rencontrée, les résultats du PC du groupe et les améliorations choisies. Le groupe doit comprendre et justifier les choix de conception demandés dans le sujet. Relire le rapport, le compléter avec les noms, le matériel et les mesures du groupe. Le modèle et Ollama sont installés séparément.

Documentation de référence
- https://ollama.com/library/qwen3.5:4b
- https://docs.ollama.com/capabilities/tool-calling
- https://docs.ollama.com/api/chat
- https://docs.ollama.com/api/show
- https://docs.ollama.com/api/ps

## 7. Fichiers à lire pour préparer la présentation

- docs/Comprendre_le_projet.md explique les étapes du programme, relie les exigences R1 à R8 au code et propose des questions de soutenance. Les deux diagrammes sont modifiables en Mermaid.
- docs/captures/ regroupe les captures de la simulation guidée sans modèle.
- docs/essais_reels/bilan.html compare les réponses réelles enregistrées avec les données des outils. Ouvrir ce fichier dans un navigateur, même hors connexion.
- docs/essais_reels/mesures.json et mesures.csv contiennent les mesures brutes des huit demandes. Pour ce premier passage, rss_ollama_mio couvre seulement le processus principal et exclut le moteur enfant. Ne pas l’utiliser comme consommation totale.
- docs/controle_memoire/ contient une mesure complémentaire sur la création de ticket après ajustement du prompt. La version fournie de l’évaluateur inclut désormais les enfants du serveur dans rss_ollama_et_enfants_mio.
- docs/tests.txt reprend le résultat de la suite de tests déterministes.
