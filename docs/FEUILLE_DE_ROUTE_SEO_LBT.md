# Feuille de route : expert SEO de La Belle Table

Validée par l'utilisateur le 4 novembre 2026. Elle remplace le laboratoire par un vrai projet : les données de La Belle Table, une mémoire conçue pour le SEO, un agent expert qui répond, audite puis fait évoluer le site.

## Décisions

- **Priorité :** un expert SEO (Nina) qui répond aux questions (architecture de l'accueil, mots-clés d'une page, optimisation d'un article) et audite le site. Ensuite, il crée et met à jour pages et articles, puis tourne chaque semaine.
- **Données fournies :**
  - export Figma du cocon sémantique et du travail sur les mots-clés ;
  - export Semrush ;
  - dépôt du site : une maquette Claude Design, quasi vide ;
  - architecture du site (sitemap des liens, infos mots-clés), extraite d'un travail fait avec Claude ;
  - catalogue exact.

  Aucune donnée client. Notion et Salesforce viendront plus tard.
- **Le cocon et l'architecture fournis font référence.** Search Console peut les challenger : l'écart est alors signalé, jamais appliqué sans validation.
- **Validation :** l'utilisateur seul.
- **Laboratoire :** tout est archivé, rien n'en reste visible (missions, projets, mémoire, leçons).

## Principe de la mémoire

Les données SEO sont surtout des **tables** : pages, mots-clés, liens, produits. « Quels mots-clés sur l'accueil ? » appelle une réponse exacte, pas une ressemblance de texte. D'où trois couches :

1. **Référentiel structuré**, en SQLite :
   - pages (URL, silo, page mère, intention, statut) ;
   - mots-clés (volume et difficulté Semrush, intention, page cible) ;
   - liens entre pages ;
   - produits du catalogue.
2. **Recherche dans les textes**, par mots et par sens (Qdrant) : contenus des pages, descriptions du catalogue, notes de marque et de ton.
3. **Graphe :** pages, liens, silos et mots-clés, affichés dans la bibliothèque pour vérifier que tout est cohérent (orphelins, pages sans mot-clé, doublons de ciblage).

La mémoire est **mesurée** sur une liste de questions SEO de référence, construite avec l'utilisateur. Chaque réponse doit citer la bonne ligne du référentiel ou la bonne source.

## Phases

| Phase | Contenu | Fini quand |
|---|---|---|
| 0. Préparer | FileVault, sauvegarde hors machine, sauvegarde complète puis archivage du laboratoire, nouveau projet Paperclip | Mac chiffré et sauvegardé ; l'Atelier n'affiche plus rien du laboratoire |
| 1. Accès Google | Compte de service en lecture seule sur Search Console et GA4, clé hors Git, test de lecture. **Connecteur prêt et testé sur des réponses simulées** (`coordination/google_seo.py`, `ops/google-seo.py`, guide `docs/ACCES_GOOGLE.md`) ; **Search Console branchée le 9 novembre** (`sc-domain:labelle-table.com`, données depuis le 26 octobre 2026) ; GA4 pas encore installé sur le site | Une requête Search Console et une requête GA4 répondent |
| 2. Inventaire | Chaque fichier : format, contenu, qualité, doublons, contradictions (par exemple catalogue contre maquette) | Inventaire validé par l'utilisateur |
| 3. Mémoire | Référentiel, recherche dans les textes, graphe ; questions de référence | Au moins 80 % de bonnes sources sur les questions de référence ; graphe validé |
| 4. Expert SEO | « Demander à Nina » : une question, une recherche ciblée, un appel Codex isolé, une réponse sourcée (environ 20 000 tokens, sans le circuit complet d'une mission) | Réponses justes sur les questions de référence. **34/34 au 6 novembre** (`ops/evaluer-nina.py`), en attente de la validation de l'utilisateur |
| 5. Audit | Lecture du dépôt (pages, titres, métas, H1, liens internes) comparée au cocon cible, puis Search Console | Rapport d'audit page par page |
| 6. Création | Pages et articles écrits dans le dépôt, sur une branche, avec aperçu, validation, fusion | Une page proposée, validée et fusionnée |
| 7. Publication et cycle | Déploiement, suivi, retour arrière ; cycle du dimanche (analyse, veille, planning) | Un cycle complet sur une semaine réelle |

Les phases 0 et 1 avancent en parallèle de la réception des données.

## La boucle SEO, reprise d'un système éprouvé

Source : la vidéo de Jon Volio sur son système d'agents SEO, août 2026, transcription fournie par l'utilisateur. Elle rejoint la recherche : les données et les calculs d'abord, l'IA pour trancher et écrire.

- **Collecte :** Search Console, sitemap, inspection d'URL et, plus tard, la fiche Google Business. Tout est stocké dans le cerveau.
- **Détecteurs sans IA, chaque lundi :** opportunités (positions 8 à 20), baisses, requêtes nouvelles et perdues, cannibalisation, problèmes d'indexation. L'IA n'intervient que pour arbitrer, par exemple sur une cannibalisation.
- **Mesure à 7, 14 et 21 jours** de chaque modification publiée, relue automatiquement dans le rapport du lundi. Sans cette mesure, aucune modification ne prouve rien.
- **Brief SEO figé** avant toute écriture : intention, appel à l'action unique, sources vérifiées, liens internes, longueur. Un agent contradicteur (Sam) le conteste jusqu'à ce qu'il tienne.
- **Production en cinq temps :** écriture, passe de style pour retirer les tics d'écriture IA, vérification des sources, données structurées (JSON-LD), relecture éditoriale. La marque guide chaque étape.
- **Publication :** signal d'indexation (IndexNow, demande Search Console), puis entrée dans la mesure J+7, J+14, J+21.
- **Dossier de marque :** construit à partir de ce qu'on sait déjà. On ne pose jamais une question dont on a la réponse.
- **Barème d'autonomie :**

| Niveau | Exemples | Autonomie |
|---|---|---|
| Observer | collecter, lire, comparer, rapporter | Automatique |
| Réparer | relancer une collecte, resynchroniser | Automatique, journalisé |
| Proposer | brief, page, title, méta | Validé par l'utilisateur |
| Changements larges | navigation, données structurées globales, promesses sensibles | Plan validé, puis exécution |
| Détruire | supprimer ou rediriger une page | Toujours par l'utilisateur |

- **Plus tard :** avis Google relevés toutes les 6 heures ; réponse proposée pour 4 et 5 étoiles, alerte immédiate pour 1 à 3 étoiles.

## Garde-fous

- Les données et clés restent hors Git (`.runtime/`). Les exports sont des sources, jamais des autorisations.
- L'agent n'écrit jamais directement sur `main` : branche, demande de fusion, tests, validation humaine.
- Pas de volume de recherche inventé : seuls Semrush et Search Console font foi, avec leur date.
- Graphify (graphe d'un dépôt de code) n'est pas intégré. Son intérêt pour le dépôt du site sera évalué à la phase 5.
