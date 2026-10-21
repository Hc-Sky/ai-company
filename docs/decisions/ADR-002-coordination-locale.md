# ADR 002 — Relais limité de coordination sur le Mac

21 octobre 2026. Périmètre : laboratoire fictif LAB-IA uniquement.

## Diagnostic

Le run CMO de la campagne précédente avait échoué à joindre Paperclip depuis sa sandbox réseau. Le filtrage natif networkScope de l’adaptateur installé refuse les plates-formes autres que Linux. Le code local de adapter-utils/local-process-sandbox.js le confirme. Il ne faut donc pas appliquer ces réglages Linux au Mac en supposant qu’ils protègent les appels.

Codex propose un proxy avec règles par domaine, mais les règles normalisent les hôtes en retirant les numéros de port. Autoriser 127.0.0.1 ne restreint donc pas l’accès à Paperclip:3100. Deux sondes sans modèle ont confirmé le refus des services locaux avec réseau désactivé, puis la joignabilité de Paperclip:3100 et Qdrant:6333 avec l’hôte local autorisé. Aucun profil d’agent n’a été changé par ces sondes.

Références : [permissions Codex, règles de domaines](https://learn.chatgpt.com/docs/permissions), [adaptateur Codex Paperclip](https://docs.paperclip.ing/reference/adapters/codex/). La restriction Linux est vérifiée dans la version installée ; elle n’est pas déduite d’une compatibilité générale de la documentation.

## Décision et fonctionnement

Conserver le réseau des commandes des agents désactivé. Pour la recette, lancer un relais ponctuel côté opérateur. Le CMO écrit une demande JSON dans son espace autorisé ; le relais contrôle cette demande, appelle une route fixe de Paperclip et écrit une réponse que le CMO peut lire.

Le relais n’écoute aucun port et n’exécute aucune commande fournie par le demandeur. Il ne donne aucun credential d’administration au modèle. Son autorisation privée fixe un parent, un run CMO, une expiration et un identifiant de demande. L’organisation, le projet et le destinataire Writer sont fixés dans le code de cette recette. L’unique action permise est la création d’une tâche Writer sous ce parent. L’agent ne peut choisir ni URL, ni autre organisation/projet, ni opération de suppression, ni permission, ni modèle, ni statut privilégié. Le relais ne lance pas le Writer.

L’identifiant de demande sert à retrouver une tâche déjà créée si une réponse est perdue. Le verrou empêche deux relais concurrents de traiter la même autorisation. Les demandes et réponses sont bornées, les liens symboliques sont refusés ; le traitement utilise un descripteur de dossier pour ne pas rediriger les écritures si le dossier est remplacé.

## Résultats

- Test réel LAB-DELEGATION-001 : PASS, parent LAB-12, enfant LAB-13, run CMO réussi.
- Le CMO a écrit la demande et son constat après réception de la réponse. Aucune création manuelle de tâche enfant pendant ce test : le relais a appliqué la demande.
- Aucune exécution Writer sur cette tâche : agent resté en pause et métadonnées d’exécution de la tâche absentes. Aucun envoi ni publication.
- Le relais ponctuel s’est terminé ; aucun service de surveillance permanent ajouté. Instructions, délai et réglages initiaux du CMO restaurés ; agents en pause.
- Sept tests automatisés passent : création/reprise, demandes hors périmètre, expiration/run inactif, parent d’une autre organisation, liens symboliques/taille, remplacement de dossier et traitement du relais avec une API simulée.

Rapport : docs/recettes/delegation-relais-001.json. Fichiers observables : projects/campaign-demo/recette-delegation/.

## Limites et suite

C’est un outil de laboratoire exécuté sous le compte de l’opérateur et autorisé pour une mission précise. Ce n’est pas une frontière de sécurité entre utilisateurs ou agents hostiles partageant le même compte Mac. Le contrôle du run actif et de l’autorisation borne la mission ; il n’atteste pas cryptographiquement l’auteur d’un fichier dans un espace partagé.

Le test valide la création d’une tâche via relais, pas l’accès API natif du CMO, ni le suivi général de tâches, ni une campagne autonome CMO → Writer → QA. Ne pas présenter ce résultat comme l’autonomie complète de l’entreprise IA. Toute extension d’opérations ou de destinataires doit garder une liste fermée et des tests négatifs.

Prochaine recette : utiliser ce mécanisme dans un flux de rédaction puis QA, conserver un arrêt avant toute publication et la décision humaine finale. La validation des brouillons de la campagne précédente reste indépendante et en attente sur LAB-9.

Retour arrière : arrêter le processus ponctuel si encore actif ; laisser les agents en pause. Les fichiers du relais peuvent rester versionnés, sans aucun effet tant qu’aucune nouvelle autorisation opérateur n’est créée. Ne pas réutiliser une autorisation expirée ni relancer un modèle pour simplement relire le rapport.


## Extension vérifiée — chaîne LAB-CHAINE-001

Le relais accepte désormais deux autorisations distinctes : create_writer_task, seulement depuis le run CMO de la mission autorisée, et create_qa_task, seulement depuis le run Writer d’une sous-tâche rattachée à cette mission. Le rôle destinataire reste fixé par le code. La tâche source, le run et le parent sont vérifiés côté serveur ; la demande ne peut pas les élargir. Le dossier supplémentaire autorisé est strictement recette-chaine-001, avec noms de demandes/réponses fixes.

Pour cette chaîne, les tâches sont créées en backlog pour éviter la récupération native des tâches assignées à un agent en pause. Le superviseur reprend ensuite l’agent, promeut la tâche et demande un seul lancement, puis restaure les réglages. Un blocage d’un autre type n’est pas levé automatiquement.

Résultat : LAB-14 CMO → LAB-15 Writer → LAB-16 QA ; trois runs réussis, trois brouillons PASS. Un premier arrêt a révélé l’état stranded_assigned_issue de LAB-15 ; le traitement a été corrigé et la même tâche reprise, sans relancer le CMO ni créer de doublon. Après cette reprise, Writer puis QA se sont enchaînés. Le parent reste en revue humaine. Aucune publication autorisée.

Douze tests automatisés ciblés passent : neuf sur le relais et ses périmètres, trois sur le verdict QA et la récupération de tâche en pause. La correction de contenu est bornée à un retour Writer puis QA, mais n’a pas été exercée sur des modèles réels puisque le lot a passé la première QA. La création des tâches est déléguée via le relais ; le démarrage des runs reste orchestré par le superviseur déterministe, lancé manuellement pour cette recette.
