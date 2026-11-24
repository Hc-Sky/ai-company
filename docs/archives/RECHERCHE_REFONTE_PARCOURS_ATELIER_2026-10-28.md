# L’Atelier : réunir la conversation, les agents et le travail

Recherche et recommandation du 28 octobre 2026, à partir de la demande utilisateur, des sources officielles ci-dessous, du code local et d’une inspection du navigateur. **Ce document propose une refonte ; il ne décrit pas une interface déjà livrée.** Il complète [la vision du 27 octobre](../VISION_PRODUIT_ET_RECHERCHE_UX.md) et précise le prochain parcours à construire. Aucun service, connecteur, moteur ou automatisme n’a été ajouté pendant cette recherche.

## 1. Conclusion

Le socle comporte des éléments réutilisables, mais l’expérience reste fragmentée. Il faut organiser l’application autour d’une **mission qui commence dès la discussion**, conserve son contexte, accueille le travail de l’équipe et devient un résultat sur lequel on peut agir.

La direction recommandée combine trois usages :

- **À l’arrivée :** le bureau vivant, les sujets qui demandent une attention et une invitation à parler à Alex.
- **Pour préparer :** une conversation naturelle, à l’écrit puis à l’oral, accompagnée d’un résumé modifiable du besoin.
- **Pour travailler :** le livrable au centre, la conversation à côté, l’équipe visible en format compact et une activité compréhensible.

L’originalité vient du lien entre ces éléments : un objet du bureau ouvre une question précise ; une sélection dans le résultat donne son contexte à la discussion ; un relais réel entre spécialistes devient visible. La scène conserve sa personnalité sans imposer de déplacements pour utiliser le logiciel.

## 2. Limite sur la référence TikTok

