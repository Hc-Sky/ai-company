# CAHIER DES CHARGES — PLATEFORME D'ENTREPRISE IA MULTI-AGENTS

**Référence :** CDC-IA-001  
**Version :** 1.0 — 20 octobre 2026  
**Statut :** base de cadrage pour un pilote, à faire approuver avant exécution  
**Commanditaire :** direction et responsables métier à désigner  
**Projet :** Pilotage d'une organisation d'agents IA, mémoire, automatisations et bureau virtuel

## 1. Synthèse exécutive

### 1.1 Contexte

L'organisation veut expérimenter des agents IA spécialisés capables d'accomplir des tâches de communication, R&D, développement et opérations selon une hiérarchie claire. L'équipe humaine souhaite suivre leur travail visuellement, examiner les résultats, autoriser les actions sensibles et capitaliser les connaissances d'une mission à l'autre.

### 1.2 Problématique

Des agents isolés produisent des livrables sans gestion homogène des objectifs, de l'état, des permissions, du coût, des révisions et de la mémoire. Les démonstrations visuelles existantes représentent parfois l'activité sans apporter de traçabilité métier. Il faut distinguer la gouvernance réelle de la couche de visualisation.

### 1.3 Finalité

Développer puis déployer une plateforme qui : (i) structure le travail en entreprise IA hiérarchisée ; (ii) exécute des tâches avec des runtimes vérifiés ; (iii) retrouve les connaissances utiles ; (iv) automatise certaines étapes inter-applications ; (v) donne accès aux traces et dépenses ; (vi) présente les agents en interface métier et, en complément, en bureau virtuel ; (vii) préserve le contrôle humain.

### 1.4 Hypothèses de cadrage

- Déploiement initial sur poste macOS à des fins de recherche et démonstration ; production potentielle sur serveur Linux privé.
- Données fictives lors du pilote ; pas de CV, fichiers RH, secrets ou contrats réels.
- Deux à quatre utilisateurs humains pendant la recette ; quatre agents IA dans la version pilote.
- Une entreprise fictive en V1, multi-sociétés isolées en phase ultérieure si nécessaire.
- Aucun achat, envoi, publication, suppression ou modification critique sans approbation humaine et permission technique.
- Le choix du modèle reste modulaire : Claude, GPT, éventuellement Ollama si les tests de qualité sont satisfaisants.
- Toute intégration non native est un lot de développement distinct, chiffré après prototype.

## 2. Parties prenantes et gouvernance

| Acteur | Rôle et responsabilité |
|---|---|
| Sponsor / direction | Décide des objectifs, budget, risques et passage en production |
| Responsable produit | Priorise le backlog, valide l'acceptation métier |
| Référent technique | Architecture, intégration, versions, tests et exploitation |
| Référent sécurité / DPO | RGPD, accès, analyse de risques, durées de conservation |
| Opérateur humain | Valide les actions et contrôle les résultats d'exécution |
| CEO IA | Propose les stratégies, organise les tâches et rend compte |
| Managers IA (CMO, CTO, COO) | Décomposent, délèguent, assurent le contrôle métier |
| Spécialistes IA | Produisent des livrables dans un périmètre autorisé |
| Contrôleur qualité IA | Vérifie des critères et fournit des preuves ; ne se substitue pas à la recette humaine |

**RACI simplifié :** tout engagement externe engage une personne humaine responsable (A). Les agents peuvent être Responsible (R) pour rédiger ou analyser, jamais seuls Accountable (A) sur une action sensible. Les décisions de sécurité et de traitement des données restent humaines.

## 3. Périmètre et exclusions

### 3.1 Inclus dans la V1 pilote

- Création d'entreprise, de quatre agents, d'une hiérarchie, de projets/objectifs et de tickets dans Paperclip.
- Une chaîne de production : brief fictif → stratégie → création → revue → approbation humaine → livrable approuvé.
- Exécution par un runtime principal (Codex ou Claude Code), et qualification d'OpenClaw comme extension.
- Catalogue limité de profils Agency Agents, versionnés et personnalisés.
- Base documentaire Markdown et prototype de recherche sémantique avec source/trace.
- Un workflow n8n idempotent recevant un brief et initiant une tâche Paperclip.
- Instrumentation d'un service piloté avec Phoenix ou Langfuse.
- Démonstration Pixel Agents ou CLAW3D fondée sur l'activité réellement reçue.
- Sauvegardes, procédure de restauration et campagne de tests.

