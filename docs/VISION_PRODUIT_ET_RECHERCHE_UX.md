# L’Atelier — bureau vivant, travail concret et futur ERP

Précisions utilisateur du 29 octobre : [cap produit de supervision, données et métiers](CAP_PRODUIT_SUPERVISION_DONNEES_METIERS_2026-10-29.md). L’accueil cible devient le pilotage global de l’activité, avec l’équipe Pixel intégrée, une conversation de supervision, la collecte des données manquantes et des spécialistes qualifiés. Le [premier parcours continu](PARCOURS_CONTINU_PREMIER_LOT.md) constitue une brique de cet ensemble.

Recherche et cadrage du 27 octobre 2026. Les fonctionnalités décrites comme cibles sont des propositions de conception, pas des capacités livrées. Aucun nouvel accès métier, automatisme, email, recrutement ou développement autonome n’est activé par ce document.

Complément du 28 octobre : [recherche de refonte du parcours complet](archives/RECHERCHE_REFONTE_PARCOURS_ATELIER_2026-10-28.md), avec audit de l’interface actuelle, références techniques et ordre de réalisation recommandé. Cette proposition intègre la demande d’onboarding, de conversation écrite/vocale et de suivi interactif ; elle ne constitue pas une refonte déjà livrée.

## Décisions de l’utilisateur

- Garder les agents visibles et le bureau Pixel Agents animé. La 3D était une inspiration, pas une obligation ni un remplacement souhaité.
- Commencer avec un espace de pilotage pour quelques responsables.
- Combiner routines connues automatiques et nouvelles actions proposées à validation.
- Garder un assistant principal et la possibilité d’interpeller un spécialiste dans la même mission.
- Priorité à la lisibilité et à l’interaction sur les analyses et benchmarks ; Notion sera le premier connecteur à qualifier.
- Cas concret choisi pour concevoir le parcours : analyse sémantique et construction de l’arborescence SEO d’un site. Autres candidats : relances de mails et préparation de fiches de poste.
- À terme, connecter le système au CRM/ERP construit par l’entreprise. Le code et l’architecture de cet ERP n’ont pas été inspectés dans cette étude.

## Entreprise et ambitions

Prestigious Yachting organise les locations de yachts. La Belle Table fournit du catering à bord et des plateaux pour d’autres usages, dont les séminaires. Sea Toys intervient dans la location/vente de jouets nautiques et leur livraison sur les yachts. Certains dossiers client pourront donc traverser les trois activités.

Deux usages complémentaires doivent cohabiter dans le même produit :

- **Exploiter l’activité** : préparer les rendez-vous et calendriers, suivre les dossiers, rédiger les relances, coordonner les demandes, préparer les documents de recrutement et les démarches administratives.
- **Développer l’activité** : recherches, analyses, SEO, nouvelles offres, maquettes, design systems, prototypes d’applications, évolution de l’ERP et nouvelles automatisations.

La connaissance commune devra suivre les sources réellement accessibles et leurs mises à jour : documents Notion, dossiers du CRM/ERP, échanges autorisés, catalogue, procédures et décisions validées. Elle ne correspond pas à un modèle qui aurait appris définitivement toute l’entreprise. Les tarifs/disponibilités et les faits opérationnels devront être lus dans leur système de référence au moment nécessaire.

## Ce qui manque aujourd’hui

L’audit de l’interface identifie cinq problèmes qui ne seront pas résolus par une nouvelle palette :

1. La dernière vue en volume avait rendu le bureau animé secondaire. Corrigé dans ce tour : Pixel Agents revient à l’ouverture.
2. L’ouverture d’une mission masque le bureau derrière un dialogue et un fond flouté. Cela coupe la présence de l’équipe au moment de travailler.
3. La conversation annoncée est encore un formulaire, des précisions et des cartes de validation. Il manque un échange continu sur le travail en cours.
4. La fiche agent ouvre une mission, mais ne permet pas encore de lui adresser une demande contextualisée ou de voir chaque action métier.
5. Le résultat est un document Markdown mis en forme. Il manque des objets de travail éditables, des sélections ciblées et des actions reliées au résultat.

Preuves : `interface/app.js` (renderDetail, resultView, openWorkspace), `interface/src/office.ts` (showAgent), `coordination/portal.py` (artifact), `coordination/capabilities.json`. Le portail reste réservé à ce Mac ; l’authentification individuelle et les droits de plusieurs responsables restent à construire avant le pilote partagé.

## Références : mécanismes à reprendre

Il s’agit d’inspiration et non d’une proposition d’installer toutes ces applications. Les adaptations sont nos propositions.

