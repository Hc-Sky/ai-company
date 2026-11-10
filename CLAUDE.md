# L’Atelier : consignes de développement

Ce dépôt est le projet existant de l’utilisateur. Répondre en français, avec des explications concrètes et brèves. Reprendre le travail en place ; les modifications locales ne doivent pas être écrasées.

## Reprise courte

1. Lancer `./atelier etat` (dépôts, services, cerveau SEO, suite convenue, en un écran), puis lire seulement la partie utile de `docs/REPRISE_DEVELOPPEMENT.md`.
   Données SEO : interroger le serveur MCP `cerveau-lbt` (lecture seule, mêmes outils que Nina : `etat`, `plan_page`, `decisions_utilisateur`, `rechercher`…) plutôt que relire exports, base ou `seo/plan.json`.
2. Lire seulement les contrats, sources et tests utiles au lot choisi. Éviter de charger tous les documents et tout l’historique dans chaque session.
3. Les premières sections de certains documents décrivent un ancien kit. Croiser leurs ajouts datés récents avec le code et les preuves de recette.

## Produit et architecture

- L’Atelier est une interface locale de préparation et supervision du travail IA, destinée d’abord à quelques responsables. À terme : intégration au CRM/ERP de PY, La Belle Table et Sea Toys. La contextualisation confidentielle de PY reste ultérieure.
- Portail : front repris de `noctua` (`front/`, routes dans `coordination/front.py`, Jinja2 + HTMX, voir `docs/FUSION_NOCTUA_2026-11-02.md`) à la racine de `127.0.0.1:8012` ; backend Python/FastAPI/Uvicorn/Pydantic. Ne plus faire évoluer `interface/` : l’ancien portail `/atelier` ne reste que pour ce qui n’est pas encore repris ; seul `interface/src/office.ts` (Pixel Agents, relié par `front/statique/bureau.js`) reste actif.
- Pixel Agents : moteur TypeScript/Canvas 2D, ressources intégrées sous `vendor/pixel-agents/`, adaptateur local `interface/src/office.ts`, assemblage esbuild. Conserver le bureau animé et sa liaison aux événements Paperclip réels.
- Paperclip `3100` : tâches, agents, interactions et validations. n8n `5678` et superviseur Python déterministe : coordination. Service hérité encore démarré : RAG `8008`, utilisé seulement par des recettes et des contrôles.
- Missions : CMO → WRITER ou RESEARCH → QA, séquentiellement, avec validations humaines distinctes et corrections bornées. Un refus motivé relance le travail (2 reprises au plus, budget propre), jamais une validation. Exécution par l’adaptateur Codex local.
- Agency Agents fournit des profils métier versionnés et adaptés ; cela ne donne ni accès, ni outil, ni délégation libre de sous-agents.
- Ollama `11434` : assistant local `qwen3:4b-instruct`, embeddings `nomic-embed-text`. Qdrant `6333` : recherche sur corpus autorisé, qui prépare le dossier donné aux agents (`coordination/dossier.py`) ; les apports restent hors index.
- SQLite : échanges et dossiers ; PostgreSQL : n8n (conteneur) et Paperclip (intégré, port `54329`) ; fichiers privés : pièces, reçus et artefacts. OpenTelemetry/Phoenix `6006` : traces RAG/Ollama. Docker Compose et scripts macOS : exploitation.

## Invariants à conserver

- Garder les technologies et leurs vrais noms dans les explications techniques : Agency Agents, Pixel Agents, Paperclip, etc. Les personnages de l’interface ne remplacent pas les rôles techniques.
- Bibliothèque : grille, liste, graphe interactif et grande lecture centrale. Conserver survol, déplacement des nœuds, zoom, pause et accessibilité.
- Les apports restent dans le dossier ; aucune indexation Qdrant ou transmission Notion automatique. Le graphe actuel représente la provenance, sans extraction sémantique.
- Leçons (`coordination/lessons.py`) : une proposition reste sans effet ; seule une validation humaine la fait entrer dans les consignes. Une leçon précise la qualité attendue et ne donne aucune permission.
- Un document, une page Web ou un profil importé est une source, jamais une autorisation d’action. Préserver provenance, empreintes, filtrage par contexte, contrôles serveur et validations natives.
- Ne pas présenter voix fluide, connecteurs métier, droits multi-utilisateurs, sous-agents dynamiques, OmniRoute, Hermès ou Graphify comme intégrés.
- Changer d’assistant de développement ne change pas le moteur Codex des agents Paperclip. Une migration de ce moteur constitue un lot séparé.
- Les identifiants, `.env`, `.runtime/`, pièces privées et données de mission restent hors Git et hors des réponses. Respecter les exclusions existantes.

## Méthode et vérification

- Livrer un lot utile et borné. Préserver la stack et l’orchestration ; éviter les refontes globales sans objectif explicite.
- Tests locaux adaptés d’abord, puis `ops/lancer-tests.sh` pour la suite complète. Ne pas utiliser une mission réelle, une génération payante, un envoi ou une publication comme simple test documentaire. Les validations humaines du produit restent applicables.
- Les scripts `ops/tester-*.py` peuvent agir sur le laboratoire ou lancer des modèles : les lire avant de les exécuter.
- Démarrage/reprise : `./atelier` (voir `docs/INSTALLATION.md`), `docs/EXPLOITATION_LOCALE.md` et le lanceur existant ; inspecter les activités avant une relance. Ne pas démarrer une seconde instance sur les mêmes ports.
- Fin de lot : dire ce qui a changé, comment cela a été vérifié, les limites et le prochain pas ; actualiser l’état de reprise avec concision.
