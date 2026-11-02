# Brief n8n → CMO → Writer → QA

> **Historique.** Le service `8010`, son lanceur et l’export du workflow ont été retirés le 2 novembre 2026 ; ils restent dans l’historique Git. Cette recette n’est plus rejouable en l’état, et ses preuves restent dans `docs/recettes/`.

Le workflow **LAB — brief n8n vers CMO Writer QA (recette contrôlée)** est importé dans n8n, sans publication ni planification. Identifiant : `Q8nChainDemo001AB`.

Cette recette reprend exactement le brief fictif et la stratégie déjà approuvée. Elle ne constitue pas une autorisation d’exécuter automatiquement de nouvelles campagnes métier. Son identifiant fixe est `d5964cb1-45c9-457f-a6c7-32c7ef30d415`. Les deux documents autorisés sont DEMO-001 et DEMO-002 ; leurs versions, empreintes et extraits sont vérifiés à nouveau côté service avant tout lancement.

## Déroulement

1. n8n prépare le brief, demande les deux sources à l’API documentaire et transmet le contexte au service local de coordination.
2. Le service authentifie l’appel, vérifie le périmètre et inscrit la prise en charge sur disque avant de lancer le superviseur.
3. Le superviseur crée un parent Paperclip, lance le CMO, puis le Writer et le QA. Les sous-tâches sont créées par les demandes des agents via le relais borné. Les protections Codex restent actives.
4. Une demande de correction QA peut entraîner une seule révision Writer et une seule relecture QA. Un second rejet reste à examiner par une personne ; il n’entraîne pas une boucle de dépenses.
5. Un verdict PASS laisse la campagne en attente de validation humaine. Les trois agents sont remis en pause avec leurs instructions et réglages initiaux. Aucune publication n’est prévue.

n8n affiche d’abord **prise en charge confirmée**, avec `campaign_complete=false`. Cela prouve le lancement accepté, pas la réussite des contenus. Les traitements modèles continuent dans un processus séparé ; la mission Paperclip et les fichiers de suivi donnent la progression. Une nouvelle exécution du workflow avec le même brief retrouve la campagne et son état courant.

## Idempotence et reprise

Le registre privé `.runtime/n8n-chain/job.json` et un verrou de fichier empêchent un second lancement du même brief. Les variations du score de recherche ne changent pas l’identité de la mission ; un changement des données sémantiques ou du périmètre est refusé. Après redémarrage du service de liaison, le registre reste présent et le workflow retrouve le même parent.

Le registre est écrit avant la création du processus. Si cette création échoue ou si l’état devient incertain, aucun rejeu automatique n’est tenté : l’état exige une revue. Cela évite de répéter à l’aveugle un appel modèle ou une création de tâche. Une reprise après échec d’un modèle doit examiner les preuves et les états Paperclip ; ce n’est pas équivalent à renvoyer le brief. Le test de panne exercé ici porte sur le service de liaison, pas sur la mort du superviseur ou la coupure complète du Mac.

Les fichiers de LAB-14 restent inchangés. Les nouveaux livrables sont isolés dans `projects/campaign-demo/recette-n8n-001/`, avec l’état de campagne dans `docs/recettes/n8n-chaine-001.json`. Les trois essais n8n et contrôles de refus sont documentés dans `docs/recettes/n8n-integration-001.json`.

## Services, clés et suivi

- Le service de liaison écoute sur `127.0.0.1:8010`. Depuis Docker Desktop, n8n le joint par `host.docker.internal:8010`.
- Son en-tête `X-Chain-Token` est stocké dans les identifiants chiffrés de n8n. La copie serveur est dans `.runtime/n8n-chain/token`, hors Git. Aucune clé n’est inscrite dans le workflow exporté.
- Le service ne propose ni commande arbitraire, ni URL de destination au choix, ni changement de société/projet. Le texte des documents ne donne aucune permission.
- Phoenix suit l’acceptation et les étapes supervisées avec l’identifiant du brief ; les étapes Paperclip portent leurs identifiants de ticket et de run. Il s’agit d’enveloppes de supervision, pas d’une capture des conversations internes Codex. Le RAG transmet le même identifiant de brief sur une trace distincte.
- Les traces Phoenix n’exportent pas le contenu. L’historique d’exécution n8n et les fichiers de travail contiennent en revanche le brief et les extraits fictifs nécessaires au traitement. Ne pas y substituer des données sensibles sans revue d’accès et de rétention.

## Démarrer et arrêter

Après le démarrage des autres services, lancer `bash ops/start-coordination.command` depuis ai-company. Le lanceur exige la clé existante et refuse un deuxième serveur sur le même port. Pour arrêter le service de liaison, utiliser Ctrl+C dans sa fenêtre. Cela n’annule pas un processus de campagne déjà lancé : vérifier Paperclip avant tout arrêt global.

Le démarrage automatique à l’ouverture du Mac et la restauration complète des bases, clés et registres restent à éprouver. Ne pas effacer le registre ou changer l’identifiant pour forcer une reprise. Pour une nouvelle recette autorisée, préparer explicitement un nouveau périmètre, ses fichiers et son armement ; ce pilote est volontairement limité à une seule mission.

Le workflow est exécutable manuellement dans l’interface n8n. La recette de déploiement a utilisé la CLI serveur officielle ; elle a créé des exécutions conservées dans la même base n8n. Les anciens workflows n’ont pas été remplacés.

Source : [commandes serveur n8n](https://docs.n8n.io/hosting/cli-commands/).
