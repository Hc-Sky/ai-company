# Premier parcours continu — préparation et mission

Finalisation le 29 octobre 2026. Accès : http://127.0.0.1:8012/atelier/assistant?nouveau=1, ou « Confier une idée » depuis le bureau.

## Ce qui est livré

La discussion ouvre un dossier persistant, lié au contexte choisi. Elle prépare une fiche de besoin : objectif, résultat attendu, périmètre et contraintes. Une question utile apparaît lorsqu’un des trois premiers éléments manque. La fiche reste lisible ; son édition est disponible à la demande. Une modification directe n’appelle aucun modèle.

« Confier le cadrage » transmet la fiche relue à la création de mission existante. La conversation conserve le lien vers cette unique mission. Suivi, questions natives, validation du plan, documents, revue du résultat et demande d’une nouvelle version sont présentés dans le même espace. La production conserve les validations du superviseur existant. Les anciens fils et missions restent consultables ; un ancien fil peut recevoir explicitement une fiche. Le bureau Pixel reste disponible.

L’édition du besoin utilise une révision contrôlée côté serveur. Un autre onglet ne peut pas écraser silencieusement une modification. Le dépôt réserve son identifiant avant de contacter Paperclip. Un reçu confirmé permet de retrouver le lien après une interruption ; une réception incertaine bloque une nouvelle création. La lecture ne relance ni modèle ni mission. Les réponses non envoyées aux cartes natives sont conservées dans le navigateur pour la carte et la version correspondantes.

Le composant de lecture des documents est partagé avec le bureau existant : titres, tableaux, sources, lecture large, impression et export. Ce lot ne transforme pas les anciens documents en objets métier éditables.

## Correction issue d’un essai réel

Un premier essai enrichissait le périmètre avec des noms de concurrents tirés du corpus, alors que l’utilisateur ne les avait pas demandés. Ce comportement a été corrigé : la préparation extrait les propos de l’utilisateur sans recherche documentaire. Une valeur proposée doit être retrouvée dans ses messages ou sa fiche précédente. Les informations d’entreprise et recherches restent dans le parcours documentaire existant et dans la mission.

Ce choix fournit un cadrage sobre et vérifiable ; il ne constitue pas encore un assistant de conseil général. Une mauvaise classification entre champs reste possible et la fiche doit être relue. Les contraintes peuvent être effacées explicitement dans l’éditeur ; une valeur vide produite par le modèle n’efface pas une précision existante.

## Vérifications

- 112 tests serveur ciblés passent : dossier et conservation, révisions concurrentes, contexte désactivé, demandes en cours, dépôt unique, réception incertaine et récupération par reçu, ainsi que les garanties existantes assistant/portail/bureau/catalogues/missions/dialogue/capacités.
- Deux essais HTTP avec la simulation Postman passent : dépôt confirmé puis lecture et répétition sans second POST ; erreur après création simulée, seconde tentative bloquée. Le client HTTP de Paperclip est réellement utilisé contre le substitut local.
- Recette navigateur isolée : une fiche relue est transmise, devient `LAB-SIMULATION`, puis reste liée après rechargement. Un seul POST de création observé. Aucun vrai ticket Paperclip ni agent spécialiste n’est lancé par cette recette.
- Essais Ollama réels : une fiche complète a été extraite avec 664 tokens d’entrée et 66 de sortie en 4,242 s ; la précision « Monaco » a modifié le périmètre en conservant les autres champs, avec 738/66 tokens en 1,939 s. Scénarios courts, pas une évaluation générale de qualité ou de vitesse.
- Navigateur réel : préparation, édition sans modèle, sauvegarde et rechargement ; retour à LAB-82, trois tableaux et document existant lisibles, aucune erreur JavaScript observée. Écran étroit vérifié pour l’absence de débordement horizontal ; pas de certification sur téléphone physique.
- Les 13 tests du modèle du prototype SEO restent réussis. Syntaxe des trois scripts vérifiée et différences sans erreur d’espacement.

## Exploitation et limites

Le portail 8012 a été relancé sous verrou, après vérification d’absence de mission et de génération actives. Une copie SQLite locale avant le changement est conservée sous `.runtime/assistant/avant-parcours-*.sqlite`, hors Git. Ce témoin local n’est pas une sauvegarde indépendante ni une recette de restauration sur une autre machine. La table des fiches et liens se trouve dans la même base conversationnelle.

Le navigateur conserve les brouillons de message et de cartes natives ; la fiche est persistée après réponse acceptée ou enregistrement explicite. Les éditions directes non enregistrées ne sont pas promises comme une sauvegarde complète. Les services de recette 8014 et 4491 ont été arrêtés après vérification ; ils ne font pas partie du lanceur quotidien.

Après transmission, ce premier lot utilise les questions et validations natives ; le chat libre de supervision et les corrections sur une sélection de livrable restent à construire. Pas encore de voix, d’envoi ZIP, de connexion Notion depuis ce parcours ni de recrutement dynamique de métiers. L’accès reste celui d’un opérateur local, sans rôles d’entreprise. La transmission vers le vrai Paperclip est implémentée mais n’a pas été déclenchée pendant cette recette, afin d’éviter un cadrage et des appels de spécialistes inutiles.

Contrat : [échanges du dossier](CONTRAT_DOSSIERS_ASSISTANT.md), [OpenAPI des routes](../api/atelier-workspaces.openapi.json). Recette HTTP : [instructions Postman](../postman/simulations/workspace/workspace.context.md).