| Référence officielle | Mécanisme observé | Adaptation proposée pour L’Atelier |
|---|---|---|
| [Gather — Smart Objects](https://support.help.gather.town/articles/1914828565-smart-objects?lang=en) | Objets reliés à des événements : boîte de réception, voyant, moniteur ; clic donnant accès à l’activité. | Une corbeille de documents prêts, un tableau des décisions et un témoin de routine reflètent des événements réels. Cliquer ouvre l’objet concerné. Les droits de visibilité devront suivre ceux du dossier. |
| [WorkAdventure — zones interactives](https://docs.workadventu.re/map-building/tiled-editor/opening-a-website/) | Carte pixel avec zones ouvrant une vue d’outil à côté. | Garder Pixel Agents ; ouvrir la mission à côté de l’équipe. Un clic ou une recherche suffit, le déplacement n’est jamais obligatoire. |
| [Linear Agent](https://linear.app/docs/linear-agent) | Assistant lié aux projets, interventions dans les commentaires et conversations conservées. | Une conversation durable par mission, un assistant principal, des spécialistes mentionnables, reprise sans répéter le contexte. |
| [Miro Sidekicks](https://help.miro.com/hc/en-us/articles/33881743175954-Sidekicks-evolve-AI-creation-in-Miro) | Sélection d’objets comme contexte, questions de clarification et itération sur plusieurs formats. | Sélectionner une ligne du benchmark ou une page de l’arborescence puis demander une correction ciblée. Le contexte sélectionné est visible avant l’envoi. |
| [Milanote](https://milanote.com/product) | Planches associant notes, images, liens, fichiers et projets créatifs. | Une table de travail par mission : sources, hypothèses, tableau, structure du site, recommandations, versions. Utiliser des dispositions préparées plutôt qu’un canvas vide imposé. |
| [Ask Attio](https://attio.com/help/reference/attio-ai/ask-attio/chat-with-ask-attio) | Assistant ouvert depuis une fiche avec son contexte ; brouillons et changements proposés. | Ouvrir l’assistant depuis une réservation, un client ou une offre du futur ERP. Préparer la prochaine action depuis ce dossier. |
| [Asana AI Teammates](https://asana.com/product/ai/ai-teammates) | Agents participant à des projets et processus partagés avec rôles et contexte. | Montrer quel agent fait quoi, le livrable attendu et ce qui attend une intervention. Une mission commune évite six conversations isolées. |
| [Notion Custom Agents](https://www.notion.com/help/custom-agents) | Routines déclenchées par calendrier ou événements, connaissances et activité visibles. | Transformer un parcours réussi en routine nommée selon son résultat. Afficher périmètre, dernière exécution, prochain passage et éventuelle exception. |
| [Spline](https://docs.spline.design/basics/what-is-spline) | Scènes et éléments répondant aux interactions, transitions entre états. | Soigner les réactions au survol, transitions de panneaux et changements d’état ; la 3D n’est pas un objectif produit. |

Les pages ont été consultées pendant cette étude. Les fonctionnalités et conditions des produits tiers évoluent ; leur intégration technique ou commerciale n’a pas été évaluée.

## Direction recommandée : deux échelles, un seul espace

### 1. Le bureau vivant à l’accueil

Un bureau pixel soigné avec l’équipe visible. Trois informations dominent : **ce qui avance**, **ce qui attend votre avis**, **ce qui est prêt**. On peut parler à l’assistant sans quitter l’espace.

Quelques objets ont une fonction claire :

- Une table de mission regroupe les spécialistes affectés et donne accès au travail.
- Un plateau de livrables ouvre les résultats à consulter.
- Un tableau mural ouvre les décisions et questions en attente.
- Une bibliothèque ouvre les connaissances avec leurs sources et dates.
- Une station de routines indique les automatisations actives et les exceptions.

Ces objets n’existent pas tous aujourd’hui. Ils représentent des raccourcis vers des fonctions réelles et possèdent aussi un accès direct par liste/recherche. La couleur ou le mouvement ne sont jamais le seul moyen de comprendre un état.

### 2. La table de travail pendant une mission

Le résultat prend la place centrale ; le bureau reste visible dans une zone compacte. La conversation reste ouverte sur le côté, et les agents de la mission restent accessibles. Une action de lecture large est possible, avec retour au même endroit.

En haut : le dossier, le résultat attendu, la prochaine action utile. Au centre : le format qui permet de travailler. Sur le côté : l’assistant et les spécialistes. L’activité détaillée est disponible à la demande.

Le bureau ne se comporte pas comme une page de statistiques permanente. Il facilite la compréhension de l’équipe ; la mission permet d’avancer sur le fond.

## Parcours de référence : analyse sémantique → architecture SEO

Ce scénario est une cible de conception. Il ne constitue pas une nouvelle analyse de La Belle Table et ne transforme pas LAB-78 en audit exhaustif.

1. Le responsable décrit l’objectif, le site et le public. L’assistant demande seulement les informations manquantes : zone, langues, offres prioritaires, données disponibles et livrable attendu.
2. La mission ouvre sa table de travail. Les sources disponibles, dates et manques sont visibles. Le spécialiste de recherche travaille sur son périmètre ; les autres rôles sont engagés selon les capacités qualifiées.
3. Le premier objet est une matrice sémantique : thème, intention, expressions, page existante/proposée, priorité justifiée, source et degré de vérification. Des données de volume/difficulté ne sont affichées que si une source adaptée les fournit.
4. Le deuxième objet est une arborescence interactive : pages, relations parent/enfant et liens entre pages. Cliquer sur une page montre son objectif, les thèmes concernés et son brief.
5. L’utilisateur sélectionne une page et dit « rattache-la à cette rubrique » ou « approfondis ce thème ». La sélection apparaît à côté du message. Une nouvelle proposition et ses différences sont conservées ; l’ancien résultat reste consultable.
6. Un écran de revue rassemble les décisions retenues, les inconnues et les briefs. Les exports portent sur une version précise, dans un format adapté : tableau, schéma et pages de brief. Notion pourra ensuite recevoir les éléments choisis via son connecteur.

Le premier livrable structuré doit être enregistré comme des données typées : sources, groupes sémantiques, pages et décisions. Un simple découpage automatique de l’ancien Markdown ne suffit pas. Une conversion d’anciens documents doit être identifiable et ne peut pas inventer des liens ou métriques absents.

Critères de recette proposés : retrouver une question en attente sans aide ; cliquer sur un agent et identifier sa tâche ; modifier une page précise sans répéter la demande ; fermer/reprendre la mission sans perte ; comprendre ce qui a réellement été exécuté ; conserver les références des sources dans le résultat et l’export.

## Relation avec le futur CRM/ERP

Le CRM/ERP conserve les objets métier et leurs règles : clients, réservations, disponibilités, produits, stocks, livraisons et autres modules qui y seront réellement développés. L’Atelier apporte l’assistance, la coordination et les espaces de production. La même mission pourra être ouverte depuis le bureau IA ou depuis la fiche correspondante de l’ERP.

Prévoir une interface de connexion par outil :

- Lecture : rechercher une fiche, lire son état actuel, obtenir ses documents autorisés.
- Événements : changement de réservation, réponse client reçue, document modifié, échéance atteinte.
- Action : préparer un brouillon, proposer une modification, déclencher une routine autorisée.
- Résultat : identifiant métier, état confirmé/échoué/incertain, trace et lien vers la source. Les reprises ne doivent pas doubler une action.

n8n peut assurer les raccordements et routines déterministes ; Paperclip continue de coordonner les missions. Les échanges durables, objets de travail et connecteurs doivent être séparés du moteur d’affichage Pixel. Une future interface ERP pourra ainsi utiliser le même service de missions.

Le connecteur GitHub de Codex et le dépôt privé du projet ne sont pas un connecteur opérationnel déjà disponible pour les agents de L’Atelier. De même, une connexion personnelle à Notion ne constitue pas automatiquement un accès entreprise pour tous les agents.

## Autonomie et évolution

Les routines connues peuvent devenir automatiques après qualification de leur périmètre, conditions et résultats. Les exceptions reviennent dans « À vous de jouer ». Exemple futur : préparer les relances en tenant compte des nouvelles réponses et du statut du dossier, puis appliquer la règle de validation choisie pour ce type d’envoi.

Les nouvelles idées suivent un autre parcours : exploration → proposition → prototype → essai → adoption. Une amélioration de l’ERP ou du système passe par une modification versionnée, une prévisualisation, des vérifications et une décision de mise en service. Les résultats alimentent les procédures et la connaissance validées.

Les tâches de recrutement envisagées ici portent sur la rédaction de fiches de poste, l’organisation et les suivis administratifs ; les décisions de recrutement restent attribuées aux responsables.

La veille et les audits récurrents seront utiles si leurs sorties sont reliées à des décisions : observation sourcée, impact potentiel sur une activité du groupe, expérience proposée, responsable et résultat mesuré. Aucun audit ou abonnement récurrent n’est créé dans ce tour.

## Prochaine étape de conception et construction

1. Maquette de parcours sur le cas SEO, avec bureau animé conservé et table de travail persistante. Évaluer l’usage avant de généraliser les nouveaux composants.
2. Première tranche fonctionnelle complète : conversation durable dans la mission, sélection explicite d’un objet, résultat structuré et révisions traçables. Les rôles et capacités manquants doivent être qualifiés pour ce scénario.
3. Notion : périmètre de connaissances choisi, lecture, puis préparation/publication des éléments selon la validation définie.
4. Pilote pour plusieurs responsables : identité, droits, partage des missions, puis contrat d’interface du futur ERP avec son équipe de développement.
5. Qualification progressive des routines de relance, des documents de recrutement, des prototypes et des audits.

Le prochain indicateur de progrès est un parcours de travail terminé sans assistance technique, pas un nombre de boutons, d’agents ou de décorations ajoutés.
