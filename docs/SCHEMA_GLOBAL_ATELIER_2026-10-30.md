# Architecture technique de L’Atelier

État documentaire au 30 octobre 2026. Diagramme fonctionnel des composants et des échanges, destiné à expliquer le système. Il ne constitue pas un schéma de déploiement en microservices ni un contrôle de disponibilité en direct.

[Ouvrir le schéma éditable dans FigJam](https://www.figma.com/board/Cn1wBP2bptPstsfqkULTec?node-id=11-146).

![Architecture technique de L’Atelier](assets/schema-global-atelier-2026-10-30.png)

La source du diagramme est conservée dans [SCHEMA_GLOBAL_ATELIER_2026-10-30.mmd](SCHEMA_GLOBAL_ATELIER_2026-10-30.mmd). Correction du 30 octobre : la source et le tableau ci-dessous mentionnent désormais le PostgreSQL de Paperclip ; l’aperçu et FigJam ne sont pas encore alignés. Les annotations techniques et la légende sont éditables dans FigJam. Le tableau de référence utilisateur n’a pas été modifié.

## Lecture

Une légende éditable a été ajoutée à droite du schéma depuis l’interface Chrome, après blocage du connecteur par son quota. [Ouvrir le panneau de légende](https://www.figma.com/board/Cn1wBP2bptPstsfqkULTec?node-id=19-285).

![Schéma et légende latérale dans FigJam](assets/schema-legende-figma-2026-10-30.jpg)

- Traits pleins : fonctions et parcours actuellement implémentés.
- Pointillés violets : architecture cible, sans activation implicite de capacités.
- Losanges or : approbation de production et validation du livrable.
- Liaisons bleues : dépendances techniques existantes entre les fonctions et leurs services locaux.
- Noms des agents : rôles techniques CMO, WRITER, RESEARCH et QA ; les personnages de l’interface sont volontairement omis.

Précisions du panneau : le trait gris représente un flux fonctionnel actuel ; le trait bleu une dépendance à un modèle, une base ou un service, sans ordre chronologique implicite. Les pointillés violets représentent la cible à développer ou qualifier. Un cadre coloré regroupe les fonctions sans mesurer leur avancement. Un lien sans flèche indique une association, notamment entre profil et agent. La flèche va de celui qui transmet ou sollicite vers celui qui reçoit ou intervient.

## Distinctions techniques

### Stack vérifiée dans le dépôt

| Couche | Technologies utilisées | Rôle |
| --- | --- | --- |
| Portail L’Atelier | HTML, CSS, JavaScript | Bureau, assistant, dossier et bibliothèque |
| Bureau animé | Pixel Agents : TypeScript, Canvas 2D ; assemblage esbuild | Moteur et ressources tiers intégrés, adaptateur Paperclip local |
| API et superviseur | Python, FastAPI, Uvicorn, Pydantic ; port 8012 | Session locale, sources, décisions et transitions contrôlées |
| Pilotage des agents | Paperclip ; port 3100 | Tâches, agents, interactions humaines et exécutions |
| Coordination | n8n ; port 5678 | Déclenchement et contrôle des parcours |
| Profils métier | Agency Agents, sélection et adaptation versionnées | Références de recherche, synthèse, QA et SEO |
| Exécution des missions | Adaptateur Codex local | Rôles CMO, WRITER, RESEARCH et QA |
| Modèles locaux | Ollama ; port 11434 | `qwen3:4b-instruct` pour le chat, `nomic-embed-text` pour les embeddings |
| Recherche vectorielle | Pipeline Python et Qdrant ; port 6333 | Recherche sur le corpus autorisé |
| Persistance | SQLite, PostgreSQL et fichiers locaux | Conversations/dossiers ; base n8n (conteneur) et données de référence de Paperclip (PostgreSQL intégré, port 54329) ; originaux/reçus/artefacts |
| Services hérités | Python, FastAPI ; ports 8008, 8010, 8011 | RAG, campagne et benchmark : démarrés par défaut, utilisés seulement par des workflows désactivés, des recettes et des contrôles. Le portail appelle `rag.catalogues` directement |
| Observabilité | OpenTelemetry, export OTLP HTTP, Phoenix ; port 6006 | Traces RAG et Ollama |
| Exploitation | Docker Desktop, Docker Compose, scripts macOS | Conteneurs, volumes, démarrage et reprise |
| Versionnement | Git et GitHub | Code, profils, contrats, règles, tests et documentation |

Pixel Agents est intégré par son moteur, ses personnages et ses déplacements. Le serveur autonome, les terminaux et les hooks Claude du produit amont ne sont pas activés. Le portail utilise une interface HTML/CSS/JavaScript et l’adaptateur TypeScript local ; l’ensemble de l’interface React du dépôt amont n’a pas été adopté.

Références tierces conservées : [Pixel Agents](https://github.com/pixel-agents-hq/pixel-agents), révision `b1bafd02896d90d83457266575a1e8e5011ce997` ; [Agency Agents](https://github.com/msitarzewski/agency-agents), révision `4e3ac3ca6604c75113f52c695dbddcc7af928b46`. Le schéma représente les versions intégrées au dépôt, pas les dernières versions amont.

Le superviseur est déterministe. n8n coordonne les contrôles et Paperclip conserve les tâches, agents et validations. Le moteur documentaire exécute les rôles de manière séquentielle : CMO, puis WRITER ou RESEARCH, puis QA. Les corrections sont bornées. Ce fonctionnement n’est pas une délégation libre de sous-agents ; celle-ci est placée dans la cible et exige qualification des métiers, des outils et des droits.

L’assistant conversationnel utilise localement Ollama avec `qwen3:4b-instruct`. Les agents de mission utilisent l’adaptateur Codex local. Le profil SEO adapté est exécuté par le rôle WRITER ; il ne qualifie pas un audit SEO complet. Les profils Agency Agents sont des instructions versionnées, sans création automatique d’accès ou d’outils.

Les nouveaux apports sont conservés dans des dossiers privés puis figés dans les entrées de la mission. Ils ne sont ni indexés automatiquement dans Qdrant ni transférés vers Notion. Le corpus autorisé dispose d’une recherche vectorielle avec embeddings `nomic-embed-text` via Ollama et stockage Qdrant. Le graphe de la bibliothèque représente les relations enregistrées et leur provenance ; il n’extrait pas encore les entités sémantiques.

SQLite conserve échanges et dossiers ; PostgreSQL sert n8n ; les fichiers privés conservent originaux, reçus et livrables. Phoenix trace le parcours RAG / Ollama. Git / GitHub versionnent le code, les profils, les contrats, les tests et la documentation, sans les fichiers privés des missions.

Le socle reste local pour un opérateur. Les connecteurs métier, la voix fluide, les routines d’entreprise, les droits multi-utilisateurs et l’intégration au futur ERP sont des cibles. OmniRoute, Hermès et Graphify ne sont pas présentés comme intégrés. La recette SEO avec les nouveaux imports reste à éprouver sur une production réelle.

## Sources du projet

- [Cap produit et architecture cible](CAP_PRODUIT_SUPERVISION_DONNEES_METIERS_2026-10-29.md)
- [Moteur de missions](MISSIONS_REUTILISABLES.md)
- [Catalogue des capacités](CATALOGUE_CAPACITES.md)
- [Assistant écrit local](ASSISTANT_ECRIT_LOCAL.md)
- [Préparation SEO](PILOTE_PREPARATION_SEO.md)
- [Ajout de contexte](APPORTER_DU_CONTEXTE.md)
- [Bibliothèque et graphe](BIBLIOTHEQUE_VISUELLE_2026-10-30.md)
- [Configuration des services](../infra/compose.yaml)
- [Intégration Pixel Agents](../vendor/pixel-agents/UPSTREAM.txt)
- [Adaptateur du bureau](../interface/src/office.ts)
- [Assemblage du moteur Pixel](../interface/build/build.mjs)
- [Profils Agency Agents importés](../vendor/agency-agents/MANIFEST.json)
- [Serveur du portail](../coordination/portal.py)

Le schéma simplifie les branches de questions et de correction afin de préserver une lecture globale. Les contrats et le code restent les sources de vérité pour les conditions exactes de chaque transition.
