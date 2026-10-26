# Le bureau connecté — 26 octobre 2026

Accès : http://127.0.0.1:8012/atelier, même lanceur et même service de missions. Le prototype autonome sur 8013 reste un essai antérieur ; ce bureau utilise les données réelles du portail.

## Fonctionnement livré

Le moteur Canvas, les personnages, les déplacements et le mobilier de **Pixel Agents** sont intégrés dans L’Atelier. Révision amont épinglée : `b1bafd02896d90d83457266575a1e8e5011ce997`, dépôt `https://github.com/pixel-agents-hq/pixel-agents`. Licence MIT et attribution disponibles dans le bureau et sous `vendor/pixel-agents/`. Personnages basés sur JIK-A-4 / Metro City, crédit amont conservé.

Le portail lit toutes les cinq secondes les agents et runs Paperclip. Un personnage travaille uniquement si un run natif est `running` ; `queued` est distingué. Un ancien état de fichier `RUNNING` n’est pas une preuve d’exécution vivante. Les missions associées exigent une correspondance exacte de l’agent et du run. Les six identités ne sont pas remplacées par les prénoms fictifs de la maquette.

Les déplacements au repos illustrent la disponibilité ; ils ne consomment aucun modèle et ne prétendent pas représenter une activité métier. Les animations sont désactivables et respectent la préférence de mouvements réduits. Un agent qui attend une question ou une validation rejoint la zone d’accueil et affiche une bulle. La bulle exige une carte native encore en attente, humaine, liée à la mission et à son brief inchangé. Les essais techniques restent masqués par défaut.

Un passage de relais est dérivé de deux étapes chronologiques : la précédente a réussi et la suivante a réellement commencé, avec deux agents distincts. Ce n’est pas une conversation inventée entre personnages. Les événements ont des identifiants stables par mission, version, étape et run. À l’ouverture, l’historique n’est pas joué comme du direct. Les nouveaux relais observés peuvent être animés ; les cinq derniers restent consultables.

Le bouton **Revoir le parcours enregistré** rejoue les véritables événements enregistrés d’une mission, à vitesse accélérée, avec un bandeau RELECTURE et un retour explicite au direct. Il ne relance aucun agent ni aucune décision. L’activité actuelle demeure consultée pendant la relecture. Une déconnexion interrompt la relecture ; au-delà de vingt secondes sans nouvelle réponse du portail, les mouvements sont suspendus. Reconnexion : les états natifs sont relus sans rejouer l’historique.

Les personnages donnent accès à leurs missions actuelles, aux questions en attente et à leur dernière mission. Le panneau latéral conserve les formulaires natifs de clarification, les confirmations, le refus et la révision, les livrables et les contrôles. La demande et les précisions échangées sont consultables dans le fil de mission. Le panneau de résultat peut être agrandi ; le bureau propose un mode plein écran.

## Limites explicites

- L’activité visuelle est au niveau de l’exécution et de l’étape, pas de chaque commande ou outil utilisé par l’agent. L’animation de travail signifie « une exécution tourne ».
- Les passages de relais représentent l’orchestration existante. Les agents n’acquièrent pas une nouvelle capacité de dialogue libre en se croisant.
- L’assistant reste le parcours de mission avec questions ciblées. Ce n’est pas encore une messagerie générale capable de répondre librement à toute question sur l’entreprise.
- Les profils Agency Agents et les capacités métier restent ceux du catalogue validé. Aucun recrutement ni accès privé supplémentaire.
- Aucun terminal, hook Claude, serveur Pixel Agents ou compte tiers n’est installé. Aucun appel sortant nécessaire au rendu.
- Le portail reste local et mono-utilisateur ; les limites du laboratoire et de ses intégrations s’appliquent.

## Vérifications

76 tests ciblés passent : projection du bureau et portail, missions, clarification, catalogue et spécialistes. La projection couvre notamment les runs périmés, runs étrangers, exécutions en file, étapes en échec, absence de carte humaine vérifiée, identifiants stables et agents inconnus. Les routes d’assets refusent les sorties du répertoire public.

Vérification navigateur sur les données réelles : six agents présents, zéro run vivant ; ouverture de LAB-78 depuis CMO ; résultat existant et étapes consultables ; relecture du parcours réel, déplacements visibles et relais affichés ; essai technique LAB-54 affiché à la demande avec bulle de validation et carte native non soumise. Aucune nouvelle mission ni validation métier créée pour cette recette. Aucune erreur JavaScript observée. État large du navigateur intégré inspecté ; toutes les tailles et tous les moteurs ne sont pas certifiés.

Le service de missions a été rechargé sous verrou et maintenance, après vérification d’absence de runs actifs. Tous les services et dépendances sont sains, maintenance retirée. Les modifications ne requièrent pas de nouveau service au démarrage. Les dossiers `vendor` et `interface` sont déjà inclus dans la procédure de sauvegarde ; aucune nouvelle restauration de données n’a été effectuée pour ce lot.

## Maintenance du code

Adaptateur de données : `coordination/office.py`. Route et protections : `coordination/portal.py`. Adaptateur visuel : `interface/src/office.ts`, compilé en `interface/office.js`. Sources Pixel Agents préservées sous `vendor/pixel-agents`, assets sous `interface/pixel`.

Pour reconstruire le bundle (développement seulement) : `npm ci --prefix interface/build --ignore-scripts`, puis `node interface/build/build.mjs`. esbuild est épinglé par le lockfile. Aucun build n’est requis pour ouvrir ou redémarrer le laboratoire. L’importeur d’assets refuse toute autre révision amont.

Le lot de visualisation a désormais une première intégration réelle. La recette générale, le dialogue libre, les intégrations entreprise et les travaux de fiabilité ouverts restent à poursuivre.
