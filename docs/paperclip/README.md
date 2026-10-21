# Configuration préparée, non appliquée

Le serveur ne peut pas démarrer depuis la session automatisée : PostgreSQL reçoit Operation not permitted pour shmget. Lancer ops/start-paperclip.command depuis le Terminal utilisateur et vérifier http://127.0.0.1:3100.

Le fichier ceo-codex.prepare.json est une configuration préparatoire, pas un agent créé. Codex a été choisi par l’utilisateur et sa connexion ChatGPT a été constatée. Moteur CLI explicite, contournement des protections désactivé, écriture limitée au workspace, réseau des outils désactivé, délai de 120 secondes et déclenchements automatiques désactivés. L’appel au fournisseur du modèle reste nécessaire. Aucun modèle imposé, afin de conserver celui configuré par Codex.

Avant activation : créer LAB-IA, fixer les budgets et vérifier leur sémantique (ne pas supposer que 0 bloque les dépenses), créer le premier agent et contrôler sa configuration effective. Exécuter un unique ticket de test : créer hello.txt contenant OK dans projects/codex-smoke-test. Vérifier le fichier, les traces, le statut et la consommation. Ne pas lancer de tâche périodique.

Après ce test : créer CMO, Writer et QA avec leur hiérarchie et configurer les approbations. Les profils Markdown seuls ne bloquent techniquement ni les actions externes ni les dépenses.
