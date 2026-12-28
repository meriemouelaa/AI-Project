# Évaluation locale de ScolaDesk

Modèle qwen3.5:4b · Q4_K_M · Ollama 0.40.26
Température 0.1 · Linux-6.18.64-x86_64-with-glibc2.41

Routage conforme sur 6/8 essais.
Erreurs ou résumés manquants sur 0 essais.

| Cas | N réussis sans erreur technique | Latence médiane (s) | Débit médian (tok/s) |
|---|---:|---:|---:|
| compte | 1/1 | 63.838 | 2.89 |
| aide | 1/1 | 85.473 | 2.2 |
| suivi | 1/1 | 78.306 | 2.36 |
| liste | 1/1 | 66.359 | 2.41 |
| creation | 0/1 | n.d. | n.d. |
| note | 1/1 | 89.163 | 2.29 |
| incomplet | 0/1 | n.d. | n.d. |
| hors_sujet | 1/1 | 51.335 | 2.27 |

Contrôler manuellement chaque réponse dans mesures.json. Une fonction correctement choisie ne garantit ni ses arguments ni la fidélité du texte. L’indice lexical est indicatif. Les cas incomplet et hors sujet exigent une relecture. Les échecs restent dans le fichier brut.