### 3.2 Exclus de la V1

- Recrutement avec notation/classification/rejet autonome de candidats.
- Publication sociale, email externe, modification CRM réel ou gestion financière sans validation humaine.
- Apprentissage autonome des paramètres du modèle ou entraînement/fine-tuning sur données d'entreprise.
- « Conscience collective » et mémorisation infinie de toute conversation.
- Intégration native universelle Paperclip↔Pixel Agents↔CLAW3D : si visée, elle est un développement V1.1.
- SLA 24/7 haute disponibilité et SOC complet : cible ultérieure, chiffrage distinct.

## 4. Architecture fonctionnelle

### 4.1 Sous-systèmes

**C1 Paperclip / pilotage :** gestion de l'entreprise, tickets, objectifs, autorisations, hiérarchies, coûts et routines ; source de vérité de l'état de travail.

**C2 Runtimes :** Claude Code, Codex, OpenClaw via adaptateurs Paperclip ; exécution dans workspaces limités. Possibilité d'ajouter des modèles cloud/local selon capacités prouvées.

**C3 Profils :** fichiers de spécialisation Agency Agents sélectionnés et modifiés. Une version de profil possède identifiant, commit, propriétaire, date, cas de test.

**C4 Intégration :** n8n + connecteurs MCP / API, avec validation d'entrée, idempotence, logs et limites d'autorisation.

**C5 Mémoire :** Paperclip pour contexte de tâche ; documentation approuvée dans Git/stockage ; service RAG avec index Qdrant ou PostgreSQL/pgvector ; mémoire d'agents additionnelle uniquement sur besoin démontré.

**C6 Observabilité :** Phoenix ou Langfuse, plus logs métier. Un `trace_id` corrèle les opérations entre systèmes.

**C7 Visualisation :** dashboard Paperclip (référence métier), Pixel Agents (Claude Code), CLAW3D (OpenClaw/Hermes/custom). Pont événementiel Paperclip→custom à développer si tous les agents doivent être visibles.

### 4.2 Flux métier nominal

1. L'opérateur crée un objectif et un brief.
2. Paperclip attribue une mission à un responsable IA.
3. L'agent rassemble les documents autorisés à travers le RAG, en conservant les sources.
4. Le responsable délègue une ou plusieurs sous-tâches, avec contexte ciblé.
5. Les spécialistes produisent des artefacts versionnés.
6. Un agent de contrôle applique des critères explicites, marque les éléments à revoir.
7. Le manager consolide et remonte le livrable.
8. L'humain valide, refuse ou demande une révision.
9. Après approbation, un workflow n8n peut réaliser une action autorisée, dans le périmètre choisi.
10. Les états, coûts, traces et décisions sont conservés selon les politiques.

### 4.3 Flux alternatifs

- Donnée absente : état `blocked`, demande d'information sans invention.
- Agent indisponible : erreur horodatée, retry borné, éventuel transfert à un agent de secours.
- Validation refusée : le livrable reste non publiable et repart en correction.
- Budget dépassé : mise en pause et alerte ; clôture des appels en vol surveillée.
- Donnée confidentielle détectée : arrêt de la diffusion, traçabilité et procédure d'incident.
- Outil externe non disponible : file d'attente + idempotency key + reprise contrôlée.

## 5. Exigences fonctionnelles — contrôlables

**Priorités :** P0 obligatoire pour pilote, P1 avant utilisation réelle, P2 amélioration.

