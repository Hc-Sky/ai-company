# Bibliothèque visuelle intégrée — 30 octobre 2026

Le retour utilisateur porte sur le produit quotidien : des formulaires et reçus techniques empilés n’aident pas à comprendre ses données ni à se repérer. Choix confirmés : accès depuis le pilotage et chaque mission, vues Finder et graphe, grande fenêtre de lecture centrale. Le dernier cadrage demande un système visuel similaire à Graphify / Obsidian intégré au produit, sans imposer ces deux applications.

## Références examinées

[Obsidian, Graph view](https://obsidian.md/help/plugins/graph) : vue globale / locale, groupes, filtres, zoom et ouverture d’une note depuis son nœud. Ces interactions inspirent la navigation de la bibliothèque.

[Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) : graphe interrogeable et relations expliquées, sur le code et les sources associées. Cette piste complète l’[étude précédente](RECHERCHE_GRAPHIFY_2026-10-28.md), sans constituer ici une qualification de son moteur.

Un [composant tiers 2D/3D](https://github.com/hungnv26/2d-3d-knowledge-graph) a aussi été identifié dans la recherche ; il n’a été ni installé ni adopté. La présente vue repose sur du SVG local et n’ajoute aucune dépendance de graphe ou de fournisseur.

## Parcours livré

`/atelier/bibliotheque` devient l’espace documentaire commun. Une activité et ses dossiers forment le périmètre ; la recherche et les filtres s’appliquent aux trois vues :

- Vignettes à partir d’extraits réels, noms, origines, états et dates.
- Liste avec nom, dossier, état et date ; tri par nom ou date.
- Graphe avec groupes, zoom, déplacement, ouverture clavier / clic des documents, vue locale et explication de chaque relation. Les libellés sont espacés, les états incomplets et écartés restent reconnaissables.

La lecture ouvre une grande fenêtre centrale : Markdown mis en forme, CSV en tableau borné à 200 lignes, JSON indenté et texte extrait pour les autres documents lisibles. Les pièces non textuelles ou illisibles affichent leur état réel. Les PDF / DOCX ne sont pas une reproduction graphique de l’original ; les limites de lecture sont rappelées. Les informations techniques sont regroupées dans les détails de provenance.

L’ajout est une fenêtre dédiée avec choix du dossier, création directe d’un dossier nommé, zone de dépôt, sélection multiple et notes/liens. La destination, les états de réception et les pièces à compléter restent visibles. Rien n’est envoyé avant l’attestation et le bouton d’ajout. Les routes d’import, limites et reprises du lot précédent restent utilisées. Aucun spécialiste ne démarre lors d’un ajout.

Dans une mission, le grand formulaire est remplacé par un accès compact à sa bibliothèque, ses compteurs réels et quelques documents récents. Le bureau Pixel reste présent ; cette évolution ne le remplace pas.

## Limite du graphe actuel

Les relations sont celles dont le système dispose : activité → source / dossier, dossier → apport, archive → pièce et dossier → document désigné pour le SEO. Ce graphe ne prétend pas avoir extrait les entités métier et relations sémantiques des documents. Graphify, Obsidian, indexation partagée et connecteurs ne sont pas installés. Une extraction sémantique pourra ensuite alimenter ce même espace après qualification des sources, preuves, mises à jour et droits.

## Vérification

146 tests serveur et 4 tests du modèle de présentation : sources / dossiers autorisés, lecture de pièces, provenance des archives, création sans modèle, pièces altérées, filtres, CSV avec guillemets et limite d’aperçu, sous-graphe sans relations inventées.

Recette réelle dans le navigateur local : trois vues, tableau central, document ouvert depuis le graphe, graphe local, création d’un dossier et dépôt d’un CSV de démonstration. Aucun appel à Graphify, modèle, agent natif ou nouveau fournisseur pour ces opérations. Les données de recette ne sont pas des informations commerciales validées.
