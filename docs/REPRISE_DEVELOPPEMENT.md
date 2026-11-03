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

Fusionné dans `main` (PR n° 1) : sauvegarde couvrant `.runtime/assistant`, Python Homebrew et versions figées, tests automatiques GitHub, audit ([AUDIT_SYSTEME_2026-10-30.md](AUDIT_SYSTEME_2026-10-30.md)), cadrage de la vision ([CADRAGE_VISION_ET_HERMES_2026-10-30.md](CADRAGE_VISION_ET_HERMES_2026-10-30.md)) et installation `./atelier install` ([INSTALLATION.md](INSTALLATION.md)). Installation validée à neuf sur Ubuntu jetable (`ops/tester-installation-linux.sh`) et sur le laboratoire réel. Non éprouvés : mission réelle sous Linux, installation à neuf sous macOS, vraie restauration sur une autre machine. La mission SEO n’est plus prioritaire ; ses [critères](CRITERES_MISSION_SEO_LBT_2026-10-30.md) restent valables.

**Question ouverte de l’utilisateur (30 octobre) :** Paperclip est employé comme registre : agents en pause, enchaînement par le superviseur, hiérarchie sans effet, aucun recrutement ni délégation entre agents. Le réseau coupé des commandes semble incompatible avec la délégation native. Proposition en attente d’accord et de plafond : essai comparatif dans une entreprise Paperclip séparée, sur la veille technique, sans données privées ni connecteur.

**Priorité décidée par l’utilisateur (30 octobre) : un portail propre et compréhensible avant toute mission.** Première passe faite, restes et décisions : [AUDIT_INTERFACE_2026-10-30.md](AUDIT_INTERFACE_2026-10-30.md).

**Remodelage (fusionné dans `main`, PR n° 3 et 4) :** page Mission unique et assistant lisant les documents livrés. Restent : réponses sur l’activité, correction ciblée d’un résultat, alerte de décision, coût en clair.

**Nettoyage (2 novembre) :** services 8010 et 8011 retirés (code, lanceurs, exports de workflows, tests) et CSS mort supprimé, avec rendu comparé dans Chrome. Les workflows `Q8nChainDemo001AB` et `LbtBenchmark001A` restent désactivés dans la base n8n et visent des ports fermés. RAG 8008 reste démarré.

**Finitions (fusionnées dans `main`, PR n° 5 et 6) :** Bureau Pixel Agents en pyramide (`layout()` de `interface/src/office.ts`) : Direction, Cadrage, puis Recherche, Rédaction, Qualité ; Studio UX et Développement vides, marqués « à recruter ». La pyramide est un plan : les missions restent séquentielles et la hiérarchie Paperclip sans effet. Au repos, cycle décoratif (`atRest`) : poste, pas dans sa pièce, salle de pause avec « z z » ; travail, relais, demandes et relectures passent avant. Retour sur Équipe : positions, cycle et fiche ouverte restaurés depuis `sessionStorage`, le temps de l'onglet. Bibliothèque en trois rayons : Reçu de vous (apports), Rendu par les agents (cadrage, livrable, contrôle, état de contrôle affiché), Mémoire (catalogue autorisé, qui ne se remplit pas seul). Joindre un fichier reste sur la page de mission, dossier en brouillon seulement.

