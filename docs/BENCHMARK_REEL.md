# Premier cas réel — benchmark La Belle Table

> **Historique.** Le service `8011`, son lanceur, son exécuteur et l’export du workflow ont été retirés le 2 novembre 2026 ; ils restent dans l’historique Git. Ce parcours n’est plus rejouable en l’état. Les benchmarks passent par les missions (`8012`), et leurs preuves restent dans `docs/recettes/` et `projects/`.

## Parcours effectivement préparé

Mission fixe `LBT-BENCHMARK-001`, projet Paperclip La Belle Table — benchmark réel, parent LAB-29. Workflow n8n manuel `LbtBenchmark001A`, nommé « La Belle Table — benchmark réel CMO Writer QA ».

1. Collecte opérateur de dix pages publiques, extraction textuelle et empreintes. Une onzième observation est une transcription ciblée du menu, lu dans le navigateur lors de la préparation précédente ; cette différence de méthode est conservée.
2. Embeddings Ollama `nomic-embed-text` et index Qdrant distinct `lbt_benchmark_public_001` : onze observations, 68 fragments. Les deux documents fictifs et leur index sont conservés séparément.
3. n8n appelle `/context` puis `/benchmark` sur le service local 8011, avec son identifiant chiffré existant. Les résultats RAG couvrent chaque document ; les fichiers complets restent accessibles pour vérifier les citations.
4. Superviseur déterministe : CMO (cadrage), Writer (synthèse concurrentielle), QA (contrôle des preuves). Instructions temporaires adaptées de trois profils Agency Agents, révision amont fixe. Une correction puis une relecture au maximum.
5. Livrables et identifiants de runs rendus visibles en commentaires des sous-tâches et rapport final dans LAB-29. Validation humaine attendue ; aucun envoi ni publication.
6. Traces Phoenix à partir des services de contexte et de supervision, avec `brief.id` commun ; les conversations complètes ne sont pas exportées.

Ce parcours n'est pas une veille autonome : les agents n'ont pas de réseau et ne choisissent pas de nouveaux sites. La collecte publique est bornée par l'opérateur ; l'analyse est réellement confiée aux agents Paperclip. Les transmissions interétapes sont déclenchées par le superviseur, pas créées par les agents via le relais de la campagne fictive.

## Agency Agents

Dépôt [Agency Agents](https://github.com/msitarzewski/agency-agents), commit `4e3ac3ca6604c75113f52c695dbddcc7af928b46`. Références retenues : Trend Researcher pour CMO, Research Synthesist pour Writer, Reality Checker pour QA. Fichiers amont et licence conservés dans `vendor/agency-agents/` ; adaptations dans `projects/benchmark-la-belle-table/profils/` avec empreintes, propriétaire et cas de test.

Les outils, commandes de capture, promesses de résultats et exigences de certification production des profils amont ne sont pas hérités. L'identité, les règles de l'entreprise et la mission sont explicitées. Les profils sont chargés dans les instructions des agents pendant chaque run ; les réglages et instructions du pilote sont restaurés ensuite. Aucune installation globale ou exécution de script amont.

## Démarrage et reprise

Le service de cette mission se lance avec `ops/start-benchmark.command` et reste lié à 127.0.0.1:8011. Le workflow n8n est importé, non publié, et lancé manuellement. [Documentation officielle n8n](https://docs.n8n.io/hosting/cli-commands/).

Le registre privé `.runtime/benchmark-lbt/job.json` interdit un second lancement automatique de la même mission. Une panne après enregistrement impose une revue ; elle ne provoque pas de rejeu. Le script de reprise ne couvre que l'échec préalable spécifique d'absence de dépôt Git, après vérification du run en échec et réutilisation des mêmes sous-tâches.

Deux prérequis manquants ont été rencontrés et conservés : affectation obligatoire d'un responsable sur le parent en cours ; dépôt Git local obligatoire pour `codex_local`. Le premier échec n'avait créé aucune tâche ; le second avait créé LAB-30/31/32 mais le moteur avait refusé le lancement avant analyse. Le projet dispose désormais de son dépôt et de son workspace Paperclip. La reprise Git est une intervention opérateur, distincte du dispatch n8n initial.

## Preuves à lire

- `projects/benchmark-la-belle-table/EXECUTION.json` : état observé, vrais runs, usage disponible, verdict et empreintes.
- `projects/benchmark-la-belle-table/execution/` : seuls livrables réellement produits par les agents.
- `projects/benchmark-la-belle-table/INCIDENT_AVANT_LANCEMENT.json` : premier arrêt sans run.
- `projects/benchmark-la-belle-table/BENCHMARK.md` : ancienne préparation opérateur, jamais présentée comme production des agents.

Le statut PASS documentaire ne vaut ni approbation humaine ni validation des conditions commerciales actuelles. Les prix sont des observations datées et non des devis. Le fonctionnement continu, de nouveaux briefs, un corpus privé et la reprise sur une autre machine restent hors de cette mission.
