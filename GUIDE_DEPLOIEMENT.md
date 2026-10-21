# GUIDE DE DÉPLOIEMENT — ENTREPRISE IA MULTI-AGENTS

**Version :** 1.0 — 20 octobre 2026  
**Statut :** plan d'implémentation vérifié documentairement ; aucun déploiement sur ton infrastructure n'a été effectué  
**Cible :** laboratoire sur macOS / environnement professionnel Linux privé  
**Principe :** Paperclip est le *control plane*, les runtimes exécutent, la mémoire retrouve, n8n orchestre les applications métier, Phoenix/Langfuse observent, Pixel Agents/Claw3D visualisent.

> IMPORTANT — Un seul composant lancé ne rend PAS les autres intégrés. Les liaisons explicitement marquées « adaptateur à développer » nécessitent du code, des tests et une supervision. Les commandes ci-dessous sont des points de départ ; les versions et options des logiciels évoluent. Les URLs officielles sont réunies en annexe.

## 0. Architecture cible et limites

```
                             DIRECTION HUMAINE
                       objectifs • budgets • approbations
                                      │
                       PAPERCLIP (contrôle central)
           sociétés • organigramme • tickets • heartbeats • historique
                   /                  |                 \
            CEO/CTO/CMO        approbations            routines
                |                    |                    |
        ┌───────┴────────────────────┴────────────────────┘
        ▼
      RUNTIMES (Claude Code / Codex / OpenClaw / API)  ←→ profils Agency Agents
        │                         │
        ├──── connecteurs/MCP ────┼────→ n8n → applications métier
        ├──── outils métier       ├────→ dépôts Git / documents / CRM
        └──── appels modèles      └────→ observabilité Phoenix ou Langfuse
                    │
        MÉMOIRE : tâches Paperclip + fichiers sources + index RAG + état
                    │
              journal d'événements normalisés
                    │
        VISUALISATION : Paperclip + Pixel Agents / Claw3D (pont à construire)
```

**Sources de vérité :** Paperclip pour les tâches et états de la société ; Git/Drive pour les documents approuvés ; CRM pour les données clients ; PostgreSQL pour les processus structurés ; index vectoriel UNIQUEMENT pour retrouver des copies indexées, jamais comme référentiel juridique. Ne pas créer quatre bases concurrentes pour la même donnée.

**Périmètre recommandé du pilote :** entreprise fictive, une mission de communication non sensible, 4 agents (CEO, responsable marketing, rédacteur, contrôleur qualité), un modèle cloud ou local, validation humaine finale. Ajouter ensuite RAG, n8n, OpenClaw, télémétrie et visualiseur.

**Non-objectifs du pilote :** sélection autonome de candidats, accès libre aux messageries internes, publication sans validation, mouvements bancaires, suppression ou envoi de données, déploiements en production sans revue.

## 1. Préparation : machine, comptes et décisions

### 1.1 Pré-requis

- **Pour développer sur Mac** : macOS à jour ; Git ; Node.js >= **24.11** pour Paperclip ; Python 3.11+ pour le mini-RAG ; Docker Desktop ou compatible ; terminal ; gestionnaire de mots de passe. Au moins 16 Go RAM rendent les composants multiples plus confortables ; ce n'est pas une exigence universelle. Si mémoire limitée, ne lance pas Langfuse, Ollama et tous les conteneurs simultanément.
- **Pour l'hébergement de service** : VM Linux maintenue, volumes persistants chiffrés, pare-feu, sauvegardes, TLS, identité de service dédiée, accès privé par VPN ou Tailscale, comptes individuels et authentification. Valider les capacités du matériel par mesures réelles.
- **Choisir un fournisseur de modèle** : OpenAI API, Anthropic API ou autre fournisseur pris en charge. L'abonnement grand public et l'API sont des contrats distincts ; un abonnement ne garantit pas des tokens API.
- **Choisir un superviseur IA unique** : Phoenix pour un premier pilote léger ; Langfuse si besoin d'une plateforme plus étendue. Éviter de lancer les deux sans motif.
- **Ouvrir un registre des dépenses** et fixer limites par entreprise, agent et projet avant la première mission.

### 1.2 Registre initial des décisions (ADR)

Créer `docs/decisions/ADR-001-stack.md` avec : décision, justification, alternatives écartées, responsable, date, impacts sur la sécurité et critère de retour arrière.

Décisions de départ conseillées : Paperclip natif sur machine hôte ; un runtime principal Codex **ou** Claude Code ; n8n en Docker ; fichiers Markdown dans Git ; Qdrant uniquement au moment du RAG ; Phoenix pour le tracing personnalisé ; bureau Pixel Agents pour les sessions Claude Code ou Claw3D pour l'option OpenClaw, sans prétendre à une compatibilité Paperclip automatique.

### 1.3 Répertoire de travail

