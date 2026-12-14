# Cerveau SEO de La Belle Table : proposition

Proposition du 4 novembre 2026, **à discuter avant tout import**. Phase 3 de `docs/FEUILLE_DE_ROUTE_SEO_LBT.md`. Inventaire des données : `.runtime/lbt/INVENTAIRE.md`.

## Avancement

- **Étape 0, faite :** 34 questions de référence validées par l'utilisateur (hors Git : `.runtime/lbt/questions_reference.md`).
- **Étape 1, faite :** couche brute `coordination/cerveau.py`, import par `ops/importer-cerveau.py`, base `.runtime/cerveau/lbt.sqlite`. Chaque fichier est archivé à l'identique dans `.runtime/cerveau/sources/` (nommé par son empreinte, en lecture seule). Chaque ligne de tableau est gardée avec toutes ses cellules en texte, à sa vraie colonne. Les PDF, le HTML et les textes sont gardés en entier. Le dépôt du site est rattaché à son commit. Un fichier inchangé n'est pas réimporté ; une nouvelle version s'ajoute à côté de l'ancienne. L'import échoue si les lignes lues diffèrent des lignes stockées. Premier import (4 novembre) : 58 fichiers, 10 662 lignes, aucun écart.
- **Étape 2, faite :** référentiel `coordination/referentiel.py`, reconstruit entièrement depuis la couche brute, sans modèle, dans les tables `ref_*`. `site-architecture.json` fait référence pour le site à construire. Le classeur apporte les données SEO et la vision long terme. `SITE-ARCHITECTURE.md` donne les règles et les gabarits ; les PDF Figma ne sont plus utilisés. Résultat au 4 novembre : 221 pages (164 à construire, 57 en vision, 1 page déplacée), 15 silos, 2 142 liens, 1 760 mots-clés issus de 2 881 mesures, 434 placements, 203 écarts entre sources gardés en conflits, 345 positions de 4 concurrents, 16 URL d'audit, 10 règles, 8 gabarits, aucune anomalie. Chaque ligne garde sa provenance (fichier, onglet, ligne). Le bruit des exports Semrush (« restaurant narbonne », « buffet à volonté ») est conservé ; la pertinence se règle à l'étape 3.
- **Étape 3, faite :**
  - **Pertinence :** chaque mot-clé est classé placé, pertinent ou hors sujet probable, selon des règles validées par l'utilisateur. Les mots forts du métier font un mot-clé pertinent ; les mots trop généraux, les restaurants, recettes, enseignes, marques concurrentes et villes hors zone font un hors sujet probable. Résultat : 434 placés, 649 pertinents, 677 hors sujet. Rien n'est supprimé.
  - **Outils :** 18 outils nommés dans `coordination/outils_seo.py`, appelés par `appeler(nom, **paramètres)`. Ils couvrent la fiche d'une page, les filtres, les mots-clés, la cannibalisation, la concurrence, l'audit et les redirections.
  - **Graphe :** profondeur de clic, orphelines, PageRank interne, liens hors silo, avec à part les exceptions prévues par les gabarits.
  - **Couverture :** `ops/evaluer-cerveau.py` vérifie les 34 questions de référence, toutes couvertes (34/34).
  - **Constats :** cannibalisations entre pages dédiées du JSON et H2 du classeur ; une seule entorse au maillage (`/contact/` vers `/zones-livrees/`, dans le classeur) ; trois redirections à décider (`/contact-us/`, `/gallery/`, `/en/`).
