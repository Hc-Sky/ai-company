# Installer L’Atelier sur une machine

Une seule commande, relançable sans risque : ce qui existe déjà n’est ni recréé ni écrasé. Si une maintenance est active, elle attend d’abord votre revue : relancer alors avec `--lever-maintenance`.

```sh
git clone https://github.com/Hc-Sky/ai-company.git
cd ai-company
./atelier install
```

Ajouter `--yes` pour accepter l’installation des logiciels manquants, et `--sans-modeles` pour ne pas télécharger les modèles Ollama.

## Commandes

| Commande | Effet |
| --- | --- |
| `./atelier install` | Installe et démarre tout |
| `./atelier doctor` | Vérifie les services, Codex et le chiffrement du disque |
| `./atelier start`, `stop`, `restart`, `status` | Pilote les services |
| `./atelier test` | Lance la suite de tests locale |
| `./atelier backup` | Sauvegarde chiffrée et restauration de contrôle |

## Ce que fait l’installation

1. Installe ce qui manque : Python 3.12, Node 24 et Docker, plus Ollama sous macOS. Demande confirmation, sauf avec `--yes`.
2. Crée l’environnement Python à partir de `rag/requirements.lock.txt`.
3. Génère les secrets locaux, hors Git : `infra/.env` et les jetons de `.runtime/`.
4. Installe Paperclip et, si besoin, Codex, aux versions figées.
5. Démarre les conteneurs (n8n, PostgreSQL, Qdrant, Phoenix ; Ollama aussi sous Linux) et les services Python.
6. Crée l’entreprise Paperclip et ses agents, en pause, et active la routine n8n. Les identifiants vont dans `.runtime/instance.json`.
7. Télécharge les modèles Ollama et indexe le corpus de référence du laboratoire.

## Ce qui reste manuel

- **Connexion Codex :** `./atelier doctor` affiche la commande. Elle demande votre compte et ne peut pas être automatisée.
- **Chiffrement du disque** de la machine.
- **Accès depuis un autre poste :** les services écoutent sur `127.0.0.1`, et le portail n’a pas de comptes utilisateurs. Sous Linux seulement, un relais expose aussi le portail sur `172.30.0.1:8012` aux conteneurs de ce réseau interne, pour la routine n8n ; le sous-réseau `172.30.0.0/24` doit être libre. Passer par un tunnel SSH ou un VPN. Ne jamais l’exposer directement sur Internet.
- **Accès de l’équipe sur un serveur (Cloudflare Access, `coordination/acces.py`) :**
  1. Dans Cloudflare Zero Trust (gratuit jusqu’à 50 personnes), créer une application *Self-hosted* sur le nom public choisi (ex. `atelier.labelle-table.com`) : politique « Allow » avec la liste des e-mails de l’équipe, connexion par code à usage unique ou Google. Noter l’étiquette **AUD** de l’application et le domaine de l’équipe (`<equipe>.cloudflareaccess.com`).
  2. Sur le serveur, installer `cloudflared` et créer un tunnel qui envoie ce nom public vers `http://127.0.0.1:8012`. Aucun port entrant à ouvrir.
  3. Écrire `.env.acces` à la racine (hors Git) : `ATELIER_ACCES_HOTE=atelier.labelle-table.com`, `ATELIER_ACCES_EQUIPE=<equipe>.cloudflareaccess.com`, `ATELIER_ACCES_AUD=<AUD>`, puis relancer le portail.
  4. Vérifier : sans connexion Access, l’adresse publique répond 403 ; après connexion, l’Atelier s’ouvre. Toute requête arrivée par Cloudflare doit porter un jeton Access valide (signature, application, émetteur, dates), sinon 403 ; les requêtes locales du serveur (n8n et `/tick`, scripts) restent permises. Sans `.env.acces` (le Mac), rien ne change.

- **Serveur Linux :** `infra/systemd/atelier.service` relance l'Atelier au démarrage de la machine (installation en tête du fichier). Sur un petit serveur partagé, `infra/compose.machine.yaml` (hors Git, lu au démarrage et à la reprise s'il existe) porte les réglages propres à la machine, par exemple des plafonds `mem_limit`. Depuis un poste qui garde son propre Atelier sur 8012 : `ATELIER_ACCES_TUNNEL_SSH=18012` dans `.env.acces` du serveur, puis `ssh -N -L 18012:127.0.0.1:8012 …` et http://localhost:18012.

## Limites à connaître

- **Installation à neuf = instance vide.** Vos missions, dossiers et corpus privés ne sont pas dans Git. Pour les retrouver sur une autre machine : `./atelier backup` sur l’ancienne, puis, sur la nouvelle juste après `./atelier install`, `./atelier reprise --archive <snapshot.tar.enc> --cle <backup-master.key> --remplacer` (voir `docs/SAUVEGARDE_RESTAURATION.md`).
- **Missions sous Linux non qualifiées.** L’isolation des commandes de Codex a été éprouvée sous macOS uniquement. Sous Linux, son précontrôle doit réussir avant chaque étape ; il reste à éprouver.
- **Version de Codex sous macOS.** Elle suit les mises à jour de l’application ChatGPT, donc elle n’est pas figée.
- **Linux :** les commandes d’installation automatique visent Debian et Ubuntu. Ailleurs, installer les prérequis à la main puis relancer.

## Réutiliser pour un autre projet

Copier `atelier`, `ops/installer.py` et écrire un `stack.json` : versions, paquets, fichiers Compose, secrets à générer, modèles, scripts à lancer après le démarrage, contrôles de santé. Le moteur ne contient rien de propre à L’Atelier ; ce qui l’est se trouve dans `stack.json`, `ops/gerer-laboratoire.py` et `ops/provisionner-instance.py`. Il faut fournir l’équivalent de ces deux scripts pour le nouveau projet.

## Vérifier l’installation

`ops/tester-installation-linux.sh` rejoue une installation à neuf dans une machine Ubuntu jetable, sans toucher au laboratoire local : il installe, relance pour vérifier l’absence de doublon, lance les tests et contrôle n8n, le portail et les agents.