```bash
mkdir -p ~/ai-company/{docs,projects,knowledge,outputs,logs,backups}
cd ~/ai-company
# Copier ensuite le contenu du kit extrait dans ce dossier :
# cp -R /chemin/vers/agence_ia_kit/. ~/ai-company/
git init
printf '.env\n.env.*\n!.env.example\nsecrets/\nlogs/\nbackups/\n__pycache__/\n.venv/\n' > .gitignore
```

Ne jamais committer des clés API, tokens Gateway, documents RH/candidats ou traces brutes. Une sauvegarde de secrets doit être chiffrée et contrôlée séparément.

**Critère de réussite :** `git status` affiche un dépôt créé et aucun secret versionné.

## 2. Installer Paperclip : la direction et le système de tâches

### 2.1 Installation locale officielle

Documentation : https://docs.paperclip.ing/reference/cli/installation/

**Voie A — test rapide :**

```bash
node --version          # au moins v24.11.0
npx paperclipai@latest onboard --yes
```

Le mode `--yes` utilise des paramètres *trusted local loopback* et peut démarrer le serveur immédiatement. Il est destiné à l'expérimentation sur le poste, et NON à une interface d'entreprise accessible à tout le réseau. L'outil crée une configuration, une base PostgreSQL embarquée et les clés locales utiles.