- **Décisions de l'utilisateur, persistantes** (table `decision`, appliquées à chaque reconstruction) : une page dédiée prime sur les placements du même mot-clé ailleurs (53 marqués « remplacés », aucune cannibalisation restante) ; redirections `/contact-us/` vers `/contact/`, `/gallery/` vers `/galerie/`, `/en/` vers `/en/yacht-provisioning/`.
- **Décisions du 6 novembre** (sur recommandation de Claude, acceptées par l'utilisateur) : « plateau apero » est une variante de « plateau apéritif », rattachée à `/plateaux-aperitifs/` sans page dédiée (genre `variante`). Deux règles de pertinence : une expression courte qui répète son mot est du bruit d'export, « U » seul désigne l'enseigne (Super U, Hyper U). Effet : 12 mots-clés passent en hors sujet probable, rien n'est supprimé. Copie de la base avant ces décisions : `.runtime/cerveau/lbt.avant-decisions-2026-11-06.sqlite`.
- **Point ouvert, à trancher à la construction du site :** « Contact » mène à `/devis/` selon la règle du pied de page, à `/contact/` (page en vision) selon le classeur. Concerne aussi le bouton principal de l'accueil et la redirection de `/contact-us/`.
- **Demander à Nina, livré** (`coordination/nina.py`, page `/nina`) :
  - un aiguillage sans modèle choisit les outils (pages, mots-clés, silos, concurrents et intentions repérés) ;
  - un seul appel Codex isolé, celui de l'analyste du lundi, rédige à partir du dossier borné, avec un second tour d'outils au plus ;
  - chaque nombre de la réponse est recherché dans le dossier.
  Première réponse réelle : 22 456 tokens, tous les chiffres retrouvés.
- **Étape 5, faite (recherche dans les textes) :**
  - **Fiches :** `coordination/recherche.py` fabrique 1 519 fiches par code (221 pages, 1 083 mots-clés retenus, 10 règles, 8 gabarits, 197 pages concurrentes).
  - **Plein texte :** FTS5 français, sans accents, racinisation Snowball (`snowballstemmer`).
  - **Vecteurs :** dans Qdrant, un index jetable par modèle, fusionné au plein texte par RRF (k = 60).
  - **Banc d'essai** `ops/banc-recherche.py` : 300 questions (variantes de mots-clés, règles, reformulations). Résultats en bonnes réponses dans le top 5 : plein texte seul 86,0 % ; hybride avec `nomic-embed-text` 89,0 %, `bge-m3` 90,7 % (MRR 0,759, reformulations 70 %), `qwen3-embedding:0.6b` 91,3 % (MRR 0,782, reformulations 40 %), `embeddinggemma` 90,7 % (reformulations 70 %).
  - **Choix :** `bge-m3`, le plus régulier et le meilleur en vecteurs seuls (décision `recherche/modele_embeddings`).
  - **Branchement :** outil `rechercher`, appelé en dernier par Nina pour chaque question.
  - **Limite connue :** les pages yacht ont des titres anglais et sont mal retrouvées depuis le français (« bateau »).
- **Étape 7, faite (visualisation)** : page `/cerveau` (menu « Cerveau SEO »), module `coordination/visualisation.py`.
  - **Graphe façon Obsidian :** force-graph 1.52.0 (MIT), servi en local sous `front/statique/vendor/`. Une couleur par silo à construire (palette validée de 8 couleurs), la vision en gris, une taille selon le volume. Couches activables : contenu, parentés, mots-clés, vision, alertes. Clic pour ouvrir la fiche d'une page.
  - **Arborescence** (onglet par défaut) : le site à construire en boîtes, silo par silo, avec le composant de carte interactive (maillage au survol). **Réseau** façon Obsidian : survol qui éclaire les voisines, nom de chaque silo sur sa grappe.
  - **Carte des vecteurs :** projection t-SNE en numpy (`visualisation.tsne`), une pour les pages seules et une pour toutes les fiches, gardée en cache tant que l'index ne change pas. Zoom, halo et nom de silo, couches activables, clic vers la fiche. La première version, une ACP, écrasait les groupes. La cohésion des silos est mesurée avec un vecteur de page **sans le nom du silo**, comparé au centre de son silo calculé sans elle : 19 pages sur 164 sont plus proches d'un autre silo. Cause fréquente : « traiteur + produit » attiré par les pages « traiteur + ville ».
  - **Contrôles « carré » :** une seule alerte, le lien `/contact/` → `/zones-livrees/`.
  - **Export Obsidian** (`coordination/obsidian.py`, bouton dans la page) : 671 notes dans `~/Documents/Travail/La Belle Table/LBT-cerveau-obsidian`, couleurs par silo. Les notes personnelles du coffre sont gardées.
- **Connecteur Google, prêt et non branché** (4 novembre) : `coordination/google_seo.py`, en lecture seule.
  - **Collecte :** Search Console en détail requête × page × jour, plus les totaux journaliers (requêtes anonymisées comprises), les sitemaps et GA4 (sessions, sessions engagées, conversions par page d'entrée et par canal). Tables `gsc_*`, `ga4_page`, `google_collecte`.
  - **Calendrier :** l'historique de 16 mois au premier passage, puis chaque jour les 5 derniers jours réécrits. Lancement par l'horloge `/tick` après 7 h, si `.runtime/google/config.json` existe.
  - **Détecteurs sans modèle :** opportunités en positions 8 à 20, baisses, requêtes nouvelles et perdues, cannibalisation réelle, pages du plan jamais vues.
  - **Mesure des modifications :** la semaine d'avant comparée à J+7, J+14 et J+21.
  - **Branchements :** outils `performances_google` et `mesures_modifications` pour Nina ; les « données absentes » de sa consigne se mettent à jour d'elles-mêmes.
  - **Tests :** sur un faux Google qui respecte pagination et formats. Guide d'accès : `docs/ACCES_GOOGLE.md`.
- **Phase 4, justesse de Nina (6 novembre)** : banc `ops/evaluer-nina.py` (`controle` sans modèle ; `repondre`, `noter`, `bilan`), réponses dans `.runtime/cerveau/evaluation-nina/` hors Git.
  - **Avant la série :** l'aiguillage ne donnait l'outil utile qu'à 24 questions sur 34 ; `plan_page` perdait ses enfants et son gabarit derrière des centaines de liens de menu. Corrigé : 34/34.
  - **Série réelle :** 30 réponses, 26 justes et 4 partielles. Causes : noms de paramètres absents du catalogue (6 seconds tours perdus), recommandation de Nina avant l'architecture validée, placement « remplacé » cité en premier, filtre limité aux mots-clés sans page, singulier et pluriel non rapprochés.
  - **Après correction :** 34/34 justes (notes proposées par Claude, à valider par l'utilisateur), trois refus nets. Coût : 915 000 tokens en tout, médiane 21 500 par question.
  - **Lecture dans l'Atelier (9 novembre) :** onglet « Évaluation de Nina » du Cerveau SEO ; votre verdict y est enregistré à côté de celui proposé par Claude. Outil attendu par question : `evaluation_nina.OUTIL_ATTENDU`, partagé avec `ops/evaluer-cerveau.py`.
  - **Validation de l'utilisateur (9 novembre) :** 32 justes, 2 partielles (A2 : piliers non classés par phase, corrigé et reposé ; B8 : question d'orthographe, tranchée par décision). Décisions « consigne » : orthographe correcte, variantes sans accent rattachées à la même page ; liens contextuels vers FAQ et galerie en priorité, puis À propos.
  - **Constats sur les données :** « plateau apero » (3 600) sans page ; bruit Semrush classé pertinent (« aperitif aperitif », « catering and catering », « catalogue u traiteur ») ; règle du pied de page « Contact (`/devis/`) » contraire aux liens du classeur vers `/contact/`, page en vision.
- **Phase 5, rédaction des balises (10 novembre)** : `coordination/redaction_seo.py`, onglet « Rédaction » du Cerveau SEO (`/cerveau?vue=redaction`).
  - **Décisions de l'utilisateur :** les H1 existants restent tels quels, seuls les 40 manquants sont rédigés ; promesses autorisées relevées dans l'ancien site, la maquette et l'architecture, validées une à une (consigne `promesses_autorisees`, copie avant : `.runtime/cerveau/lbt.avant-promesses-2026-11-10.sqlite`) ; relecture dans l'Atelier.
  - **Fonctionnement :** lots de 10 pages au lancement, par priorité (refusées d'abord, puis « À terre », phase 1, piliers, catégories, sous-pages, volume). Pour chaque page, une fiche lue dans le cerveau sans modèle : mot-clé, variantes placées, parent, enfants, gabarit, bouton, ancien site, Search Console, concurrents classés. Un appel Codex isolé (le moteur de « Demander à Nina ») rend H1, title, meta description et sa raison. Contrôles indicatifs sans modèle : longueurs du cahier (title 50 à 60, description 140 à 160, H1 70 au plus), mot-clé en tête du title, orthographe (formes de la recette du site), unicité sur tout le site, chiffres absents des données.
  - **Validation :** votre version (corrigée ou non) devient décisions `title`, `description` et, s'il manquait, `h1` ; appliquée aussitôt et à chaque reconstruction. Un refus motivé renvoie la page à Nina avec votre remarque, 3 propositions au plus. « Exporter le plan vers le site » réécrit `seo/plan.json` (`plan_site.ecrire`), sans pousser ni publier.
- **Textes des pages (10 novembre)** : `coordination/contenus_seo.py`, onglet « Contenus » du Cerveau SEO. Brief par page sans modèle (fiche du cerveau, balises décidées, sœurs, liens permis, longueurs par gabarit : `BLOCS`), Nina écrit chapô, textes du gabarit et questions (faits validés seulement) ; contrôles : longueurs, mot-clé, liens permis, chiffres, promesses interdites, orthographe, textes trop proches. Validation : pages principales une par une ; les autres en groupe sans alerte, sauf un échantillon par lot. Décision « contenu », exportée dans `seo/plan.json` (champ `contenu`). Pages légales et « Notre maison » : informations réelles de La Belle Table. Titres corrigés le même jour (35 décisions « titre » : accents, majuscules, traits d'union ; copie avant : `.runtime/cerveau/lbt.avant-titres-2026-11-10.sqlite`).
- **Accès direct pour Claude Code (10 novembre)** : serveur MCP `cerveau-lbt` en lecture seule (`coordination/mcp_cerveau.py`) ; mêmes outils que Nina, plus `etat`, `decisions_utilisateur`, `redaction`. Réponses tronquées à 60 000 caractères avec une invite à filtrer.
- **Catalogue (13 novembre)** : carte entreprises de La Belle Table (9 plateaux de 5 à 6 convives, 38 × 28 × 5,5 cm), rangée dans `~/Documents/Travail/La Belle Table/LBT-donnees/catalogue/` (classeur renommé `La_Belle_Table_Catalogue_Entreprises.xlsx`, contenu identique ; 8 photos dans `photos/`). Table `ref_produit` (seul l'onglet « Catalogue » est lu : l'onglet « Commissions » et ses repères concurrents restent dans la couche brute, hors des outils et du site) ; photo de chaque plateau par décision `photo_produit` (Sandwichs Cocktail : photo de la maquette en attendant) ; outil `catalogue` pour Nina et le serveur MCP, fiches `produit` dans `rechercher`, champ `produits` de `seo/plan.json` (sans prix HT). Consigne du jour : prix affichés TTC ; allergènes et régimes viendront de l'ERP, rien n'est affirmé d'ici là. Copie avant import : `.runtime/cerveau/lbt.avant-catalogue-2026-11-13.sqlite`.
- **Décision de l'utilisateur :** limiter l'usage des PDF. Les règles de maillage seront transcrites une fois en règles structurées et validées. Le wireframe ne servira qu'à compléter le classeur sur ce qui y manque.

## Ce que la recherche du 4 novembre change

La recherche approfondie (rapport hors Git : `reports/Mémoire et RAG pour données SEO.md`) confirme les quatre couches et tranche cinq points :

1. **La mémoire est une base qu'on interroge, pas un RAG.** Sur des questions de filtre, de comptage ou d'absence, un RAG vectoriel obtient 0 % de réponses exactes, contre 55 % pour une requête sur la base suivie d'une rédaction par le modèle (TAG, mesuré). Nina appelle une dizaine d'**outils SQL nommés**, par exemple `plan_mots_cles_page(url)`, `pages_sans_mot_cle_principal(silo)`, `mots_cles_concurrents_sans_page()`, `pages_orphelines()` et `problemes_audit(url)`. Le serveur calcule, le modèle rédige : chaque nombre cité vient d'une ligne.
2. **Pas de GraphRAG ni de LightRAG.** Le graphe existe déjà dans les colonnes. Il est calculé depuis SQLite : orphelines, profondeur, PageRank interne, liens hors silo.
3. **Recherche lexicale dans SQLite (FTS5)**, avec suppression des accents (`remove_diacritics 2`) et racinisation Snowball française faite en Python. Un index `trigram` couvre les URL et les fautes de frappe. **Qdrant n'est qu'une copie jetable**, reconstructible ; la fusion entre lexical et vecteurs se fait en Python.
4. **Modèle d'embeddings choisi sur nos questions** : `nomic-embed-text` (actuel), `bge-m3`, `qwen3-embedding:0.6b` et `embeddinggemma-2:270m`. Un reranker n'est ajouté que si le banc d'essai le justifie (Ollama n'en propose pas).
5. **PDF Figma lus par la géométrie** (PyMuPDF, chaque texte rattaché à sa carte), avec un contrôle « caractères extraits = caractères rattachés ». **Dépôt du site lu depuis le HTML construit**, pour les titles, metas, H1, liens et JSON-LD ; Graphify ne sert qu'en option, en `--code-only`.

**Visualisation :** graphe force-graph (Canvas) dans la bibliothèque, onglet Visualize de Qdrant pour une première vue des vecteurs, export Obsidian en lecture seule.

**Ordre de mise en œuvre :**

| Étape | Contenu |
|---|---|
| 0 | Questions de référence |
| 1 | Couche brute avec rapport d'import |
| 2 | Référentiel et table des conflits |
| 3 | Outils SQL et graphe |
| 4 | PDF Figma |
| 5 | Fiches, FTS5, Qdrant et banc d'essai des modèles |
| 6 | Inventaire du site |
| 7 | Visualisation |
| 8 | Search Console, GA4 et catalogue |

Les étapes 1 à 3, sans aucun vecteur, devraient déjà répondre à la plupart des questions.

**Évaluation :** 60 à 100 questions de référence, chacune avec sa route attendue (SQL, texte, mixte ou refus) et les lignes qui la justifient. Avec 50 questions, un taux de 80 % a une marge d'environ ±11 points.

## Les trois exigences

1. **Ne perdre aucune donnée :** chaque ligne de chaque fichier est conservée telle quelle, avec sa provenance. Tout le reste en découle et peut être reconstruit.
2. **Accès rapide et exact :** une question précise (« quels mots-clés sur l'accueil ? ») reçoit une réponse exacte, pas une ressemblance.
3. **Voir comment c'est rangé :** un graphe façon Obsidian des données et de leurs liens, et une carte de la vectorisation.

## Ce qui existe aujourd'hui

Un RAG de laboratoire :
- Qdrant 1.19 et `nomic-embed-text` (Ollama) ;
- des catalogues de 24 documents et 150 Ko au plus par activité ;
- un découpage simple.

Son rappel mesuré était de 28 % sur le corpus de test, et il ne tient pas 164 pages, 2 695 liens et 1 700 mots-clés. On garde Qdrant et Ollama ; le cerveau est une nouvelle couche.

## Les quatre couches

| Couche | Rôle | Où |
|---|---|---|
| 1. Brute | Chaque fichier conservé à l'identique (empreinte, date, origine) ; chaque ligne de CSV ou de classeur stockée avec **toutes** ses colonnes d'origine, son fichier et son numéro de ligne ; le texte intégral des PDF | SQLite, `.runtime/cerveau/lbt.sqlite`, hors Git |
| 2. Référentiel | Les entités SEO, chacune reliée aux lignes brutes dont elle vient | Même base, tables normalisées et index |
| 3. Recherche | Plein texte en français (FTS5, sans accents) pour les mots exacts ; vecteurs (Qdrant) pour le sens | SQLite FTS5 et Qdrant |
| 4. Graphe | Entités et relations, plus les voisinages des vecteurs | Calculé depuis 2 et 3, affiché dans la bibliothèque |

### Le référentiel

| Entité | Source principale | Exemples de champs |
|---|---|---|
| Page | Classeur, feuille Pages (164) | URL, nom, mot-clé principal, volume, KD, niveau, porte, silo, phase, parente, H1, bouton, statut (cible ou existante) |
| Mot-clé | Classeur (270 intégrés), Semrush KSB (environ 1 700 dédoublonnés), Keyword Overview, Keyword Gap | texte, volume, KD, intention, CPC, page qui l'accueille, placement (H1, H2…), source et date de chaque mesure |
| Lien | Classeur, feuille Liens (2 695) | départ, arrivée, emplacement, ancre, type, global |
| Silo | Classeur, plan HTML (14 groupes) | nom, pilier, porte (à terre, à bord) |
| Règle | PDF Maillage, PDF Wireframe | texte de la règle, type de page concerné |
| Concurrent | Semrush concurrence | domaine, positions (345), pages (197), SERP (58), métriques |
| Audit | Semrush Site Audit | page actuelle, problème, gravité, date |
| Produit | Catalogue (à venir) | nom, prix, personnes, composition |

**Conflits :** une même donnée peut venir de deux sources, par exemple un volume différent entre KSB et Keyword Overview. Toutes les valeurs sont gardées, avec leur source et leur date. Une règle explicite désigne la valeur affichée (proposition : Keyword Overview, puis la plus récente) et l'écart reste visible.

### La vectorisation

On ne vectorise pas des lignes brutes, mais des **fiches** lisibles, chacune reliée à ses identifiants :
- une fiche par page (son rôle, son silo, ses mots-clés, ses liens entrants et sortants) ;
- une par règle ;
- une par page concurrente ;
- une par groupe de mots-clés.

Le modèle d'embeddings sera choisi **sur mesure**, en comparant `nomic-embed-text`, `bge-m3` et `qwen3-embedding` (multilingues) sur les questions de référence.

### Comment Nina retrouvera l'information

1. Elle repère d'abord les entités citées dans la question (une URL, un silo, un mot-clé) et va les chercher directement dans le référentiel.
2. Elle complète par le plein texte et les vecteurs.
3. Elle élargit dans le graphe : page parente, pages sœurs, liens, mots-clés.
4. Elle répond en citant les lignes utilisées.

### Les deux vues

- **Graphe des connaissances**, façon Obsidian : pages, mots-clés, silos, règles, concurrents et fichiers sources, avec filtres par type et par silo. Un clic ouvre la fiche et ses lignes d'origine. On repère les orphelins, les pages sans mot-clé et les deux pages sur la même requête.
- **Carte des vecteurs** : chaque fiche est un point placé selon sa proximité de sens, colorée par silo, reliée à ses plus proches voisines. Une page dont le sens tombe dans le nuage d'un autre silo signale un problème de cocon.

## Contrôles « aucune donnée perdue »

À chaque import, un rapport donne pour chaque fichier :
- les lignes lues et les lignes stockées (elles doivent être égales) ;
- la part reprise dans le référentiel ;
- les conflits et les rejets avec leur motif.

Un fichier identique ne se réimporte pas. Une nouvelle version s'ajoute, sans écraser l'ancienne.

## Questions de référence (exemples, à compléter ensemble)

1. Quelle architecture et quels liens pour la page d'accueil ?
2. Quels mots-clés placer sur /traiteur-haut-de-gamme/, et où (title, H1, H2) ?
3. Quelles pages du silo Plateaux et apéritifs n'ont pas encore de mot-clé principal ?
4. Comment optimiser un article de blog sur l'apéritif dînatoire ?
5. Sur quels mots-clés Tout & Bon se positionne-t-il alors que nous n'avons pas de page ?
6. Quels problèmes techniques le site actuel présente-t-il, page par page ?
7. Quelles pages sont prévues en phase 1, et lesquelles sont à confirmer à 6 mois ou plus ?
8. Quelles règles de maillage s'appliquent à une page « ville » ?

Objectif : au moins 80 % de réponses justes et sourcées. On mesure avant et après chaque réglage.