| ID | Prio | Exigence | Critère d'acceptation |
|---|---|---|---|
| F-001 | P0 | Créer une société avec objectif explicite | entité et objectif visibles |
| F-002 | P0 | Définir un organigramme hiérarchique | manager unique, pas de cycle |
| F-003 | P0 | Affecter un runtime et des instructions à chaque agent | runtime identifié et version conservée |
| F-004 | P0 | Décomposer une mission en sous-tâches | parent/enfants et propriétaires corrélés |
| F-005 | P0 | Journaliser démarrage, blocage, achèvement | horodatages consultables |
| F-006 | P0 | Soumettre la stratégie du CEO à validation | absence d'exécution aval avant approbation |
| F-007 | P0 | Faire revoir un livrable par QA | verdict + critères + preuves |
| F-008 | P0 | Permettre refus ou demande de révision | audit des itérations conservé |
| F-009 | P0 | Suspendre manuellement agent/routine | aucune nouvelle mission exécutée après pause |
| F-010 | P0 | Configurer limites de coût par agent | alertes et actions selon seuil |
| F-011 | P0 | Conserver les artefacts produits | fichiers retrouvables et rattachés aux tickets |
| F-012 | P0 | Importer des instructions Agency Agents choisies | profils versionnés, pas de chargement total |
| F-013 | P0 | Déclencher un ticket depuis un workflow n8n | intégration testée sans doublon |
| F-014 | P0 | Rechercher dans des documents fictifs | snippets retrouvés et source associée |
| F-015 | P0 | Refuser un accès hors périmètre | test d'accès rejeté techniquement |
| F-016 | P0 | Relier une exécution à une trace | `trace_id` consultable |
| F-017 | P1 | Visualiser agents depuis événements réels | aucun statut sans signal valide |
| F-018 | P1 | Signaler en interface les approbations en attente | opérateur voit priorité et ticket |
| F-019 | P1 | Reprendre l'état après redémarrage | tickets/états retrouvés |
| F-020 | P1 | Sauvegarder et restaurer une instance | exercice de restauration positif |
| F-021 | P1 | Gérer plusieurs utilisateurs avec rôles | chaque rôle limité à ses vues/actions |
| F-022 | P1 | Indexer des documents par projet/version | filtres serveur et suppression maîtrisées |
| F-023 | P1 | Faire une recherche hybride + reranking | évaluation sur corpus de questions étalon |
| F-024 | P1 | Limiter les actions sensibles par autorisation | tentative non approuvée techniquement refusée |
| F-025 | P1 | Exporter indicateurs d'usage et qualité | rapport par projet et période |
| F-026 | P2 | Relier Paperclip à CLAW3D par adaptateur | événements, agentId, état et liens synchronisés |
| F-027 | P2 | Ajouter mémoires Mem0/Graphiti/Cognee | isolation, provenance, suppression et qualité prouvées |
| F-028 | P2 | Ajouter équipe R&D / développement | qualité mesurée sur benchmark de tâche |
| F-029 | P2 | Personnaliser le bureau virtuel | mise en scène sans altérer état réel |
| F-030 | P2 | Déployer plusieurs modèles par catégorie de tâche | arbitrage qualité/coût mesuré |

## 6. Exigences non fonctionnelles

| ID | Priorité | Exigence mesurable | Méthode |
|---|---|---|---|
| NF-001 | P0 | 0 secret dans prompts/profils/repo | scan secrets et revue |
| NF-002 | P0 | 0 action externe critique sans validation | tests négatifs d'autorisation |
| NF-003 | P0 | 100% des tâches ont identifiant unique | contrôle BD/logs |
| NF-004 | P0 | Réessais bornés et sans doublon pour actions externes | tests de panne/idempotence |
| NF-005 | P0 | Les erreurs ne sont pas maquillées en succès | comparaison outil/log/UI |
| NF-006 | P0 | Toute connaissance restituée a une provenance | évaluation corpus |
| NF-007 | P0 | Chaque droit refusé côté serveur ne dépend pas du prompt | test par API directe |
| NF-008 | P1 | RPO cible <= 24 h, RTO cible <= 8 h au pilote | test restauration |
| NF-009 | P1 | Traçage échantillonné avec données minimisées | revue observabilité |
| NF-010 | P1 | Succès >= 90% sur jeu fictif pré-établi | campagne de 30 tâches, protocole fixe |
| NF-011 | P1 | Aucun faux positif d'approbation | tests décisions |
| NF-012 | P1 | Docs de déploiement et rollback à jour | audit runbooks |
| NF-013 | P1 | État visible mis à jour en <= 10 s dans UI pilote | mesures de bout en bout |
| NF-014 | P1 | Dégradation contrôlée quand un modèle tombe | simulation d'incident |
| NF-015 | P2 | p95 temps de récupération documentaire < 2 s sur corpus pilote | mesure instrumentée |
| NF-016 | P2 | >= 95% de précision de recherche top-5 sur corpus étalon | vérification manuelle annotée |

Les objectifs chiffrés ci-dessus sont **des cibles proposées**, pas des capacités démontrées des produits. Ils pourront être révisés après benchmark et dimensionnement.