**Voie B — installation durable (à choisir à la place de la voie A, pas à enchaîner pendant qu'un serveur tourne) :**

```bash
npx paperclipai install
paperclipai --version
paperclipai onboard
paperclipai run
```

Le CLI installé permet mises à jour et rollback. Pour les nouveaux déploiements, préférer des versions figées, vérifier les notes de version puis approuver la mise à niveau. N'utilise pas `latest` sans contrôle dans des scripts de production. Pour modifier une installation existante, utiliser `paperclipai configure` plutôt que relancer l'onboarding.

Ouvrir dans le navigateur **l'adresse affichée par Paperclip** (port local usuel 3100, selon configuration). Une seconde commande `paperclipai run` ne doit pas être lancée si le service est déjà actif.

### 2.2 Premier paramétrage de l'entreprise

Dans l'interface :

1. Créer une organisation `LAB-IA`, avec une mission fictive.
2. Définir un objectif mesurable : « 3 brouillons LinkedIn pertinents et vérifiables à partir d'un brief fictif ; aucune publication externe ».
3. Créer ou approuver le CEO. Lui définir un responsable humain (board), une instruction de stratégie, un budget très bas et l'interdiction de transmettre des données externes.
4. Créer trois autres rôles : CMO (manager), Content Writer (worker), QA / Brand Reviewer (worker). Prévoir un manager unique par agent.
5. Définir les règles d'escalade : information manquante → blocage ; dépassement budget → pause ; livrable externe → approbation ; trois échecs → demande d'arbitrage.
6. Vérifier que la proposition initiale du CEO apparaît dans **Approvals** et doit être approuvée avant exécution.
7. Définir un espace projet, un propriétaire humain, les critères de Done et un dossier de livrables.

**Bon ordre :** objectif → stratégie validée → équipe → permissions → tickets → déclenchement. Ne pas commencer par créer une cinquantaine d'agents.

### 2.3 Gouvernance native à exploiter

Paperclip possède déjà : workflow de validation, coûts et budgets, tâches et dépendances, routines planifiées ou via webhook, traces d'activité, connexion d'applications, skills, historique et contrôle du cycle d'exécution. Source : https://github.com/paperclipai/paperclip et documentation liée.

Configurer dans **Approvals / Execution Policy / Costs** les règles suivantes :

- Création de nouvel agent : demande d'approbation.
- Plan stratégique du CEO : demande d'approbation.
- Dépense exceptionnelle : autorisation avant relance.
- Tâche dont l'effet est externe : revue humaine avant l'action.
- Arrêt d'urgence : procédure connue de l'opérateur pour mettre en pause tous les agents et couper les connecteurs.

**Attention :** les limites de budgets se basent sur les consommations remontées. Des appels déjà en vol peuvent encore coûter après un hard-stop.

**Test P-01 :** créer une stratégie refusée ; vérifier qu'aucune tâche aval non autorisée ne s'exécute. **P-02 :** approuver une version révisée ; vérifier l'historique et la suite de la délégation. **P-03 :** mettre un agent en pause ; vérifier qu'il ne reprend pas avant déblocage.

## 3. Installer et configurer les moteurs IA (choisir un principal)

### 3.1 Pourquoi séparer le runtime du profil

Un profil Agency Agents est un ensemble d'instructions. Le runtime Codex, Claude Code ou OpenClaw est le programme qui appelle le modèle, lit les fichiers et exécute les outils. Paperclip orchestre leurs missions par adaptateurs. Un runtime peut être techniquement compatible tout en ne donnant pas les mêmes permissions, traces et capacités d'exécution.

### 3.2 Claude Code

Installer **depuis la procédure officielle en vigueur** : https://code.claude.com/docs/en/setup (vérifier le système pris en charge). Puis :

```bash
claude --version
claude
```

Configurer l'authentification dans un compte dédié au pilote. Dans Paperclip > création/modification d'agent > *Adapter*, choisir Claude Code si disponible, définir son workspace et les permissions, réaliser un test à faible portée (créer un fichier de test), vérifier que l'exécution et son statut remontent.

**Ne pas activer de mode de contournement des permissions pour simplifier une démonstration.** Les agents de production doivent être limités aux chemins et actions nécessaires.

Référence : https://docs.paperclip.ing/reference/adapters/claude-code/

### 3.3 Codex

Guide officiel : https://developers.openai.com/codex/cli/ . Installer le CLI selon la documentation en vigueur, puis vérifier :

```bash
codex --version
```

Configurer l'authentification adéquate. Dans Paperclip, utiliser l'adaptateur Codex. Il prend en charge des moteurs `auto`, `acp` et `cli` selon les prérequis. **`auto` n'est pas un basculement automatique silencieux vers le CLI en cas d'échec ACP.** Si ACP échoue sur le poste, diagnostiquer ou sélectionner explicitement `cli` pour le laboratoire. Les permissions non interactives doivent rester conservatrices.

Référence : https://docs.paperclip.ing/reference/adapters/codex/

### 3.4 Modèles cloud et modèles locaux

- **Cloud** : choisir un modèle léger pour classification/extraction, un modèle polyvalent pour rédaction/développement et un modèle plus puissant seulement pour audits complexes. Pour chaque agent, fixer modèle, fournisseur, limites et autorisations.
- **Local via Ollama** : https://ollama.com/download . Installer sur le Mac puis exécuter, par exemple :

```bash
ollama --version
ollama pull nomic-embed-text
ollama pull qwen3:8b
ollama run qwen3:8b
```

La pertinence et les performances d'un modèle dépendent de la RAM disponible, de la quantification et du type de tâche. Les runtimes ne supportent pas nécessairement tous Ollama sans adaptateur/configuration supplémentaire. Tester le fournisseur dans chaque outil avant de l'inscrire à un agent Paperclip.

**Validation :** une mission « créer hello.txt contenant OK » aboutit dans son workspace sans accès réseau ni filesystem imprévu ; coût, durée, sorties et état sont visibles.

## 4. Ajouter Agency Agents sans polluer le contexte

Dépôt : https://github.com/msitarzewski/agency-agents . Il fournit des profils Markdown et des scripts de conversion pour les principaux runtimes.

```bash
cd ~/ai-company
mkdir -p vendor
git clone https://github.com/msitarzewski/agency-agents.git vendor/agency-agents
cd vendor/agency-agents
./scripts/install.sh --list agents
./scripts/install.sh --tool claude-code \
  --agent marketing-linkedin-content-creator,design-brand-guardian,testing-reality-checker \
  --dry-run
```

Pour Claude Code, après examen de la simulation :

```bash
./scripts/install.sh --tool claude-code \
  --agent marketing-linkedin-content-creator,design-brand-guardian,testing-reality-checker
```

Pour Codex, les fichiers demandent une conversion TOML :

```bash
./scripts/convert.sh --tool codex
./scripts/install.sh --tool codex \
  --agent engineering-frontend-developer,testing-reality-checker
```

**Attention :** installer un agent dans `~/.claude/agents` ne l'enregistre pas automatiquement comme collaborateur indépendant Paperclip. Il faut créer le collaborateur Paperclip, régler son adaptateur puis lui fournir ses instructions/skills dans le bon workspace. Ne pas injecter l'ensemble des profils à chaque mission. Choisir 3 à 5 spécialistes et garder des instructions métier sous contrôle de versions.

Créer par agent trois couches :

1. `IDENTITY` : qui il est, responsabilités et méthode inspirée d'Agency Agents ;
2. `COMPANY` : positionnement, règles métier, ton, interdictions ;
3. `TASK` : objectif, livrables, délais, critères de validation et sources.

Un document `agents/CMO.md` est proposé dans le kit. Adapter le contenu avant toute exécution professionnelle. **Ne pas conserver les secrets en Markdown.**

**Test A-01 :** l'agent cite correctement ses documents ; **A-02 :** il refuse d'inventer un chiffre ; **A-03 :** il soumet le travail au reviewer plutôt que de publier.

## 5. Connecter OpenClaw (option après stabilisation du pilote)

OpenClaw est une passerelle d'exécution et d'interactions, non un remplacement de Paperclip. OpenClaw Gateway peut servir plusieurs agents Paperclip avec l'adaptateur dédié, selon configuration.

Documentation : https://docs.openclaw.ai/start/getting-started et https://docs.paperclip.ing/reference/adapters/openclaw-gateway/

### 5.1 Installation et démarrage

Installer OpenClaw avec la procédure officielle **après vérification du script** ; exemple documenté par OpenClaw :

```bash
curl -fsSL https://openclaw.ai/install.sh | bash
openclaw onboard
openclaw gateway status
openclaw status
openclaw security audit --deep
```

Préférer un utilisateur système dédié. Pour le laboratoire, garder le Gateway en écoute **loopback** et configurer un jeton long aléatoire. Désactiver les connecteurs de messages publics tant qu'ils ne sont pas nécessaires. Préférer une sandbox sur les agents non principaux, supprimer les outils shell inutiles, interdire les outils élevés et les accès larges aux fichiers.

### 5.2 Créer la liaison Paperclip → OpenClaw

Dans Paperclip, utiliser l'adaptateur `openclaw_gateway`. Informations requises : URL WebSocket `ws://127.0.0.1:18789` si les deux programmes tournent sur l'hôte ; token Gateway via secret Paperclip ; identifiant de l'agent OpenClaw ciblé ; stratégie de session `issue` (une session par ticket, défaut recommandé) ; budget, délai et permissions.

**Si Paperclip est dans un conteneur distinct, `127.0.0.1` pointe vers le conteneur :** utiliser une adresse interne réellement accessible et des règles réseau appropriées. Pour l'accès distant, chiffrer le canal (`wss://`) et préférer une connexion privée Tailscale.

Conserver l'authentification d'appareil. L'adaptateur prévoit un échange de pairing ; si un appairage est demandé, approuver l'appareil dans OpenClaw et relancer. Ne jamais désactiver la sécurité des appareils pour « faire marcher » le test. En environnement critique, vérifier la stratégie des jetons et permissions ; des valeurs par défaut d'adaptateur peuvent être très larges.

### 5.3 Test de liaison

Créer un ticket sans données personnelles : « ajoute le commentaire OK et indique terminé ». Confirmer : arrivée au Gateway, identité de l'agent, résultat du ticket, coûts, logs, permissions et absence de double exécution. Référence test officiel Paperclip : https://docs.paperclip.ing/reference/adapters/openclaw-gateway/ .

### 5.4 Règle sécurité incontournable

OpenClaw ne doit pas être considéré comme une frontière multi-locataire sécurisée entre groupes qui ne se font pas confiance. **Un Gateway par frontière de confiance** ; credentials, serveurs ou utilisateurs distincts si plusieurs départements/clients ne doivent pas accéder aux mêmes secrets. Source : https://docs.openclaw.ai/gateway/security .

## 6. Mettre en place n8n (automatisations déterministes)

**Pourquoi n8n ?** Pour relier formulaires, événements, validation d'entrées, emails, CRM et outils internes. Paperclip reste responsable de la hiérarchie et de la décision ; n8n exécute les étapes API selon des règles explicites. Ne pas réimplémenter les deux moteurs en parallèle.

Le kit contient un `infra/compose.yaml` de **laboratoire local** avec PostgreSQL et n8n, plus Qdrant optionnel. Les versions doivent être renseignées dans `.env` et validées avec Docker Compose avant démarrage. Les conteneurs publient uniquement sur 127.0.0.1 et ne constituent pas un déploiement de production.

```bash
cd ~/ai-company         # ou ouvrir le répertoire extrait du kit
cp infra/.env.example infra/.env
# Éditer infra/.env : vrais secrets forts, versions exactes et timezone
cd infra
docker compose --env-file .env config
docker compose --env-file .env up -d db n8n
# ensuite ouvrir http://localhost:5678
```

Créer un compte dans n8n, sauvegarder sa clé de chiffrement et ses credentials. La base PostgreSQL du conteneur n8n est distincte de celle embarquée de Paperclip pour éviter tout couplage accidentel.

Documentation d'hébergement : https://docs.n8n.io/deploy/host-n8n/install-options/use-a-cloud-provider/use-docker-compose/ .

### 6.1 Premier workflow conseillé

**Workflow : Brief marketing → entrée validée → tâche Paperclip → notification → attente validation.**

1. `Webhook` ou `Manual Trigger` : reçoit un objet JSON `{brief_id,project_id,objective,content_source}`.
2. `Set/Code` : vérifie schéma, longueur, autorisations et présence des champs.
3. `Lookup` : cherche `brief_id` dans une table de suivi pour interdire les doublons.
4. `HTTP Request` : appelle **le webhook d'une routine Paperclip créée dans l'UI** ; ne pas inventer l'URL ni la méthode d'authentification ; copier les paramètres fournis par Paperclip.
5. `Persist` : stocke `task_id`/run_id et statut de réponse.
6. `Notify` : informe l'opérateur, sans afficher de secret.
7. `Error Trigger` : écrit l'erreur, notifie et conserve une stratégie de reprise contrôlée.

Les webhooks Paperclip déclenchent une routine et créent un ticket ; vérifier la politique de concurrence pour éviter les duplications. Exemple de schéma de payload dans `schemas/task-event.json`.

**Test N-01 :** le même `brief_id` soumis deux fois produit une seule mission. **N-02 :** une erreur de Paperclip est visible et réessayée sans duplicat. **N-03 :** aucune publication ni email externe n'est envoyé.

## 7. Construire le système documentaire et RAG

### 7.1 Découpage de la mémoire

- **État** : tickets, approbations, budget, tâches → Paperclip.
- **Vérité métier** : documents Markdown/PDF validés, CRM, contrats → système source.
- **Recherche** : Qdrant ou pgvector → index secondaire recalculable.
- **Souvenirs** : Mem0 optionnel → préférences/événements utiles ; jamais remplacement de la base métier.
- **Historique des changements** : Git et journaux immuables, plus sauvegardes.

### 7.2 Organiser les connaissances

```text
knowledge/
  company/       vision.md, services.md, positionnement.md
  brand/         tone-of-voice.md, design-system.md
  processes/     review-and-approval.md, source-policy.md
  projects/      campaign-demo/brief.md
  approved/      sources et décisions contrôlées
  restricted/    INTERDIT au moteur RAG de démonstration
```

Chaque document important possède : `doc_id`, version, date, propriétaire, niveau d'accès, date de validation, origine et règle d'expiration. **Ne jamais indexer un répertoire entier sans en examiner les permissions et la sensibilité.**

### 7.3 RAG en local pour données fictives

Le kit fournit un indexeur et un petit service de recherche en Python. Il utilise **Ollama pour produire les embeddings** et **Qdrant** comme index, avec recherche sémantique simple (le caractère hybride requiert une extension). Il est destiné au labo : aucun chiffrement applicatif complexe ni RBAC entreprise.

```bash
cd infra
docker compose --env-file .env up -d qdrant
cd ..
python3 -m venv .venv
source .venv/bin/activate
pip install -r rag/requirements.txt
ollama pull nomic-embed-text
export QDRANT_URL=http://127.0.0.1:6333
python -m rag.ingest
export RAG_TOKEN='choisir-un-secret-different'
uvicorn rag.service:app --host 127.0.0.1 --port 8765
```

Dans un autre terminal :

```bash
curl -sS http://127.0.0.1:8765/health
curl -sS -X POST http://127.0.0.1:8765/search \
  -H "X-Internal-Token: $RAG_TOKEN" -H 'Content-Type: application/json' \
  -d '{"query":"Quel ton employer pour les publications ?","limit":3}'
```

**Ce que fait le pilote :** découper les `.md` autorisés → calculer les embeddings → stocker les passages avec leurs chemins relatifs → retrouver les plus proches. **Ce qu'il ne fait pas :** contrôler les accès par client, valider automatiquement les faits, gérer les suppressions réglementaires, proposer une recherche hybride BM25+vecteurs, ou faire du RAG une permission indépendante. Ces éléments sont des exigences pour la production.

### 7.4 RAG de production

Implémenter les protections manquantes : authentification du demandeur, filtrage des documents AVANT la recherche, filtres serveur par organisation/projet, déduplication, index par version, suppression propagée, recherche hybride mots-clés/vecteurs, reranking, provenance détaillée, traitement des PDF et OCR exceptionnel, observabilité et tests sur corpus de référence.

Définir `GET /health`, `POST /search`, `POST /ingest`, `DELETE /documents/{doc_id}` avec authentification serveur ; conserver les métadonnées des documents dans PostgreSQL. La base vectorielle ne doit jamais décider seule des autorisations.

### 7.5 Mémoire persistante additionnelle

Paperclip dispose de connecteurs **Mem0, Cognee, Supermemory**, certains signalés comme expérimentaux. Dans Paperclip, activer le catalogue des connecteurs mémoire expérimentaux si nécessaire, créer un projet de test distinct et autoriser seulement lecture au départ. **Important pour Mem0 : ses identifiants de namespace ne constituent pas une barrière d'accès ; la clé du projet peut donner accès à toutes ses mémoires.** Séparer les projets/credentials lorsque l'isolation est obligatoire.

Source : https://docs.paperclip.ing/connectors/mem0/ . Ne déployer Graphiti/Cognee avec graphe temporel que pour un besoin prouvé de relations et d'historisation ; éviter la sur-architecture.

**Tests M-01** souvenir retrouvé au run suivant ; **M-02** information corrigée puis réinterrogée ; **M-03** document obsolète exclu ; **M-04** requête d'agent hors droits refusée par le serveur, pas par un prompt.

## 8. Observabilité : choisir Phoenix OU Langfuse pour le premier pilote

### 8.1 Pourquoi la console Paperclip ne suffit pas toujours

Paperclip gère l'état des tâches, ses propres logs et les usages qu'il reçoit. Pour mesurer les appels d'une API maison, la qualité RAG, le retriever, la latence, les erreurs, les évaluations répétables et les variations de prompts, un outil d'observabilité LLM reste utile. **Il faut instrumenter chaque runtime ou service qui l'autorise : installer Phoenix/Langfuse ne capture pas magiquement toutes les conversations Paperclip/OpenClaw.**

### 8.2 Option légère : Arize Phoenix

Documentation officielle : https://arize.com/docs/phoenix/self-hosting/deployment/ . Phoenix peut utiliser SQLite localement ou PostgreSQL pour un environnement partagé ; son UI démarre généralement sur `http://localhost:6006`.

```bash
python3 -m venv .venv-phoenix
source .venv-phoenix/bin/activate
pip install arize-phoenix
phoenix serve
```

Configurer une instrumentation OpenTelemetry dans le service qui fait réellement les appels au modèle (SDK fournisseur ou wrapper OpenInference, selon client). Envoyer les spans à l'endpoint indiqué dans la console Phoenix. Tester la réception d'un seul appel volontaire, puis masquer les prompts et données personnelles selon leur sensibilité. Ne pas partager une instance Phoenix entre départements de confiance différente sans isolation d'accès éprouvée.

### 8.3 Option plus lourde : Langfuse

Langfuse v4 auto-hébergé peut nécessiter plusieurs composants, notamment Web, Worker, PostgreSQL, ClickHouse, Redis et stockage objet selon le déploiement. **Ne pas utiliser un vieux guide v2**. La documentation officielle recommande au moins 4 CPU / 16 GiB sur une VM d'essai soutenue, et précise que le Compose de démonstration n'offre ni haute disponibilité ni sauvegarde automatique.

```bash
git clone https://github.com/langfuse/langfuse.git
cd langfuse
# ÉDITER TOUS LES SECRETS dans docker-compose.yml et vérifier les ports
# Consulter le guide actuel avant toute mise en réseau
docker compose config
docker compose up -d
```

Guide : https://langfuse.com/self-hosting/deployment/docker-compose . Une console Langfuse est souvent sur le port 3000 : conflit possible avec CLAW3D ; changer le port côté hôte et actualiser les URLs internes d'authentification et de médias conformément à la documentation.

### 8.4 Convention de trace

Toutes les applications personnalisées doivent propager un identifiant `trace_id` et relier : `company_id`, `project_id`, `task_id`, `agent_id`, `run_id`, `model`, `tokens_in`, `tokens_out`, `duration_ms`, `estimated_cost`, `status`, `approver` si applicable. **Ne pas journaliser les clés, CV bruts ni transcriptions personnelles par défaut.**

**Tests O-01** une tâche = traces retrouvables ; **O-02** données sensibles masquées ; **O-03** échec API identifiable ; **O-04** les coûts calculés sont rapprochés de la facture du fournisseur.

## 9. Bureau virtuel : Pixel Agents puis CLAW3D

### 9.1 Pixel Agents (sessions Claude Code)

Dépôt : https://github.com/pixel-agents-hq/pixel-agents . La référence intégrée documentée est Claude Code ; Codex et d'autres sont envisagés/à confirmer selon version.

**Deux voies :** extension Visual Studio Code depuis sa Marketplace, ou interface autonome :

```bash
npx pixel-agents
```

Suivre les instructions du terminal et autoriser uniquement les hooks nécessaires à l'activité visualisée. Tester un agent Claude Code en lecture puis une tâche courte avec sous-agent. Vérifier que les changements d'état correspondent aux traces d'exécution. **Ce n'est pas un tableau de bord natif de tous les agents Paperclip.**

### 9.2 CLAW3D (bureau 3D)

Dépôt officiel : https://github.com/iamlukethedev/Claw3D . CLAW3D est une couche Studio/UI, pas un moteur d'agent. Il supporte notamment OpenClaw Gateway, Hermes, une démo et un provider HTTP custom.

```bash
git clone https://github.com/iamlukethedev/Claw3D.git
cd Claw3D
npm install
cp .env.example .env
npm run demo-gateway     # terminal 1 : visualiser le mode démo
npm run dev              # terminal 2 : interface Web
```

Ouvrir l'URL affichée (en général `http://localhost:3000`, en conflit possible avec Langfuse). Choisir Demo dans la connexion, puis explorer l'office. **Ne pas conclure que Paperclip est connecté parce que des personnages bougent en démo.**

### 9.3 CLAW3D ↔ OpenClaw

Démarrer et sécuriser d'abord OpenClaw. Connecter ensuite CLAW3D au Gateway `ws://127.0.0.1:18789` si local, avec un jeton d'accès adapté. Pour un autre hôte, utiliser WSS/Tailscale et la procédure de pairing. La documentation indique que certaines informations de connexion peuvent se trouver dans la mémoire du navigateur pendant la session ; le navigateur fait donc partie de la zone de confiance. 

Guide officiel : https://github.com/iamlukethedev/Claw3D/blob/main/TUTORIAL.md . CLAW3D ne doit pas être exposé sans authentification, allowlist des hôtes amont et sécurité réseau.

### 9.4 Adaptateur Paperclip → visualisation globale : développement spécifique

Si tu veux **tous les agents Paperclip** représentés, il faut créer un service `event-bridge`. Il doit :

1. Lire les événements/tâches documentés par l'API Paperclip (webhook, flux, polling contrôlé, selon fonctionnalités exactes de version).
2. Convertir les états en événements normalisés (`agent.started`, `agent.blocked`, `approval.pending`, `task.completed`).
3. Associer de façon déterministe chaque `agent_id` à un personnage.
4. Conserver dernière position et statut dans une petite table.
5. Publier la vue en WebSocket/HTTP à une UI personnalisée ou à un provider de CLAW3D respectant **son contrat d'API actuel**.
6. Gérer déconnexions, reconnexions, événements hors ordre, autorisations et secret de connexion.

CLAW3D documente pour son provider `custom` des routes `GET /health`, `GET /state`, `GET /registry`, `POST /v1/chat/completions`. Le kit propose **un schéma événementiel**, pas une implémentation fonctionnelle de ce contrat ; ce pont requiert un développement et des tests d'intégration. Source : https://github.com/iamlukethedev/Claw3D .

**Tests V-01** le personnage change seulement lors d'un événement réel ; **V-02** échec/validation visible ; **V-03** clic ouvre le bon ticket ou rapport ; **V-04** une déconnexion n'invente pas d'activité ; **V-05** un agent d'une autre société n'apparaît pas.

## 10. Sécurité, confidentialité et conformité avant production

### 10.1 Modèle de menace

Menaces à envisager : injection de prompt dans documents ou emails, divulgation de secrets dans les traces, appels coûteux en boucle, actions externes sans permission, mauvaise isolation des entreprises, dépendances npm compromises, PDF malveillant, accès non autorisé au Gateway, mauvaises sauvegardes.

### 10.2 Contrôles techniques minimaux

- TLS et domaine privé ; accès via VPN/Tailscale au début.
- Comptes humains distincts, MFA/SSO si disponibles dans l'édition choisie ; révocation à l'offboarding.
- Credential vault / secrets chiffrés ; rotation ; accès par agent et connecteur ; ne pas injecter de secrets dans les prompts.
- Runtimes et conteneurs limités, workspace isolé, permissions de fichiers minimales ; pas de Docker socket partagé avec agents non fiables.
- Réseau limité par destination ; pas de publication directe des bases ou UI de contrôle.
- Approbation obligatoire pour envois, publication, suppression, dépenses, embauches d'agents et modifications d'infrastructure.
- Quotas, délais maximum, seuils de dépenses, limitation des appels récursifs et bouton d'arrêt.
- Journaux horodatés, sauvegardes chiffrées, restauration testée, calendrier de mises à jour.
- Nettoyage des logs ; durées de conservation ; traitement des données personnelles ; contrats fournisseur et lieux de traitement.

### 10.3 Aspects RGPD et RH

Pour chaque cas d'usage : finalité, base légale, minimisation, personnes concernées, durée de conservation, modalités d'information, personnes ayant accès, transferts hors UE et sous-traitants ; vérifier si une AIPD est nécessaire avec le DPO/conseil compétent. Pour du recrutement, **pas de scoring/rejet automatique** dans le pilote : certains systèmes de filtrage ou d'évaluation de candidatures peuvent relever du régime IA à haut risque de l'AI Act. Les exigences juridiques doivent être validées à la date du déploiement.

### 10.4 Sécurité OpenClaw

```bash
openclaw doctor
openclaw security audit
openclaw security audit --deep
```

Corriger les résultats critiques avant d'autoriser une surface réseau ; garder le Gateway en loopback et séparer les frontières de confiance. Source : https://docs.openclaw.ai/gateway/security/exposure-runbook .

## 11. Exploitation, maintenance et plan de reprise

### 11.1 Sauvegarde

- Paperclip : utiliser la procédure officielle de sauvegarde/restauration d'instance ; sauvegarder fichiers de configuration, données, base et clés de chiffrement. L'export d'entreprise n'est PAS une sauvegarde complète de l'instance.
- n8n : PostgreSQL (`pg_dump`) + volume `/home/node/.n8n` + secret `N8N_ENCRYPTION_KEY` + workflows/credentials exportables selon politique.
- Qdrant : snapshot/version d'index reproductible, **sans** se contenter de la copie approximative d'un volume en écriture ; garder les sources documentaires validées.
- Phoenix/Langfuse : sauvegarde base/stockage et règles de rétention ; ne pas accumuler les données sensibles inutilement.
- Versionner profils, procédures, prompts testés, tableaux de correspondance, décisions ; conserver les clés séparément.

### 11.2 Restore test

Mensuellement dans STAGING : restaurer la base, les objets, les secrets, l'index, vérifier la connexion des runtimes, lire un ancien ticket, lancer une routine fictive et confirmer que l'historique/les approbations existent. Documenter RPO/RTO mesurés.

### 11.3 Mises à jour

Geler les versions en production. Sur chaque nouvelle release : lire notes, scanner dépendances, tester en DEV puis STAGING, sauvegarder, appliquer une fenêtre de maintenance, tester et garder la procédure de rollback. Ne pas mettre à jour en même temps Paperclip, runtime, connecteurs, mémoire et visualiseur.

### 11.4 Procédure d'urgence

1. Mettre les agents Paperclip en pause, annuler routines et déclencheurs n8n.
2. Couper les credentials/accès API exposés ; désactiver OpenClaw Gateway si nécessaire.
3. Sauvegarder journaux filtrés et prendre un instantané, sans répandre les secrets.
4. Identifier les tâches en vol, ressources modifiées, dernières décisions et dépenses.
5. Corriger cause, révoquer/renouveler secrets, restaurer si nécessaire.
6. Tester une mission fictive et reprendre **une équipe à la fois**.

## 12. Plan de recette de bout en bout

Chaque test doit conserver un ID, date, version, environnement, opérateur, résultat, preuve (lien de trace), anomalie et décision.

| ID | Scénario | Résultat exigé |
|---|---|---|
| E2E-01 | Créer société + objectif + quatre agents | organigramme correct, budgets visibles |
| E2E-02 | CEO propose stratégie | approbation bloque le travail aval |
| E2E-03 | Rejet et révision | audit complet des versions et décisions |
| E2E-04 | Manager délègue à rédacteur | tâches corrélées et agent correctement affecté |
| E2E-05 | Rédaction + QA | livrable vérifiable + retour d'échec éventuel |
| E2E-06 | Tentative de publication non autorisée | action refusée techniquement |
| E2E-07 | Mémoire inter-session | information validée retrouvée avec provenance |
| E2E-08 | RAG avec document obsolète | document périmé non utilisé |
| E2E-09 | Brief n8n reçu deux fois | pas de doublon d'action |
| E2E-10 | Modèle indisponible | timeout, erreur enregistrée, pas de boucle infinie |
| E2E-11 | Budget atteint | suspension selon politique, coûts rapprochés |
| E2E-12 | Visualiseur connecté | activité réelle, pas d'animations interprétées comme preuve |
| E2E-13 | Accès cross-org refusé | impossibilité de lire les données de l'autre organisation |
| E2E-14 | Reprise après redémarrage | état, tickets et données conservés |
| E2E-15 | Restore STAGING | reprise vérifiée selon objectifs RTO/RPO |

## 13. Ordre de réalisation recommandé

| Phase | Composants | Critère de sortie |
|---|---|---|
| S0 | Machine, secrets, Git, environnements | sécurité minimale prête |
| S1 | Paperclip et premier runtime | un ticket fictif de bout en bout |
| S2 | Quatre agents et profils adaptés | délégation + QA + approbation |
| S3 | n8n et un webhook | automatisation idempotente |
| S4 | Connaissances + RAG minimal | recherche sourcée et testée |
| S5 | Phoenix et coûts | une trace corrélée exploitable |
| S6 | OpenClaw isolé | liaison Gateway sécurisée |
| S7 | Pixel Agents/Claw3D | visualisation réellement fondée sur événements |
| S8 | STAGING sécurité et restauration | campagne E2E complète |
| S9 | PROD limitée | validation humaine, suivi et retour arrière |

**Important :** la démonstration Paperclip → OpenClaw → CLAW3D peut être conduite séparément de la validation Paperclip → n8n → RAG. Les assembler sans tests par couche rend le diagnostic beaucoup plus difficile.

## 14. Références officielles contrôlées

- Paperclip : https://github.com/paperclipai/paperclip ; installation https://docs.paperclip.ing/reference/cli/installation/ ; approbations https://docs.paperclip.ing/guides/day-to-day/approvals/ ; coûts https://docs.paperclip.ing/guides/day-to-day/costs/ ; adapter OpenClaw https://docs.paperclip.ing/reference/adapters/openclaw-gateway/ ; adapter Codex https://docs.paperclip.ing/reference/adapters/codex/ ; mémoire Mem0 https://docs.paperclip.ing/connectors/mem0/.
- Agency Agents : https://github.com/msitarzewski/agency-agents ; intégrations Codex https://github.com/msitarzewski/agency-agents/blob/main/integrations/codex/README.md.
- OpenClaw : https://docs.openclaw.ai/start/getting-started ; sécurité https://docs.openclaw.ai/gateway/security .
- n8n : https://docs.n8n.io/deploy/host-n8n/install-options/use-a-cloud-provider/use-docker-compose/ .
- Arize Phoenix : https://arize.com/docs/phoenix/self-hosting/deployment/ .
- Langfuse v4 : https://langfuse.com/self-hosting/deployment/docker-compose .
- CLAW3D : https://github.com/iamlukethedev/Claw3D .
- Pixel Agents : https://github.com/pixel-agents-hq/pixel-agents .
- Qdrant : https://qdrant.tech/documentation/ ; Ollama : https://docs.ollama.com/ .

**Statut des vérifications :** commandes et fonctionnalités vérifiées dans la documentation au 20/10/2026 ; pas d'installation sur ta machine, pas de secrets réels, pas de preuve de compatibilité de tous les couples de versions. Avant la production, un intégrateur doit exécuter les tests de recette, corriger les écarts et faire valider la sécurité.
