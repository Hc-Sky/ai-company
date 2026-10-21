# ADR 001 — Laboratoire local

Date : 20 octobre 2026.
Décision : appliquer le guide progressivement dans Documents/ai-company, avec des données fictives. Paperclip natif, version figée après consultation du registre npm. Données applicatives isolées dans .runtime. Docker, RAG et observabilité après validation du premier ticket.

Justification : valider une couche à la fois. Node 26.12.0 disponible ; Docker absent ; Python système 3.9.6 insuffisant pour le RAG.

Runtime et budget de modèle : à confirmer avant toute mission payante. Aucun appel modèle lancé par cette préparation. Phoenix préféré à Langfuse pour le pilote, sans installation à ce stade.

Retour arrière : arrêter le serveur lancé depuis ce projet ; conserver les données .runtime et retirer seulement les composants ajoutés. Aucun service externe à modifier.

La mise en production et la recette complète restent à réaliser.

Mise à jour : utilisateur a choisi Codex. Connexion ChatGPT constatée, aucune mission lancée. Paperclip 2026.1012.0 installé via npm local, dépendances verrouillées dans .runtime/paperclip-cli/package-lock.json. Le démarrage PostgreSQL est bloqué par shmget dans l’environnement automatisé.

## Reprise après lancement par l’utilisateur

Paperclip fonctionne désormais sur 127.0.0.1:3100. Une société Prestigious Yachting préexistante a été constatée ; le pilote fictif est installé séparément dans LAB-IA. Premier test Codex réussi, authentification ChatGPT héritée par l’adaptateur, protections conservées. Plafond expérimental configuré à 100 cents pour la société et pour chaque agent ; les consommations incluses dans l’abonnement sont non chiffrées et ce plafond ne mesure donc pas le quota ChatGPT. Aucun calendrier ni déclenchement périodique.

La version installée exige instructionsBundle/AGENTS.md pour les nouveaux agents, à la place de promptTemplate. Les profils ont été chargés par cette interface. L’espace de campagne doit être un dépôt Git pour l’adaptateur Codex ; un dépôt local a été initialisé après un échec de prévalidation.
