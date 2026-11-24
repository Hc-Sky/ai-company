# Sauvegarde et restauration des données du laboratoire

> Mise à jour LAB-41 : la [procédure d’exploitation](EXPLOITATION_LOCALE.md) et les rapports RESTORE-002 étendent la couverture aux contextes, registres des missions et historiques imbriqués. Le présent document et RESTORE-001 restent la preuve initiale.


La recette RESTORE-001 crée un paquet chiffré, puis restaure les données dans des moteurs temporaires séparés. Elle ne redémarre ni Paperclip ni n8n depuis la copie et ne lance aucun agent. Le dernier résultat, le chemin du paquet, son empreinte et les durées mesurées sont dans `docs/recettes/restauration-001.json`.

## Contenu sauvegardé

- **Paperclip** : export PostgreSQL cohérent avec `pg_dump` 18, export SQL natif complémentaire, pièces jointes, journaux de runs, profils d’agents, configuration et clé locale de chiffrement des secrets. Deux campagnes approuvées et l’état de pause des cinq agents LAB sont vérifiés dans la base restaurée.
- **n8n** : export PostgreSQL, fichiers du volume applicatif et configuration avec clé de chiffrement. Le test compare les nombres de workflows, d’identifiants et d’exécutions, déchiffre les identifiants restaurés en mémoire et compare les deux clés locales RAG/coordination aux fichiers restaurés. Aucun identifiant déchiffré n’est exporté ou affiché.
- **Recherche documentaire** : documents sources, snapshots des collections Qdrant, points avec vecteurs et métadonnées, et alias. Les points restaurés sont comparés à ceux capturés, puis une recherche vectorielle est réellement exécutée dans le moteur restauré.
- **Phoenix** : sauvegarde SQLite en ligne incluant les pages validées du journal WAL ; contrôle d’intégrité et présence des traces dans la copie. Les données auxiliaires hors SQLite ne sont pas incluses : aucun dataset d’inférence/expérience n’est utilisé dans ce pilote.
- **Projet** : copie des sources et documents, historique Git des deux dépôts, état du registre de coordination et clés locales nécessaires. Les fichiers sensibles se trouvent uniquement dans le paquet chiffré.

Les sessions de connexion Codex/Claude et les poids des modèles Ollama ne sont pas inclus. Les noms et empreintes des modèles sont conservés ; une réinstallation devra retélécharger les poids et reconnecter les abonnements. Les chemins absolus de configuration devront être adaptés lors d’un changement de machine.

Paperclip possédait déjà des sauvegardes SQL horaires dans son dossier de données. Elles sont distinctes du paquet global et n’avaient pas encore été restaurées dans cette recette. Leur répertoire est désormais accessible uniquement au propriétaire du compte, de même que les fichiers SQL existants. Ces sauvegardes natives ne sont pas chiffrées rétroactivement.

## Chiffrement et emplacement

Le paquet `snapshot.tar.enc` se trouve dans un sous-dossier daté de `backups/`. Il utilise **AES-256-GCM**, un nonce aléatoire et une vérification d’authenticité. Une archive altérée ou une mauvaise clé est refusée avant qu’un fichier déchiffré exploitable soit publié. L’archive et son dossier ne sont accessibles qu’au propriétaire.

La clé du paquet est dans `.runtime/backup-master.key`, avec des permissions réservées au propriétaire. Elle est **hors du paquet et hors Git**. Ne pas la coller dans un chat, l’inscrire dans un rapport ou la joindre au même envoi que l’archive. Sa perte rend le paquet inutilisable. Une conservation séparée et sûre de cette clé sera nécessaire pour une protection contre la perte du Mac.

Le paquet et sa clé restent actuellement sur ce Mac. Aucun transfert hors machine, stockage distant ni planification supplémentaire n’a été effectué. La rotation des paquets globaux n’est pas encore automatisée ; les anciennes archives ne sont pas supprimées par le script.

## Exécuter une nouvelle sauvegarde et sa recette

Depuis le dossier ai-company :

```bash
.runtime/rag-venv/bin/python ops/sauvegarder-restaurer-lab.py
```

La capture exige que les agents LAB soient en pause et qu’aucun workflow n8n ne soit actif. Elle crée un nouveau paquet daté, vérifie les empreintes de tous les fichiers extraits après déchiffrement, puis restaure les données. Le rapport de dernière exécution est remplacé ; les paquets précédents sont conservés.

L’accès au PostgreSQL intégré de Paperclip est stocké dans `.runtime/backup-paperclip-client.env`, hors Git et inclus dans la partie sensible chiffrée du paquet. Aucun mot de passe n’est inscrit dans le programme ou passé dans les arguments des processus. La capture est volontairement limitée à l’instance intégrée locale et à son port actuel ; un autre déploiement devra être configuré explicitement.

## Tester un paquet déjà existant

```bash
.runtime/rag-venv/bin/python ops/sauvegarder-restaurer-lab.py --archive /chemin/du/snapshot.tar.enc
```

Ce mode ne contacte pas les applications sources. Il exige la clé séparée, les outils Python/Node/Docker et les images déjà disponibles correspondant à `infra/restore-images.lock.json`. Il teste exclusivement les données du paquet authentifié ; il ne réalise pas une nouvelle capture.

Les conteneurs de bases de données sont sans réseau. Qdrant et son client de vérification sont sur un réseau Docker interne de test. Aucun port de restauration n’est publié. Les moteurs ne démarrent aucun runtime métier. Les noms et labels de ressources sont propres à chaque exécution ; le nettoyage vérifie leur appartenance avant de les supprimer. Les fichiers temporaires déchiffrés sont supprimés à la fin. Le paquet chiffré et la clé séparée sont conservés.