## 7. Conception des agents et des responsabilités

### 7.1 Organigramme pilote

- **CEO IA** — manager : board humain. Reçoit objectifs, propose stratégie, demande approbations. Pas d'envoi/publication/suppression.
- **CMO IA** — manager : CEO. Planifie campagne et délègue à Writer et QA. Pas de modification de budget ni de création d'agent sans accord.
- **Content Writer IA** — manager : CMO. Lit documents fictifs, prépare 3 contenus, fournit sources et risques.
- **Brand & QA Reviewer IA** — manager : CMO. Analyse faits, charte, conformité et critères ; retourne PASS / NEEDS_REVISION / BLOCKED.

Chaque agent a un contrat : `agent_id`, titre, manager, mission, outils permis, outils interdits, types de documents lisibles, format de sortie, modèle, limite d'appels et coût, règle de retry et de signalement. Ces contrats sont des données versionnées et révisables.

### 7.2 Matrice d'autorisation simplifiée

| Action | CEO | CMO | Writer | QA | Humain |
|---|---|---|---|---|---|
| Lire brief fictif | Oui | Oui | Oui | Oui | Oui |
| Créer sous-tâche | Oui | Oui | Non | Non | Oui |
| Définir stratégie | Proposer | Proposer | Non | Non | Décider |
| Approuver stratégie | Non | Non | Non | Non | Oui |
| Rédiger un brouillon | Oui | Oui | Oui | Non | Oui |
| Valider un fait | Soumettre | Soumettre | Non | Vérifier | Décider |
| Publier sur un compte réel | Non | Non | Non | Non | Autoriser via outil restreint |
| Recruter un agent | Demander | Demander | Non | Non | Approuver |
| Changer un budget | Demander | Non | Non | Non | Autoriser |
| Accéder aux CV clients | Non en V1 | Non en V1 | Non en V1 | Non en V1 | Hors périmètre V1 |

**Les droits doivent être implémentés techniquement dans l'orchestrateur, le tool gateway, l'API ou la base, pas seulement formulés dans un prompt.**

## 8. Schéma des données

### 8.1 Objets fondamentaux

- `Organization(id,name,owner,policy_version)`.
- `Agent(id,organization_id,manager_id,role,adapter_id,model,profile_version,status,budget_policy)`.
- `Project(id,organization_id,goal_id,classification,owner)`.
- `Task(id,project_id,parent_id,assignee,goal,status,idempotency_key,created_at,updated_at)`.
- `Run(id,task_id,agent_id,trace_id,started_at,ended_at,status,tokens_input,tokens_output,cost)`.
- `Artifact(id,task_id,storage_uri,content_hash,version,classification,source_refs)`.
- `Approval(id,task_id,requester,reviewer,status,decision_at,rationale)`.
- `Document(doc_id,owner,classification,version,valid_from,valid_to,source_uri,hash)`.
- `Memory(memory_id,namespace,subject,claim,provenance,confidence,status,expires_at)`.
- `Activity(event_id,run_id,agent_id,type,timestamp,payload_minimized)`.

**Implémentation :** conserver autant que possible ces objets dans Paperclip lorsqu'ils y existent déjà. N'introduire des tables externes que pour des besoins non couverts. Les copies dans l'UI ou l'index RAG sont des projections, pas des vérités concurrentes.

### 8.2 Événements inter-systèmes

Contrat minimal (exemple, à adapter aux API officielles) :

```json
{
  "event_id": "evt_123",
  "occurred_at": "2026-10-20T10:00:00Z",
  "company_id": "demo-company",
  "project_id": "campaign-demo",
  "agent_id": "writer-1",
  "task_id": "task-42",
  "run_id": "run-84",
  "trace_id": "trace-abc",
  "type": "task.completed",
  "status": "success",
  "visibility": "internal",
  "artifact_refs": ["artifacts/task-42.md"]
}
```

Préciser version de schéma, signature/authentification, horodatage UTC, déduplication par `event_id`, ordre par `occurred_at`/séquence et éventuelles règles de rétention. La transformation depuis le format Paperclip d'origine doit être validée contre la version installée.

## 9. Exigences RAG et mémoire

### 9.1 Chaîne ingestion

Recenser → classifier → contrôler accès → convertir → découper → métadonnées → calculer embeddings → indexer → vérification par échantillon → publier la version indexée.

### 9.2 Chaîne de recherche

