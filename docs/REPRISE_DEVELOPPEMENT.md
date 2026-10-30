# Reprise du développement de L’Atelier

Passation au 30 octobre 2026. **Cette page fait foi pour l’état et les priorités** ; voir d’abord « État au 30 octobre, après passation ». Elle résume l’état vérifié dans le dépôt et les décisions utilisateur, sans garantir que chaque service tourne actuellement.

## Point de départ

- Dépôt local : `/Users/webmarketing/Documents/ai-company`.
- Dépôt privé : https://github.com/Hc-Sky/ai-company.
- Dernier commit constaté : `b103791`, amélioration des interactions du graphe. Vérifier à nouveau au démarrage.
- Le schéma FigJam et ses sources ont été ajoutés ensuite ; au moment de cette passation, ils sont encore non suivis par Git. Les préserver, avec les nouveaux fichiers de passation.
- Claude Code 2.1.314 est installé. Son statut local indique une connexion `claude.ai` ; cela ne vérifie pas le quota restant. Aucun modèle Claude n’a été lancé pour cette passation.

## Livré et à préserver

Le socle local relie L’Atelier, Paperclip, n8n, le superviseur, Codex, Ollama, Qdrant et Phoenix. Les missions documentaires ont cadrage, questions, autorisation de production, production, QA, validation finale et révision. Les benchmarks engagent RESEARCH ; analyse et contenu engagent WRITER.

Le bureau utilise réellement le moteur Pixel Agents avec un adaptateur Paperclip. Les mouvements de travail reflètent des événements confirmés ; le repos est décoratif. Les profils sélectionnés de Agency Agents sont versionnés. Le spécialiste SEO adapté est porté par WRITER ; aucun audit SEO complet n’est lançable dans ce pilote.

L’assistant écrit local prépare des dossiers persistants. La bibliothèque accepte des apports contrôlés, dont ZIP, documents et notes/liens, avec états de lecture et extraits. Elle fournit vignettes, liste, graphe et lecteur central. Le dernier retour utilisateur valide les interactions du graphe : survol, déplacement, voisins réactifs, épinglage, zoom et pause.

Les nouveaux apports ne sont pas versés automatiquement dans Qdrant ou Notion. Le graphe relie les objets et sources connus ; il ne produit pas un graphe sémantique extrait des documents. Distinguer fichiers sources, base vectorielle, historique conversationnel et état des missions.

## Dernier travail : schéma d’architecture

L’utilisateur veut un grand schéma connecté, technique, similaire à son exemple FigJam, avec les rôles d’agents ET les vrais outils. Il a refusé une présentation en multiples panneaux et une simplification qui effaçait Agency Agents ou Pixel Agents.

- Tableau créé dans Hugo’s team : https://www.figma.com/board/Cn1wBP2bptPstsfqkULTec?node-id=11-146.
- Sources : `docs/SCHEMA_GLOBAL_ATELIER_2026-10-30.md` et `.mmd` ; aperçu : `docs/assets/schema-global-atelier-2026-10-30.png`.
- Les composants de stack et leurs connexions ont été enregistrés. Le quota du connecteur Figma Starter a ensuite bloqué de dernières retouches visuelles. L’aperçu correspond au dernier état effectivement enregistré ; ne pas affirmer que les dernières retouches ont réussi.
- Le tableau utilisateur d’origine n’a pas été modifié. Les connexions Figma et autres outils de l’assistant précédent ne se transmettent pas automatiquement à Claude Code.
- Ajout ultérieur demandé par l’utilisateur : légende latérale éditable, réalisée et vérifiée directement dans Chrome malgré le quota du connecteur. Panneau `19:285` ; aperçu `docs/assets/schema-legende-figma-2026-10-30.jpg`. Elle explique traits gris, dépendances bleues, cible en pointillés violets, validations or, groupes et sens des flèches.

## Reprendre la feuille de route

*Recommandation antérieure au cadrage du 30 octobre, remplacée par l’ordre ci-dessous.* L’étape utile recommandée avant ce détour explicatif était une première mission réelle d’architecture SEO utilisant les nouveaux apports, de la préparation au résultat contrôlé et relu. Les composants et tests d’import existent ; la production réelle de ce parcours reste à éprouver. Cette recommandation ne constitue pas une validation de lancement déjà recueillie : préparer les sources et passer par les validations natives.