[Vidéo fournie par l’utilisateur](https://www.tiktok.com/@mikalianov/video/7698091146261663009). La lecture a été tentée par le Web puis dans le navigateur. TikTok a affiché une connexion, une vérification CAPTCHA et un écran de date de naissance. La vidéo n’a pas pu être visionnée et son contenu précis n’est donc pas analysé ici. Aucun compte ni renseignement personnel n’a été saisi.

Une vidéo jointe ou quelques captures permettront ensuite de comparer précisément sa composition, ses mouvements et ses interactions avec la direction retenue. Les références ci-dessous ont été étudiées indépendamment ; elles ne sont pas présentées comme les outils utilisés dans cette vidéo.

## 3. Ce que l’application permet réellement aujourd’hui

| Élément | Constat vérifié | Rupture à résoudre |
| --- | --- | --- |
| Assistant écrit | Historique local, choix de contexte, réponses Ollama, références et consommation visibles. | Page séparée, réponse complète attendue avant affichage, aucune voix. Un écran vide laisse encore l’utilisateur inventer la bonne demande. |
| Passage en mission | Les deux derniers échanges complets alimentent un formulaire via le navigateur ; un clic distinct confie la mission. | Ce transfert n’est pas un même dossier continu : le contexte est résumé/copier, puis le cadrage reprend dans l’autre parcours. |
| Clarification | Un dialogue de cadrage existe côté missions. | Sa présence ne garantit pas que le petit modèle pose les bonnes questions. Le parcours du chat n’en fait pas encore une préparation progressive fiable. |
| Suivi | Étapes enregistrées, statuts et passages de relais existent ; le bureau est actualisé toutes les cinq secondes. | Le détail utile reste secondaire et la conversation ne suit pas naturellement chaque étape. |
| Bureau Pixel | Le moteur Pixel Agents est réellement intégré ; travail, attente et relais sont reliés aux états de mission. | Décor de six postes fixes, mouvements de repos illustratifs, peu d’objets utiles. La fiche d’un agent ne constitue pas encore un espace de travail avec lui. |
| Résultats réels | LAB-82 affiche titres, tableaux, sources, lecture confortable, impression et exports CSV. | Le document n’est pas un ensemble de pages SEO sélectionnables et révisables. Il faut distinguer mise en forme du texte et objets métier éditables. |
| Prototype SEO | Arborescence, sélection, changements proposés et versions sont expérimentés dans `/atelier/conception`. | Scénario de démonstration stocké localement, séparé des exécutions réelles ; il ne faut pas le présenter comme une mission opérationnelle. |
| Navigation | Bureau, équipe, capacités, assistant et conception coexistent. | Plusieurs entrées concurrentes ; l’ouverture d’une mission utilise un panneau avec fond masqué plutôt qu’un espace continu. |

Les noms courts sont visibles dans le décor, mais certaines descriptions accessibles affichent encore des rôles techniques. La cohérence des noms, des états et des libellés doit faire partie du nettoyage.

Sources locales inspectées : `interface/assistant.js`, `interface/app.js`, `interface/src/office.ts`, `coordination/assistant.py`, [assistant écrit](../ASSISTANT_ECRIT_LOCAL.md), [conception SEO](../CONCEPTION_PARCOURS_SEO.md), [feuille de route du socle](../FEUILLE_ROUTE_SOCLE.md). Le navigateur a confirmé les écrans assistant et bureau ainsi que le résultat de LAB-82, en lecture seule. Cette recherche ne constitue pas une nouvelle recette de toute l’infrastructure.

## 4. Références et enseignements exploitables

La colonne « application proposée » représente notre conception, et non une capacité livrée par ces produits dans notre application.

| Source primaire consultée | Ce qu’elle documente | Application proposée et limite |
| --- | --- | --- |
| [Gather — Smart Objects](https://support.help.gather.town/articles/1914828565-smart-objects?lang=en) | Objets dont l’état reflète un outil externe, avec activité au clic. | Tableau des décisions et plateau des résultats réellement reliés aux dossiers. Adapter la visibilité aux droits ; ne pas recopier une visibilité globale. |
| [Linear — Agent interaction](https://linear.app/developers/agent-interaction) | Sessions avec états explicites et activités structurées. | Distinguer préparation, action, question, erreur et fin. Montrer les actions observables, les sources et les résultats ; ne pas publier de raisonnement interne. |
| [Microsoft HAX — Human–AI Interaction](https://www.microsoft.com/en-us/haxtoolkit/ai-guidelines/) | Attentes explicites, informations contextuelles, clarification en cas d’incertitude et correction facile. | Premier usage accompagné par une vraie demande, possibilité de corriger le besoin et de comprendre les limites. Un long tutoriel ne remplace pas ces comportements. |
| [Pixel Agents — dépôt officiel](https://github.com/pixel-agents-hq/pixel-agents) | Bureau animé représentant l’activité des agents ; projet sous licence MIT. | Réutiliser le moteur déjà intégré, travailler la scène et son adaptation aux missions. Une animation n’établit pas qu’une action s’est produite. |
| [AG-UI — Events](https://docs.ag-ui.com/concepts/events) | Événements de cycle d’exécution, texte progressif, outils et synchronisation d’état. | Référence pour relier le suivi, le chat et la scène à la même activité. Un protocole ne fournit pas à lui seul la persistance, les permissions ou la reprise fiable. |
| [A2UI — présentation et versions](https://a2ui.org/) | Description déclarative d’interfaces à partir d’un catalogue de composants. | Retenir le principe de composants autorisés et de données structurées. Les données et actions restent à contrôler ; aucun rendu arbitraire de code produit par le modèle. |
| [assistant-ui — Tools](https://www.assistant-ui.com/docs/tools) | Composants interactifs associés aux outils et plusieurs formes de rendu. | Candidat pour une future interface React. Notre front actuel n’utilise pas React : le coût de migration doit être justifié, aucun package installé ici. |
| [React Flow — Custom Nodes](https://reactflow.dev/learn/customization/custom-nodes) et [layout](https://reactflow.dev/learn/layouting/layouting) | Nœuds sélectionnables personnalisables ; disposition via des moteurs distincts. | Candidat pour une arborescence SEO riche. Le métier — validité des liens, versions, sources — reste à développer. Ce n’est pas une raison suffisante pour réécrire toute l’app. |
| [LiveKit — Turns](https://docs.livekit.io/agents/logic/turns/) | Détection de fin de parole, interruptions et réglages de prise de tour. | Définir et éprouver une conversation vocale interrompable, avec retour écrit et même contexte. Les performances françaises sur ce Mac restent à mesurer. |
| [Hermes — Voice Mode](https://hermes-agent.nousresearch.com/docs/user-guide/features/voice-mode) | Plusieurs modes vocaux selon les surfaces et configurations. | Comparer ultérieurement à l’option LiveKit sur un même scénario. Les fonctions annoncées pour une interface desktop ne deviennent pas automatiquement celles de notre page Web. |
| [MDN — View Transition API](https://developer.mozilla.org/en-US/docs/Web/API/View_Transition_API) | Transitions visuelles entre états et vues. | Premier choix à étudier avec CSS pour le front existant, avec repli immédiat quand indisponible. Aucun appel IA nécessaire pour les animations. |
| [W3C — Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) | Possibilité de désactiver les animations non essentielles déclenchées par interaction. | Conserver commandes, information et navigation quand les mouvements sont réduits. Prévoir aussi une pause du bureau animé. |

Les démonstrations des éditeurs ne prouvent ni notre intégration ni une économie de tokens. Les documentations évoluent : une adoption technique nécessitera une version précise et une recette sur notre parcours.

## 5. Le parcours quotidien proposé

### Arriver et commencer

L’accueil expose trois choses : **à reprendre**, **votre avis est demandé**, **prêt à consulter**. Le bureau reste la scène principale. Alex demande « Qu’aimeriez-vous faire avancer ? » avec un champ écrit et, une fois qualifiée, une commande vocale. Quelques exemples expliquent les usages disponibles, sans proposer une capacité encore fictive.

Le premier usage commence directement par un vrai besoin. Le contexte de l’entreprise se confirme lorsqu’il est nécessaire ; on ne redemande pas une information déjà connue et encore valide. Une aide courte reste disponible et peut être ignorée. Revenir dans l’app ouvre la dernière mission ou le bureau selon le choix de l’utilisateur.

### Décrire et décortiquer

Alex reformule l’objectif, puis pose une question utile à la fois, ou un petit groupe si les réponses sont étroitement liées. Choix courts lorsque pertinents, texte libre toujours possible. Il propose une hypothèse explicite quand elle permet d’avancer et distingue ce qui nécessite réellement une réponse.

Une fiche discrète se construit avec la discussion : objectif, destinataires, résultat attendu, contraintes, sources, inconnues. Chaque élément est modifiable. L’utilisateur peut dire « finalement, concentrons-nous sur les plateaux » ; le résumé et les conséquences proposées sont mis à jour sans recommencer tout le parcours.

Il faut un contrôle de complétude par type de mission, pas seulement une consigne « pose des questions » dans le prompt. Le système doit repérer un contexte incompatible, une source manquante ou une capacité indisponible et proposer une suite honnête. Une demande suffisamment claire passe directement à sa synthèse ; aucune série de questions obligatoire.

### Comprendre ce qui sera lancé

Avant production, afficher une synthèse courte : résultat proposé, périmètre, données utilisées, étapes, spécialistes utiles et niveau d’action. Les données absentes, limites de mesure et autorisations nécessaires doivent apparaître au bon endroit. Les routines déjà autorisées suivent leur règle existante ; une action nouvelle conserve sa validation pertinente.

L’utilisateur choisit « Lancer cette mission » depuis ce même dossier. L’historique de préparation reste lié à l’exécution. Un seul spécialiste peut suffire ; on n’active pas toute l’équipe pour chaque demande.

### Suivre et intervenir

Chaque mission répond immédiatement à : **qui travaille, sur quoi, quel élément est déjà consultable, qu’attend-on de moi ?** Une courte activité traduit les faits enregistrés : source ouverte, comparaison terminée, première proposition disponible, question sur le périmètre, échec de récupération.

Une question ouvre la bonne décision, dans son contexte, avec son effet sur le travail. Un arrêt indique la dernière action confirmée et la suite possible. Une connexion perdue devient visible ; elle ne transforme pas les mouvements du décor en preuve de progression. Recharger permet de retrouver l’état sans relancer automatiquement le travail.

Les résultats intermédiaires apparaissent quand ils existent et sont identifiés comme provisoires. Pas de pourcentage inventé ni de faux dialogue entre agents. Le bouton d’arrêt ou de reprise ne doit être affiché comme opérationnel qu’après qualification de son effet réel sur le moteur.

### Réviser et terminer

L’utilisateur sélectionne une ligne, une page ou une recommandation puis écrit ou dit « approfondis ceci ». La sélection, son origine et sa version sont affichées dans la demande. L’agent propose une modification ciblée avec comparaison avant/après ; accepter crée une nouvelle version, l’ancienne reste consultable.

La fin d’une mission met en avant le résultat, les points à arbitrer, les sources et l’export. Une validation interne, un export et une publication externe sont des actions distinctes, nommées selon leur effet réel.

## 6. Organisation de l’écran et direction visuelle

Quatre entrées suffisent pour la proposition initiale : **Bureau · Missions · À décider · Connaissances**. L’équipe est accessible depuis le bureau et chaque mission. Capacités, consommation détaillée et réglages restent disponibles à la demande.

| Situation | Espace principal | Espace secondaire | Prochaine action visible |
| --- | --- | --- | --- |
| Accueil | Bureau vivant et sujets récents | Alex disponible en panneau | Décrire un besoin ou reprendre un sujet |
| Préparation | Discussion et fiche de besoin | Équipe compacte | Répondre à la précision utile ou relire la synthèse |
| Exécution | Résultat partiel ou étapes vérifiées | Discussion, équipe et activité | Consulter, répondre ou laisser travailler |
| Revue | Résultat adapté au contenu | Échanges et changements proposés | Accepter une version, demander une correction, exporter |

Sur écran étroit, conserver un seul panneau principal avec accès direct à la conversation et aux demandes en attente. Préserver la sélection et le brouillon lors du changement de vue.

Direction artistique proposée : une interface de travail calme, lumineuse, à typographie nette, avec une couleur d’action cohérente et peu de surfaces imbriquées. Le pixel art apporte la personnalité et utilise une palette coordonnée, des proportions et une caméra stables. Les illustrations et panneaux doivent partager les mêmes noms, états et accent coloré. Cette direction reste à vérifier visuellement avec l’utilisateur ; aucune palette définitive n’est imposée par cette recherche.

Le mouvement doit expliquer : une carte devient le dossier ouvert ; une sélection révèle son menu ; un résultat apparaît comme disponible ; un agent répond à un relais réel. Cibles de conception initiales : réactions courtes d’environ 120–200 ms et transitions de panneaux de 180–280 ms, à ajuster en usage. Ce sont des choix de design, pas des normes ni des mesures actuelles.

## 7. Rendre le bureau utile et crédible

- Redessiner le plan autour de petites zones lisibles : accueil d’Alex, table d’une mission sélectionnée, travail spécialisé, décisions et résultats. Mesurer la place prise par le décor au regard des informations utiles.
- Garder les noms Alex, Léa, Noé, Iris, Sam et Milo cohérents partout. Au clic : rôle compréhensible, tâche réellement affectée, dernière activité datée, résultat ou question associé.
- Préférer des déplacements courts motivés par une affectation ou un relais observé. Les animations de repos sont décoratives ; elles restent discrètes et ne produisent aucune notification.
- Un document apparaît au plateau lorsqu’un livrable existe ; le tableau des décisions indique le nombre réel de questions ouvertes. Les mêmes destinations existent dans la navigation ordinaire et au clavier.
- La caméra ne saute pas automatiquement vers chaque événement. Le suivi d’un agent est un choix. Le bureau compact ne perturbe pas la lecture d’un résultat.
- La scène consomme les mêmes états que les autres vues. Aucun modèle n’est appelé pour déplacer un personnage, ouvrir un menu ou changer un filtre.

L’apparence du bureau ne détermine ni les compétences ni l’autonomie des agents. Agency Agents fournit des profils ; leur sélection doit être reliée à des capacités et outils réellement qualifiés. Elle ne se déduit pas du nombre de personnages affichés.

## 8. Des rendus adaptés, avec des actions prévisibles

| Résultat | Rendu principal proposé | Actions contextuelles utiles |
| --- | --- | --- |
| Analyse / benchmark — priorité | Synthèse, tableau comparatif, recommandations reliées aux sources | Comparer, filtrer, vérifier une preuve, approfondir une ligne, exporter une version |
| Architecture SEO | Arborescence + matrice sémantique + brief par page | Sélectionner, comparer deux organisations, proposer un rattachement, voir ses conséquences |
| Email | Destinataires, objet, corps lisible, contexte et version | Modifier le ton, comparer, préparer l’envoi ; envoyer seulement avec connecteur et autorisation réels |
| Logiciel | Aperçu disponible, fichiers modifiés, état des vérifications | Inspecter une différence, demander une correction, ouvrir une version testable |
| Vidéo / motion | Lecteur pour un fichier réel ; storyboard avant production | Commenter une scène ou un instant, comparer des versions, exporter si disponible |

Commencer par des formats connus et stables : les agents produisent des données contrôlées, les composants choisissent leur présentation. Les menus dépendent du type d’objet, de son état, des capacités disponibles et des droits. Une action inconnue ne devient pas exécutable parce que le modèle l’a suggérée.

Une génération d’interface plus libre pourra ensuite composer un catalogue autorisé de composants. Les sorties incomplètes ou invalides doivent garder un rendu compréhensible avec possibilité de correction. Le Markdown peut rester une vue documentaire et un export ; il ne remplace pas la structure des objets sélectionnables.

## 9. Écrit et voix dans la même mission

La voix est une autre façon de travailler sur le même dossier, avec la même sélection et les mêmes décisions. L’utilisateur peut parler, corriger la transcription, écrire un lien puis reprendre à l’oral. Une interruption doit arrêter la réponse audio sans déclencher une seconde exécution du travail déjà engagé.

Le mode vocal indique clairement écoute, traitement, parole et micro coupé. Il distingue une hésitation d’une fin de tour et permet de corriger une transcription avant une action importante. La réponse orale se concentre sur l’essentiel ; le détail structuré apparaît à l’écran. Aucun « oui » isolé ne doit approuver une action ambiguë ou périmée.

Recette proposée : conversation française avec hésitations, interruption, correction, changement de canal, silence et perte de connexion. Mesurer la fin de parole jusqu’au début de la réponse audible, les coupures et les erreurs de transcription, avec l’utilisateur sur le matériel cible. Une simple dictée ne validera pas l’objectif de fluidité.

L’option locale et une option distante éventuelle se comparent sur qualité, confidentialité, délai et consommation. Hermes reste un candidat évalué séparément ; LiveKit est une piste technique documentée. **Aucun des deux n’est adopté par cette étude.** Le bouton vocal devra rejoindre le parcours existant une fois cette qualité éprouvée ; il ne faut pas lancer une troisième application vocale séparée.

## 10. Restructuration et ordre de réalisation recommandé

### Lot A — Un seul parcours réel

Réunir assistant, cadrage et mission autour d’un dossier persistant, tout en conservant les références des missions historiques. Construire l’accueil accompagné, la fiche de besoin progressive et la synthèse avant lancement. Garder Paperclip pour la coordination, n8n pour les routines et les connaissances autorisées déjà en place.

Livraison attendue : partir d’un besoin non confidentiel, le préciser, lancer une mission prise en charge, fermer l’application puis retrouver discussion, état et résultat. Aucun copier-coller de contexte demandé à l’utilisateur.

### Lot B — Une mission que l’on peut comprendre et corriger

Mettre en commun les états du chat, du suivi et du bureau. Livrer d’abord le rendu analyse/benchmark avec sources et sélection contextuelle, puis brancher l’arborescence SEO quand ses données sont produites réellement. Le prototype actuel sert de référence d’interaction, pas de résultat à substituer aux données réelles.

Livraison attendue : comprendre l’attente ou l’erreur, examiner un résultat, demander une correction ciblée, comparer et retrouver sa version. Les données anciennes non structurées restent lisibles ; toute conversion est explicitement identifiée et n’invente pas d’information.

### Lot C — Bureau et cohérence visuelle

Recomposer la scène, remplacer les accès concurrents par la navigation commune, rendre les objets utiles et harmoniser noms, composants et mouvements. Tester le parcours entier avec le nouveau dessin, puis retirer les anciens accès devenus redondants. Ne supprimer ni moteur ni historique avant équivalence vérifiée.

### Lot D — Conversation vocale fluide

Éprouver le mode vocal dans ce même parcours et avec les mêmes autorisations. Le chantier peut être préparé après la session commune du lot A ; sa validation doit porter sur une vraie conversation et sa reprise dans la mission, pas sur une démonstration isolée.

AG-UI, A2UI, assistant-ui et React Flow sont des références ou candidats, pas une liste d’installations. Pour les premières transitions et composants, le front existant et les standards du navigateur suffisent à commencer. La décision de migrer vers React demandera une justification concrète sur la complexité des écrans, l’accessibilité et la maintenance.

Le futur CRM/ERP reste la référence pour les données métier. L’Atelier fournit l’assistance et le travail contextualisé ; on ne reconstruit pas un deuxième CRM dans cette refonte. Notion, OmniRoute et Graphify conservent leurs chantiers distincts : aucun ne résout à lui seul la continuité du parcours utilisateur.

## 11. Critères pour décider si la refonte est réussie

Faire réaliser un parcours réel par l’utilisateur, puis si possible par deux autres personnes découvrant l’outil. Observer où une explication extérieure est nécessaire ; un petit échantillon repère les obstacles mais ne constitue pas une validation statistique.

1. Commencer une mission sans connaître Paperclip, les modèles ou les rôles techniques.
2. Corriger la compréhension du besoin sans tout recommencer ; éviter les questions déjà résolues.
3. Voir la prochaine action utile pendant l’exécution, l’attente et l’erreur.
4. Identifier le travail réel d’un agent depuis le bureau et ouvrir l’objet concerné.
5. Sélectionner un élément du résultat et demander une correction sans en recopier le texte.
6. Revenir après rechargement et retrouver la bonne version, sans double lancement.
7. Trouver les sources, distinguer hypothèse et fait vérifié, exporter le résultat consulté.
8. Réaliser le même travail avec mouvements réduits et au clavier ; garder un accès praticable sur écran étroit.
9. Pour la voix, interrompre puis poursuivre à l’écrit sans perdre le contexte ni approuver une action par accident.
10. Vérifier séparément les appels modèle et les tokens : les interactions d’interface n’en déclenchent pas ; les gains de coût ne sont annoncés qu’après mesure.

Le prochain incrément recommandé est **le lot A, prolongé par un premier résultat d’analyse du lot B**. Cela permet de juger un parcours utilisable de bout en bout avant d’investir dans toute la scène ou tous les formats.