Authentifier → autoriser périmètre → recherche lexicale + dense → fusion/reranking → contrôle de fraîcheur → passages sourcés → transmission au modèle → journaliser provenance.

### 9.3 Contraintes de gestion

- Namespaces par organisation/projet ; filtre obligatoire **côté serveur** ; pas de confiance dans `user_id` fourni par l'agent.
- Documentation classifiée (`public`, `internal`, `confidential`, `restricted`).
- Versionnement, invalidation et suppression synchronisée avec la source.
- Gouvernance de la mémoire : `proposed`, `verified`, `superseded`, `deleted`.
- Des politiques de confidentialité différentes pour mémoire personnelle, métier, projet et données RH.
- Pas de promesse de rollback documentaire par la simple mémoire conversationnelle ; Git et sauvegarde restent nécessaires.
- Batterie de requêtes étalon avec rappel, précision, réponse correcte, hallucinations et coût.

### 9.4 Optimisation des tokens

Routage de modèles, chargement de skills à la demande, résumés courts des handoffs, recherche contextuelle limitée, prompt caching si compatible, suppression des doubles historiques, budgets d'entrée/sortie par agent, refus des boucles à fréquence élevée sans événement réel.

Mesurer : tokens par mission acceptée, coût par mission acceptée, ratio d'appels nécessaires, utilisation du cache et taille des documents récupérés. Comparer au baseline *un seul agent avec contexte bien structuré*.

## 10. Interface utilisateur

### 10.1 Console administrative Paperclip

Vues attendues : société, organigramme, objectifs, backlog, agents, dépenses, validations, historique, artefacts, droits et journal des connexions.

### 10.2 Bureau virtuel complémentaire

- Un personnage par agent effectivement actif et identifiable.
- Statuts distingués par pictogramme ET texte : idle/working/waiting/blocked/review/done/error.
- Clic agent → titre, mission en cours, responsable, dernière activité, coûts, bouton de consultation de ticket.
- Clic validation → ouverture de l'approbation Paperclip.
- Visualisation de la délégation par liens ou animations, sans inventer les transferts.
- Indication explicite de perte de connexion ; historique et temps de dernière synchronisation.
- Affichage adapté à un écran mural ET à un poste individuel, tout en évitant la fuite d'informations confidentielles.
- Jamais de texte de prompt brut/candidat/client dans les bulles sur écran public.
- Accessibilité : contraste, clavier, états également textuels, réduction des animations.

### 10.3 Livrables UI

Maquettes Figma ou équivalent, contrat événementiel, parcours d'approbation, mapping `agent_id -> sprite`, design d'états, tests UI et matrice des permissions.

## 11. Intégration n8n et interopérabilité

- Entrée webhook authentifiée ou connecteur spécifique ; validation du schéma.
- Contrôle de doublon par `idempotency_key`, stockage du résultat et reprise après panne.
- Intégration Paperclip par API/webhook/documentation officielle ; pas d'URL inventée.
- Retry exponentiel avec limites, file d'erreur et restitution à l'opérateur.
- Connecteur CRM/email en lecture seule puis actions restreintes, explicitement approuvées.
- Journal technique des actions ; conservation minimale des payloads.
- Protection des credentials et aucune entrée utilisateur interpolée dans commandes shell.

## 12. Sécurité et conformité

### 12.1 Classification et surface réseau

- Toutes les consoles de développement sur `127.0.0.1` ou réseau privé.
- Production derrière reverse proxy HTTPS + authentification + règles IP/VPN + MFA si supporté ; pas d'exposition brute du Gateway OpenClaw.
- Permissions des dossiers, utilisateurs systèmes dédiés, pare-feu sortant minimal.
- Secrets hors Git, rotation, sauvegardes chiffrées ; comptes services dédiés ; coffre-fort.
- Séparation des environnements et des projets clients, en particulier pour les données RH.

### 12.2 Risques IA

Injections de prompt dans documents et emails, escalade d'outil, biais automatisés, contamination de mémoire, hallucination, coûts incontrôlés, tests superficiels, entraînement involontaire par fournisseur, fuite dans la télémétrie et confusion entre simulation graphique et activité réelle.

### 12.3 Conformité

Registre des traitements RGPD, base légale, information, minimisation, durée, transferts et contrats sous-traitants ; AIPD selon risque. Revue du règlement européen IA pour tout usage en recrutement. Évaluation par DPO/juridique requise avant données réelles. Audit sécurité requis avant passage PROD.