Après cette preuve : rendu structuré lisible et révisable ; supervision commune des projets/missions/routines ; dialogue de suivi ; premier connecteur Notion et routine métier qualifiée. La contextualisation de PY et les droits d’entreprise restent ultérieurs. Préserver le bureau Pixel et la bibliothèque dans cette progression.

Ne pas repartir sur une nouvelle interface ou changer toute l’architecture uniquement pour reprendre le développement. Au premier échange, fournir un état bref, identifier le lot pertinent et continuer selon la demande de l’utilisateur.

## État au 30 octobre, après passation

Préparation de cette mission sur la branche `preparation-mission-seo` : passation commitée (`52b3a8f`). La sauvegarde couvre désormais `.runtime/assistant` ; recette [restauration-019](recettes/restauration-019.json) réussie. Modifications encore non commitées. Critères et préalables : [CRITERES_MISSION_SEO_LBT_2026-10-30.md](CRITERES_MISSION_SEO_LBT_2026-10-30.md). Audit : [AUDIT_SYSTEME_2026-10-30.md](AUDIT_SYSTEME_2026-10-30.md). Vision élargie, verdict Hermès, voix, interface et ordre révisé : [CADRAGE_VISION_ET_HERMES_2026-10-30.md](CADRAGE_VISION_ET_HERMES_2026-10-30.md) ; la mission SEO n’est plus la priorité immédiate. Aucun cadrage lancé.

Assainissement du même jour : Python Homebrew et verrou des versions, `.gitignore`, `ops/lancer-tests.sh`, schéma corrigé. Tout cela reste non commité.

Installation en une commande : `./atelier install` et `stack.json`, voir [INSTALLATION.md](INSTALLATION.md). Validée à neuf dans une machine Ubuntu jetable (`ops/tester-installation-linux.sh`) et sur le laboratoire réel. Non éprouvés : une mission réelle sous Linux, une installation à neuf sous macOS, une vraie restauration sur une autre machine.

**Ordre en vigueur :** (1) FileVault et copie hors machine, à la main de l’utilisateur ; (2) maquette navigable avec essai vocal ; (3) essai Hermès ; (4) veille et audit récurrents ; (5) cadrage PY et ERP, puis premier connecteur en lecture ; (6) hébergement, comptes et droits.

**En attente de l’utilisateur :** entretiens sur les journées types, état réel de l’ERP (un collaborateur y travaille peut-être), moyens à chiffrer.

## Lectures ciblées

| Sujet | Source |
| --- | --- |
| Cap produit | `docs/CAP_PRODUIT_SUPERVISION_DONNEES_METIERS_2026-10-29.md` |
| Feuille de route | `docs/FEUILLE_ROUTE_SOCLE.md`, surtout ses derniers ajouts datés |
| Bibliothèque et graphe | `docs/BIBLIOTHEQUE_VISUELLE_2026-10-30.md` |
| Imports | `docs/APPORTER_DU_CONTEXTE.md`, `docs/CONTRAT_APPORTS_CONTEXTE.md` |
| Pilote SEO | `docs/PILOTE_PREPARATION_SEO.md` ; son paragraphe final sur les imports précède leur livraison |
| Missions et capacités | `docs/MISSIONS_REUTILISABLES.md`, `docs/CATALOGUE_CAPACITES.md` |
| Assistant et exploitation | `docs/ASSISTANT_ECRIT_LOCAL.md`, `docs/EXPLOITATION_LOCALE.md` |
| Moteurs de développement | `docs/OMNIROUTE_DEVELOPPEMENT_2026-10-29.md`, état historique à revérifier |

Sources de code : `coordination/portal.py`, `coordination/missions.py`, `coordination/workspaces.py`, `coordination/assistant.py`, `coordination/library.py`, `coordination/context_inputs.py`, `coordination/professions.py`, `interface/`, `rag/`, `observability/` et `infra/`.

Les tests locaux sont dans `tests/`. Choisir les cas liés à la modification et vérifier leur fonctionnement avant de lancer des scripts système. Le développement avec Claude Code utilise son accès Claude ; le moteur des missions Paperclip reste Codex tant qu’un lot distinct ne le modifie pas.