## Résultats et limites

La restauration des moteurs mesure une récupération de données sur le Mac actuel, avec les images en cache et un petit corpus fictif. Cette durée n’est pas le délai de reprise complète de l’entreprise après perte d’une machine. Les instantanés sont cohérents par moteur ; aucune transaction globale ne fige simultanément tous les services. Le rapport conserve le point de capture et les durées mesurées, sans promettre de RPO/RTO contractuel.

## Sauvegarde automatique (24 novembre 2026)

`ops/sauvegarde-auto.py`, vérifié chaque heure par launchd (`~/Library/LaunchAgents/fr.atelier.sauvegarde.plist`, hors Git : `StartInterval` 3600, `RunAtLoad`, PATH avec `~/.docker/bin`, journal `.runtime/lifecycle/sauvegarde-auto.log`).

- **Tous les deux jours** (dernière sauvegarde de plus de 44 h) : `./atelier backup`, donc capture chiffrée et restauration de contrôle, environ une minute de maintenance.
- **Reportée** tant qu'une étape de l'agence, une mission ou une maintenance est en cours ; réessayée l'heure suivante. Mac en veille ou éteint : faite au réveil.
- **Copie hors de la machine** : `iCloud Drive/Atelier - sauvegardes/<paquet>/snapshot.tar.enc`, écrite sous un nom provisoire puis renommée. La clé n'est jamais copiée.
- **Rotation**, ici et dans iCloud : les 3 derniers paquets et le dernier de chacun des 3 derniers mois ; seuls les dossiers `lab-…` complets sont concernés.
- **Échec** : notification macOS et détail dans le journal. Essai à blanc : `ops/sauvegarde-auto.py --essai --forcer`.
- Premier passage le 24 novembre : copie iCloud identique (SHA-256) et restaurée en moteurs isolés (`PASS_DATA_RESTORE`). Ne pas lancer ce script par `launchctl submit` : launchd le relance en boucle.
- Sur le serveur : même script par cron, `--copie` vers un stockage séparé (ex. Storage Box).

## Reprise sur une nouvelle machine (23 novembre 2026)

Depuis novembre, la sauvegarde contient aussi les données métier (`coordination/sauvegarde_metier.py`) : cerveau SEO, agence SEO, back-office du site, Google, `.env.supabase` et `.env.acces`, `~/Documents/LBT-donnees` et `LBT-cerveau-obsidian` (bases SQLite par copie en ligne cohérente, revérifiées à la restauration de contrôle).

`./atelier reprise --archive <snapshot.tar.enc> --cle <backup-master.key> --remplacer` (`ops/restaurer-atelier.py`), sur la machine d’arrivée juste après `./atelier install` :

1. déchiffre l’archive et vérifie l’empreinte de chaque fichier ;
2. arrête les services ; démarre seul le PostgreSQL intégré de Paperclip et y remplace la base (pg_restore 18) ; reprend la clé des secrets, `.env`, pièces jointes, journaux et profils d’agents (la configuration de la machine est gardée) ;
3. recrée la base et le volume de n8n avec le mot de passe et la clé de chiffrement d’origine, puis les remplit (identifiants lisibles, workflows) ;
4. recharge les collections Qdrant depuis leurs instantanés ;
5. copie missions, assistant, jetons internes, données métier et dossiers LBT ;
6. redémarre et contrôle : agents et états identiques, comptes n8n, points Qdrant, bases métier, portail. Rapport dans `.runtime/recettes/reprise-*.json`.

Refuse une machine qui a déjà un cerveau SEO sans `--forcer`. Non repris : traces Phoenix, connexions Codex et `gh` (à refaire : `./atelier doctor`, `gh auth login`), clone du dépôt du site, modèles Ollama (téléchargés par l’installation).

**Éprouvé** par `ops/tester-transfert-linux.sh` (machine Ubuntu 24.04 jetable, installation à neuf, reprise de la sauvegarde réelle du 23 novembre) : `REPRISE_OK`, 11 agents en pause, n8n 8 workflows / 3 identifiants / 4 489 exécutions et le workflow de coordination actif, 9 collections Qdrant (6 217 points), 18 bases métier identiques, portail et page Site en 200, 48 pages publiées et 9 plateaux. `GARDER=1` garde la machine, `REPRENDRE=<nom>` ne rejoue que la reprise.

La clé `.runtime/backup-master.key` n’est jamais dans l’archive : en garder une copie hors de la machine (gestionnaire de mots de passe), sinon l’archive est illisible si la machine est perdue.

Copie de la clé en texte (app Mots de passe d’Apple, champ Notes de l’entrée « Atelier - clé de sauvegarde », depuis le 23 novembre 2026) : `base64 -i .runtime/backup-master.key | pbcopy` puis coller ; pour la retrouver, copier la ligne puis `pbpaste | base64 -d > backup-master.key` (Linux : `base64 -d`), et passer ce fichier à `--cle`.

Sources officielles : [sauvegarde PostgreSQL](https://www.postgresql.org/docs/18/app-pgdump.html), [snapshots Qdrant](https://qdrant.tech/documentation/tutorials-operations/create-snapshot/), [clé de chiffrement n8n](https://docs.n8n.io/hosting/configuration/configuration-examples/encryption-key/). La sauvegarde SQLite utilise l’API `Connection.backup`, et le déchiffrement n8n la bibliothèque de la version installée.

Pour une ancienne archive après des retraits, utiliser la [préparation documentaire LAB-51](RECONCILIATION_RESTAURATION.md). L’export et la réconciliation ne constituent pas une remise en service.
