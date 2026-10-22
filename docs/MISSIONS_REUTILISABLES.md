# Missions documentaires réutilisables

## Usage dans Paperclip

Créer une tâche non assignée dans **Missions — boîte de réception**, en statut Backlog ou À faire. Indiquer dans la description l'entreprise, l'objectif, le résultat attendu et les contraintes. Le [mode d'emploi LAB-33](http://127.0.0.1:3100/LAB/issues/LAB-33) fournit un exemple.

Le CMO prépare un cadrage. Le bouton **Lancer la mission** autorise ensuite la production et son contrôle. **Revoir le cadrage** arrête ce parcours. Une deuxième confirmation permet de valider le résultat ; son acceptation clôture la tâche après vérification de l'empreinte du livrable.

Une modification du titre ou de la description crée une nouvelle version ; un ancien accord ne peut pas lancer une demande différente. Les anciennes versions et preuves sont conservées. Un commentaire sur une carte en attente la rend à revoir ; ce n'est pas une nouvelle consigne de lancement. Après une erreur technique, aucun appel n'est rejoué automatiquement.

Cette version prend en charge des analyses, benchmarks et contenus documentaires. Le choix des rôles est limité au trio disponible CMO → Writer → QA ; le cadrage adapte objectif, sources et livrables, il ne crée pas un nouvel agent métier arbitraire. Aucune action dans les outils externes.

## Séparation des couches

- **Socle** : Paperclip pour les tâches et confirmations ; n8n pour vérifier les demandes et validations ; superviseur pour l'exécution ; Qdrant/Ollama pour retrouver les sources ; Phoenix pour les traces.
- **Entreprise** : un contexte explicite, ses règles et un catalogue de sources enregistrées.
- **Capacités** : profils adaptés de Agency Agents et trois types documentaires autorisés. Les permissions ne viennent jamais du texte d'une mission ou d'un profil amont.
- **Mission** : demande utilisateur, copie figée des entrées, cadrage accepté, espace Git et livrables propres à la version.

Le moteur ne contient pas d'identifiant de tâche, d'objectif de benchmark, de liste de concurrents ou de nombre de documents particulier. Les contextes et catalogues sont des données dans `coordination/missions-config.json`. En revanche, le rattachement à la compagnie LAB et à sa boîte de réception reste une configuration explicite : ce n'est pas une plateforme multi-entreprises avec droits indépendants déjà éprouvée.

## Contextes enregistrés

**La Belle Table** : onze observations publiques du benchmark, index `lbt_benchmark_public_001`. Ces observations sont datées, et les sites ne sont pas recollectés automatiquement.

**Laboratoire** : deux références techniques non confidentielles, index `lab_reference_001`. Elles permettent de travailler sur le socle sans contextualisation commerciale et ne valent pas un contrôle de santé en direct.

**Prestigious Yachting**, alias **PY**, est **désactivé et reporté à la demande de l'utilisateur**. Deux documents initiaux ont été conservés en réserve, sans historique client ni accès à Notion, Salesforce ou une messagerie. La demande PY LAB-38 a été annulée et son run de cadrage arrêté ; aucune production aval. L'index `py_reference_001` ne donne aucun droit d'accès métier.

Ajouter une activité implique de préparer son contexte, ses sources autorisées et leurs métadonnées, puis d'enregistrer ces données dans la configuration et d'indexer le catalogue avec `ops/indexer-contexte.py --context <contexte-enregistré>`. Le moteur reste identique. Un changement des sources nécessite une nouvelle version de catalogue et des empreintes cohérentes ; il ne remplace pas discrètement le corpus d'une mission déjà acceptée.

Les seules classes actuelles sont les pages publiques et le contexte utilisateur non sensible sélectionné. Les données de clients, historiques de messagerie et procédures confidentielles attendent une étape spécifique de gestion des accès et d'isolation. Les consignes de lecture locale ne constituent pas à elles seules une frontière de confidentialité entre entreprises.

## Exécution et limites

Le service est lié à 127.0.0.1:8012 et se lance avec `ops/start-missions.command`. Le workflow n8n **Missions — dépôt cadrage lancement validation** est le seul à déclencher les transitions via une requête authentifiée sans paramètre de commande. Il vérifie la boîte de réception chaque minute lorsqu'il est publié ; les vérifications sans demande ne consomment aucun appel modèle.

Une mission utilise un appel CMO pour cadrer, puis deux appels après acceptation (production et QA). Une seule correction puis une relecture sont permises, soit cinq appels maximum sur une version complète. Trois cadrages peuvent rester en attente ; les agents sont utilisés séquentiellement puis remis en pause avec leurs paramètres initiaux. Le modèle local sert aux embeddings ; les agents utilisent toujours Codex et son abonnement.

Les traces sont des métadonnées ; elles ne capturent pas toutes les conversations. Les identifiants de run sont affichés dans les tâches. La machine et les services doivent rester démarrés ; un démarrage fiable après redémarrage du Mac, la reprise opérateur des processus interrompus et une nouvelle restauration englobant ces données restent à éprouver.

L'enregistrement des succès n8n est activé pour garder des états consultables. Le premier réglage qui désactivait cet enregistrement avait laissé cinq anciennes lignes affichées running sur la version installée. Un snapshot privé a été conservé et ces seules lignes ont été marquées interrompues, sans inventer de succès ni rejouer de modèles. Les nouveaux passages planifiés sont enregistrés success. Voir `recettes/n8n-missions-history-incident.json`.

## Recette

LAB-34 est une tâche explicitement technique : comparaison des délais à partir des sources existantes, nouveau brief et nouvel espace, avec le moteur commun. Ses confirmations de cadrage et de résultat ont été acceptées par l'opérateur pour tester le mécanisme. Ces acceptations de test ne sont pas des validations métier de l'utilisateur. CMO, production et QA ont réussi ; verdict documentaire PASS ; aucune correction nécessaire. Les états observés et les contrôles figurent dans `docs/recettes/missions-reutilisables-001.json`.

Références : [API Paperclip](https://docs.paperclip.ing/reference/api/overview/), [confirmations dans les tâches](https://docs.paperclip.ing/reference/api/checkbox-confirmations/), [CLI n8n](https://docs.n8n.io/hosting/cli-commands/).

## Versions documentaires — ajout LAB-42

Les nouvelles missions conservent une liaison au catalogue autorisé ; sources modifiées, supprimées ou expirées (30 jours pour les catalogues actuels) bloquent le lancement ou la validation. Une révision de catalogue impose un nouveau cadrage aux missions ouvertes de l’ancienne version. Les missions terminées ne sont pas réécrites. Voir [la procédure de révision et les limites de permissions](CONNAISSANCES_PERMISSIONS.md). Les missions anciennes encore ouvertes, sans liaison documentaire, nécessiteraient également une nouvelle préparation.

LAB-53 : dialogue de clarification dans Paperclip ajouté. Questions natives humaines, reconnaissance ou sélection du contexte actif, réponses conservées dans la version et recadrage avant validation. Deux runs CMO réels dans LAB-54 ; deux défauts corrigés, finalisation du cadrage après revue opérateur, aucune production. 132 tests ciblés réussis. [Usage, preuves et limites](DIALOGUE_MISSIONS.md). Équipe toujours fixe ; sélection de spécialistes et interface dédiée ultérieures.

Internet — premier périmètre LAB-59 livré : liens HTTPS publics acquis automatiquement et recherche native live dans les missions réutilisables. LAB-60 v2 : trois pages, huit images embarquées, recherche et consultation observées, cadrage prêt sans import manuel. 146 tests ciblés et douze essais système passent. Réseau des commandes toujours coupé ; pages privées, rendu JS général et reprise autonome des incidents restent hors qualification. [Usage et preuves](WEB_PUBLIC_MISSIONS.md).
