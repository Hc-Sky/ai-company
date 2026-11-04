# Cerveau SEO de La Belle Table : proposition

Proposition du 4 novembre 2026, **à discuter avant tout import**. Phase 3 de `docs/FEUILLE_DE_ROUTE_SEO_LBT.md`. Inventaire des données : `.runtime/lbt/INVENTAIRE.md`.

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