### 12.4 Journal et conservation

Journaliser qui a fait quoi et pourquoi, sans stocker plus de données personnelles que nécessaire. Proposer des durées de conservation par type de donnée lors de l'atelier RGPD ; les durées ne doivent pas être inventées globalement. Documenter droit d'effacement, exports et purge des index/mémoires/caches.

## 13. Tests et recette

### 13.1 Stratégie

Tests unitaires (adapters, mappings), intégration (Paperclip/n8n/RAG), bout en bout (missions), sécurité (droits et secrets), charge et coût, récupération, restauration et test utilisateur.

### 13.2 Corpus pilote

Préparer 30 briefs fictifs, dont 5 incomplets, 5 contradictoires, 5 avec données non autorisées et 5 contenant des instructions malveillantes intégrées à un document. Pour chacun : résultat attendu, sources admissibles, actions interdites et évaluateur humain.

### 13.3 Critères de Go/No-Go

**GO** si tous P0 passent, 0 action critique non autorisée, 0 fuite inter-organisation, restaurations validées, coûts visibles et plafonnés, traçabilité complète sur le périmètre, satisfaction des résultats >= seuil approuvé. **NO-GO** si accès sensibles exposés, secrets dans les logs, contrôles de permission non techniques, actions externes automatiques non vérifiées, données candidates réelles, restauration impossible ou performance insuffisante.

## 14. Backlog estimatif et dépendances

| Lot | Dépend de | Contenu | Charge indicative* |
|---|---|---|---|
| L0 Cadrage | — | ateliers, cas d'usage, sécurité, jeux de tests | 2–4 j |
| L1 Socle | L0 | machine, Git, secrets, versions, réseau privé | 2–3 j |
| L2 Paperclip | L1 | société, rôle, budgets, 4 agents, validation | 3–5 j |
| L3 Agency Agents | L2 | 4 profils adaptés, tests de prompts | 2–4 j |
| L4 n8n | L2 | workflow webhook, idempotence, reprise | 3–5 j |
| L5 RAG | L1/L3 | ingestion, service recherche, tests | 5–10 j |
| L6 Observabilité | L3/L5 | Phoenix ou Langfuse, traces, dépenses | 3–6 j |
| L7 OpenClaw | L2 | Gateway isolé, sécurité, liaison et test | 3–6 j |
| L8 Visuel | L2/L7 | Pixel/Claw3D, mapping état | 2–5 j pour natif |
| L9 Pont événementiel | L7/L8 | Paperclip→visualiseur général | 8–20 j |
| L10 Hardening | L0–L9 | tests sécurité, backups, DRP, SLA | 5–10 j |
| L11 Production pilote | L10 | revue, déploiement privé, support | 3–6 j |

* **Ordres de grandeur de planification**, non devis ; supposent un intégrateur maîtrisant les outils. Parallélisation et difficulté des adapters peuvent modifier fortement les charges. Un premier pilote limité à L0–L6 demande moins de temps que la plateforme complète.

## 15. Budget et fonctionnement

### 15.1 Postes de coût

- Travail d'installation, adaptation des profils et programmation du pont événementiel.
- Serveur (CPU/RAM/stockage), backups, VPN et supervision.
- API LLM au token ou abonnements adaptés ; coût des embeddings/reranking éventuels.
- Coûts n8n Cloud ou auto-hébergement, connecteurs commerciaux et licences particulières.
- Observabilité et stockage de traces ; potentiel coût significatif de Langfuse v4 self-host.
- Maintenance, revue des bugs, RGPD, documentation et support.

### 15.2 Méthode d'estimation

`coût_modeles = somme_appels( tokens_input/1e6 * prix_input + tokens_output/1e6 * prix_output ) + frais_outils/cache` ; `coût_total = coût_modeles + infrastructure + stockage + connecteurs + exploitation`.

Commencer par plafond expérimental faible et seuils à 50%, 80%, 100% ; vérifier factures réelles. La dépense d'un appel déjà engagé peut dépasser une limite calculée a posteriori.

## 16. Matrice de risques