**Front (2 novembre) :** décision de l’utilisateur : le front repart de [noctua](https://github.com/LemonProg/noctua), son projet de contenu Instagram pour HNC, consultable en lecture seule (aucun envoi vers ce dépôt). Nouveau front dans `front/` et `coordination/front.py`, à la racine du portail ; `/atelier` ne reste que pour le graphe et l’assistant, à reprendre. Bureau Pixel Agents intégré à `/agents`. Suivi en direct : page de mission, alertes sur toutes les pages, fil d’activité sur l’Accueil. Refus jusqu’à la leçon éprouvé en réel sur LAB-96. **Reprise après refus** (2 novembre) : un refus motivé relance seul la production et le contrôle, ou le cadrage, deux fois au plus, avec un budget propre, puis revient à la validation humaine. **À éprouver :** une vraie reprise et l’application d’une leçon, LAB-96 attend ce test. Reprise et leçon éprouvées en réel sur LAB-96. **Réduction du contexte** (2 novembre, `coordination/dossier.py`, réglages dans `dossier-policy.json`, mode `complet` pour revenir en arrière) : dossier préparé avec les meilleurs extraits Qdrant sur tout le corpus, contrôle centré sur le livrable, reprises centrées sur ce qui change. **À mesurer :** une vraie mission, à comparer à LAB-92 (384 629 tokens) et LAB-96 (761 552 hors reprise), et la qualité du résultat. Sujets suivants, dans l’ordre de l’utilisateur : livrables visuels, puis capacités des agents (lecture des outils, développement, actions) ; parcours léger à décider. Les directions de la maquette de novembre sont abandonnées. **Fusion décidée le même jour :** visuel et fonctionnements de noctua, back de L’Atelier ; plan et état dans [FUSION_NOCTUA_2026-11-02.md](FUSION_NOCTUA_2026-11-02.md). Leçons livrées, jamais éprouvées sur une mission réelle.

**Ordre en vigueur (FileVault repoussé par l’utilisateur le 2 novembre : aucune donnée client ni d’entreprise sur la machine) :** (1) essai vocal ; (2) essai Hermès ; (3) veille et audit récurrents ; (4) cadrage PY et ERP, puis premier connecteur en lecture ; (5) hébergement, comptes et droits (piste non arrêtée : VPS ou équivalent, sauvegardes des bases et des données sur plusieurs machines) ; (6) en dernier, FileVault et copie hors machine, à la main de l’utilisateur. À réévaluer si de vraies données arrivent plus tôt, notamment à l’étape 4.

**En attente de l’utilisateur :** (LAB-88 fermée par l’utilisateur le 2 novembre, données conservées ; son brouillon n’a pas été recontrôlé), accord et plafond pour l’essai Paperclip, entretiens sur les journées types, état réel de l’ERP (un collaborateur y travaille peut-être), moyens à chiffrer.

**Effectif et moteur (2 novembre) :** proposition d'embauche dans `docs/EFFECTIF_AGENTS.md`, rien d'installé. Le contrôle qualité n'a plus de plafond de lecture (`dossier.REGLE_CONTROLE`) et reçoit un relevé déterministe des citations. Modèle et effort fixés dans `isolation.MOTEUR` (`gpt-6.1-sol`, `low`) et notés dans `job['moteur']`, aussi dans la configuration de base des agents car Paperclip fusionne les PATCH : le lancement ignore `config.toml`, donc aussi ses MCP (aucun appel dans 83 journaux), son modèle et son effort `medium`. Non encore éprouvés sur une mission réelle. Vague 1 validée : relation client, propositions et contenus embauchés en qualification (`coordination/metiers.py`), comme agents Paperclip dédiés demandés par `ops/embaucher-metiers.py` et approuvés par l'utilisateur. PDF de proposition (`coordination/pdf.py`) : fabriqué par le superviseur avec Chrome après validation humaine, sans modèle, sans note interne ni citation, jamais envoyé. Éprouvé sur LAB-108 (2 pages). Index des sources (`dossier.index_sources`, sans modèle : marque, titre, taille, lien, activité concernée d'abord) ; le cadrage reçoit l'index et les sources courtes de l'activité en entier, plus aucun extrait (`extraits_cadrage` à 0). Sources courtes données en entier (`dossier.documents_entiers`, 4 000 caractères par document, 12 000 au total) : à la production pour les sources du cadrage, au contrôle pour les sources citées ; couverture mesurée dans `context_pack.couverture`. Audit du 3 novembre : la recherche vectorielle ne rendait pas les sources utiles au cadrage 6 fois sur 7 (corpus LBT de 11 documents, 50 000 caractères, `nomic-embed-text` sans préfixes de tâche) ; correction de la recherche à évaluer hors quota. Production et contrôle en une seule réponse aussi : chaque fichier attendu se rend entre balises (`fichiers_attendus`, `ecrire_blocs`), le superviseur l'écrit ; LAB-132 : 115 183 tokens, contrôle 38 930 grâce aux sources entières. Cadrage en une seule réponse : le CMO ne lance aucune commande, rend `<cadrage.md>` et `<cadrage.json>` dans son message final, et le superviseur les écrit (`message_final`, `cadrage_depuis_message` dans `ops/executer-mission.py`). Cadrage sans lecture de source (`dossier.REGLE_CADRAGE`) : un cadrage coûtait environ 51 000 tokens en une commande, plus environ 26 000 par lecture ; LAB-120 et LAB-124 en ont fait deux, soit 104 000. Rapport de la semaine (`coordination/bilan.py`, page `/bilan`, PDF), sur le modèle de l'agent analyste de noctua : chaque dimanche à 19 h, un appel Codex isolé (ni réseau, ni fichiers, réponse au format imposé) analyse les faits et son rapport précédent ; ses recommandations deviennent des leçons validées seulement si le responsable les adopte. Studio visuel embauché par `agent-hires`, qualifié sur LAB-124 (272 891 tokens, cadrage à environ 104 000 à alléger) ; LAB-120 arrêtée sur une contradiction de consignes corrigée depuis (URL exigée dans le visuel, correction limitée à livrable.md), à ne pas compter comme qualification. Visuels (`coordination/visuels.py`) : le cadrage prévoit jusqu'à 3 images, le producteur écrit `execution/visuel-N.html`, le superviseur le nettoie et le rend avec Chrome, l'interface les affiche ; le QA contrôle leur texte sans voir l'image. Bureau réorganisé en trois niveaux comme l'organigramme, étiquettes rôle puis prénom au-dessus des personnages. Relation client qualifié par LAB-104 (253 139 tokens, QA 7 311 caractères lus contre 2 742). Propositions (LAB-108, 209 008 tokens) et contenus (LAB-109, 250 650 tokens) qualifiés avec leur agent dédié. Décision de l'utilisateur : les vraies données (La Belle Table, PY, Notion, Salesforce) arriveront d'un seul bloc, à sa main, avec un départ de zéro et une mémoire conçue ensemble. D'ici là, tests sur cas fictifs ; les 3 autres métiers de la vague et la charte des PDF attendent ce moment. Référentiel de tokens accordé par l'utilisateur : même demande, appel unique, agent seul, système complet, 3 à 5 répétitions, plus une mission lourde (non remesurée depuis la réduction du contexte).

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
