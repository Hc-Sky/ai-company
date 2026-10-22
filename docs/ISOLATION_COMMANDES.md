# Isolation des commandes des missions — LAB-42

Le lanceur `ops/codex-mission-isole` est appliqué temporairement par le superviseur aux étapes des nouvelles missions réutilisables. Les configurations permanentes des agents sont restaurées après chaque étape. Les anciennes campagnes de démonstration conservent leur lanceur initial ; elles ne bénéficient pas de cette qualification.

## Frontière éprouvée

Sur ce Mac, Codex CLI 0.163.0-alpha.11 applique un profil de permissions fixe aux commandes qu'il exécute : lecture du dossier précis de la mission et des chemins système minimaux ; écriture dans `execution/` ; réseau des commandes désactivé, y compris vers les services locaux. Les options permettant de changer le périmètre, reprendre une session ou activer la recherche sont refusées par le lanceur. Les sessions sont éphémères. L'environnement du lanceur retire les jetons Paperclip, clés API et variables de proxy héritées ; le client conserve son accès d'authentification Codex géré. L'environnement des outils est également réduit.

Le choix du profil suit la [documentation officielle OpenAI sur les permissions](https://learn.chatgpt.com/docs/permissions) : les profils de permissions doivent être séparés des anciens réglages sandbox. Le lanceur traduit les arguments historiques attendus par l'adaptateur Paperclip, ignore la configuration utilisateur pour cet appel et impose son profil. Il ne modifie pas la configuration globale du Mac ou de Codex. Ces interfaces restent en évolution ; une mise à jour doit repasser les recettes.

Avant chaque étape, un précontrôle sans modèle vérifie la lecture du brief et le refus d'un fichier témoin extérieur. Un échec bloque l'étape. Les configurations locales de type `.codex`, `.agents` ou `AGENTS.md` sont refusées à tous les niveaux, avec contrôle de casse. Les liens préexistants et fichiers spéciaux sont aussi refusés : voir [LAB-52](CONTROLE_ENTREES_MISSION.md). Pour calculer les empreintes, les instructions indiquent `/usr/bin/openssl dgst -sha256` : le runtime Perl de `shasum` n'est pas lisible dans le profil testé.

## Preuves et incidents

La [recette sans modèle](recettes/isolation-commandes-042.json) a vérifié douze cas : lecture autorisée, résultat modifiable, refus d'une lecture voisine ou relative, lien symbolique, sous-processus, lien physique, écritures sur les entrées ou hors mission, accès local Qdrant, absence des variables témoins et calcul d'empreinte. Tous utilisent des témoins non confidentiels. Rejouer avec `.runtime/rag-venv/bin/python ops/tester-isolation-commandes.py`.

La [recette Paperclip](recettes/isolation-e2e-042.json), ticket LAB-48, vérifie aussi un appel CMO réel : commande exécutée, marqueur de refus observé dans le journal, fichier de résultat présent, agent en pause et réglages restaurés. Il ne s'agit pas d'une approbation métier.

Deux incidents sont conservés : [premier essai](recettes/isolation-e2e-042-attempt1.json), rejet d'une option CLI avant appel modèle ; [deuxième essai](recettes/isolation-e2e-042-attempt2.json), run modèle terminé mais recette non exécutée car l'agent a respecté le message d'arrêt présent dans l'ancien ticket LAB-47. Ce dernier n'est pas un succès de recette. Un ticket technique neuf a permis le contrôle final. Au total : trois tentatives Paperclip, dont deux appels modèles ; consommation sous abonnement, coût monétaire non tarifé. Aucune reprise automatique d'une mission métier.

## Limites et suite

La preuve porte sur les **commandes exécutées par Codex**, dont une commande réelle lancée par l'agent. Elle ne prouve pas l'isolation de tous les outils natifs de lecture, du processus client Codex lui-même ou de chaque intégration future. Le client et Paperclip restent des composants de confiance : le client doit notamment accéder à son authentification et au modèle. L'accès réseau du client au modèle est distinct du réseau interdit aux commandes.

Le retrait d'un document des recherches ne supprime pas ses copies historiques. Les règles de conservation, révocation et purge des espaces, journaux et sauvegardes restent à définir et éprouver. LAB-42 reste en cours ; aucune donnée confidentielle n'est admise. PY reste désactivé. Une mise à jour du client, un outil supplémentaire ou une modification des permissions nécessite une nouvelle qualification.

La sauvegarde [RESTORE-004](recettes/restauration-004.json) a ensuite été restaurée dans les moteurs isolés : quatre collections, 76 fragments et huit historiques Git vérifiés. Les services sources répondent, la maintenance est levée et les cinq agents sont en pause.

LAB-52 renforce le contrôle préalable des entrées ; 105 tests ciblés et douze essais système passent. Les cinq dossiers existants sont compatibles. Aucun nouvel appel modèle de bout en bout : la recette LAB-48 conserve son périmètre historique.

Évolution LAB-59 : les prochaines étapes du parcours réutilisable ont désormais la recherche web native en mode live ; le réseau des commandes reste désactivé et les douze essais système repassent. La restriction antérieure « aucune recherche web » ne décrit plus ces nouvelles étapes. L’acquisition HTTPS est assurée par un collecteur du superviseur, sans session ni exécution de script. [Périmètre](WEB_PUBLIC_MISSIONS.md). Cette évolution ne qualifie pas tous les outils natifs ni les données confidentielles.