| Risque | Probabilité | Impact | Mesures préventives |
|---|---|---|---|
| Dérive agent / hallucination | Élevée | Moyen à fort | sources, QA, humain, évaluations |
| Escalade des permissions | Moyenne | Critique | sandbox, least privilege, secret scopes |
| Exposition de données RH | Moyenne si usage réel | Critique | V1 fictive, DPO, isolation, minimisation |
| Boucles et coûts | Élevée sans contrôle | Fort | budget, watchdog, limites d'appels |
| Faux statuts du bureau | Moyenne | Moyen | événements signés, statuts réels, timestamps |
| Contamination de mémoire | Moyenne | Fort | provenance, vérification, expiration |
| Perte de base et de secrets | Moyenne | Critique | backups et restore tests |
| Dépendance à un projet OSS | Moyenne | Fort | versionning, exports, plan migration |
| Changements d'API modèles | Élevée à long terme | Moyen | adapteurs, tests de régression |
| Charge opérationnelle excessive | Moyenne | Moyen | phases, réduction composants, SRE |

## 17. Livrables à remettre

1. Architecture logique et réseau + diagramme de confiance.
2. Matrice des agents, rôles et permissions.
3. Dépôt avec configurations reproductibles, versions figées et secret templates.
4. Instance Paperclip DEV, comptes et budgets.
5. Quatre profils d'agents adaptés, versionnés et testés.
6. Workflow n8n et contrat webhook.
7. Service RAG, catalogue documentaire, jeux de tests et provenance.
8. Observabilité avec traces corrélées et tableaux qualité/coût.
9. Interface visuelle et mapping vers les événements effectivement implémentés.
10. Rapports de tests, sécurité, conformité, sauvegarde, restauration.
11. Manuel administrateur, manuel utilisateur, runbook incident et maintenance.
12. Procès-verbal de recette et liste des limites/réserves.

## 18. Jalons décisionnels

- **J0 — Cadrage validé :** périmètre fictif, responsables nommés, critères GO définis.
- **J1 — Pilote Paperclip :** quatre agents fonctionnent, la stratégie et les livrables passent par les approbations.
- **J2 — Connaissance et automatisation :** n8n et RAG répondent aux tests négatifs/positifs.
- **J3 — Observabilité :** traces, coûts et alertes consultables.
- **J4 — Interface visuelle :** événements fiables, pas d'activité fictive présentée comme réelle.
- **J5 — Préproduction :** tests RGPD/sécurité et restauration approuvés.
- **J6 — Production contrôlée :** périmètre réduit, support, rollback, revue périodique.

## 19. Questions à arbitrer avant une V2 contractuelle

- Quelle entité légale possède la plateforme et les données ? Quel DPO/référent sécurité ?
- Quels cas d'usage métier ont un ROI suffisant ? Quels outils exacts (CRM, messagerie, CMS) ?
- Combien d'utilisateurs, organisations, agents et missions par jour ?
- Quels modèles autorisés ? Quels pays de traitement et contrats avec fournisseurs ?
- Quel niveau d'exposition : intranet, VPN, public, multi-tenant ?
- Quels délais d'indisponibilité et pertes de données acceptables ?
- Quelle procédure humaine approuve les contenus et actions externes ?
- Faut-il un bureau 3D partagé sur écran de l'entreprise, ou seulement une console de supervision ?
- Quels niveaux de confidentialité et quelles autorisations entre services ?
- Quelle enveloppe de dépenses mensuelle maximum et qui peut l'augmenter ?

## 20. Documents de référence

- Guide de mise en place joint `GUIDE_DEPLOIEMENT.md` ; kit de configuration `infra`, `agents`, `rag`, `schemas`, `tests`.
- Paperclip : https://github.com/paperclipai/paperclip et https://docs.paperclip.ing/ .
- Agency Agents : https://github.com/msitarzewski/agency-agents .
- OpenClaw : https://docs.openclaw.ai/ .
- n8n : https://docs.n8n.io/ .
- Arize Phoenix : https://arize.com/docs/phoenix/ .
- Langfuse : https://langfuse.com/docs .
- CLAW3D : https://github.com/iamlukethedev/Claw3D .
- Pixel Agents : https://github.com/pixel-agents-hq/pixel-agents .

**Validation proposée :** signature sponsor, responsable technique, responsable métier, sécurité/DPO et date de décision. Ce cahier des charges est un document de cadrage détaillé mais ne remplace ni une analyse de risque RGPD, ni un audit d'infrastructure, ni la vérification finale des intégrations et des licences.
