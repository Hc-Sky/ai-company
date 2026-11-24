# Bibliothèque visuelle intégrée — 30 octobre 2026

Le retour utilisateur porte sur le produit quotidien : des formulaires et reçus techniques empilés n’aident pas à comprendre ses données ni à se repérer. Choix confirmés : accès depuis le pilotage et chaque mission, vues Finder et graphe, grande fenêtre de lecture centrale. Le dernier cadrage demande un système visuel similaire à Graphify / Obsidian intégré au produit, sans imposer ces deux applications.

## Références examinées

[Obsidian, Graph view](https://obsidian.md/help/plugins/graph) : vue globale / locale, groupes, filtres, zoom et ouverture d’une note depuis son nœud. Ces interactions inspirent la navigation de la bibliothèque.

[Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) : graphe interrogeable et relations expliquées, sur le code et les sources associées. Cette piste complète l’[étude précédente](archives/RECHERCHE_GRAPHIFY_2026-10-28.md), sans constituer ici une qualification de son moteur.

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

146 tests serveur pour le lot bibliothèque et 7 tests du modèle de présentation / mouvement : sources / dossiers autorisés, lecture de pièces, provenance des archives, création sans modèle, pièces altérées, filtres, CSV avec guillemets et limite d’aperçu, sous-graphe sans relations inventées, réaction des voisins à un déplacement, stabilité des points fixés et zoom ancré au pointeur. Le complément d’interactions n’a pas modifié les routes serveur.

Recette réelle dans le navigateur local : trois vues, tableau central, document ouvert depuis le graphe, graphe local, création d’un dossier et dépôt d’un CSV de démonstration. Aucun appel à Graphify, modèle, agent natif ou nouveau fournisseur pour ces opérations. Les données de recette ne sont pas des informations commerciales validées.

## Complément : manipuler le réseau

À la demande de l’utilisateur, le graphe devient un espace manipulable, avec les interactions de navigation et de forces comme référence dans la [documentation Obsidian](https://obsidian.md/help/plugins/graph).

- Survol ou focus clavier : le point grandit, ses voisins et connexions ressortent, une carte montre le nom complet et l’état.
- Glisser un point : le point suit le pointeur, les voisins réagissent par des ressorts amortis, puis le réseau se stabilise. Le relâchement d’un déplacement n’ouvre pas de document.
- Cliquer un point documentaire ou appuyer sur Entrée : ouvrir la lecture centrale.
- Glisser le fond : déplacer la caméra. La molette zoome autour du pointeur ; les boutons et touches `+` / `-` permettent aussi le zoom.
- Clic droit ou Maj+F10 : épingler / libérer le point, isoler ses connexions, ouvrir le document. L’épinglage concerne cette session visuelle et n’écrit pas dans les données de la mission.
- Barre du graphe : pause / reprise, taille des points, espacement, recentrage et grande vue. Échap ferme d’abord le menu ou les réglages, puis la grande vue.

Le mouvement se coupe lorsque le graphe s’est stabilisé, lors de sa fermeture, en arrière-plan et pendant la lecture. La préférence système d’animations réduites désactive son démarrage automatique ; les réglages temporaires du navigateur de recette ont été restaurés. Les positions et épingles sont conservées dans la page entre les filtres et vues, jusqu’au rechargement. Aucun lien ni contenu de source n’est créé par la simulation.

Recette du complément : grossissement réel au survol, déplacement avec réaction des voisins, absence de lecture accidentelle au relâchement, épinglage, pause sans dérive, taille des points, zoom sous pointeur (écart observé inférieur à un pixel), ouverture par clic et au clavier, retour aux vignettes, console sans erreur. Les tests portent sur le mouvement et la navigation ; ils ne qualifient pas un moteur de graphe sémantique.
