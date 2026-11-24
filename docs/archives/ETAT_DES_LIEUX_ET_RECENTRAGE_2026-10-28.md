# État des lieux et recentrage — 28 octobre 2026

## Conclusion

Le laboratoire fonctionne pour des missions documentaires contrôlées. L’assistant quotidien de l’entreprise n’est pas livré. Le dernier parcours SEO est une conception interactive avec conversation scénarisée et sauvegarde locale, pas une nouvelle capacité autonome. Suspendre les refontes visuelles et choisir un seul moteur de conversation avant d’ajouter voix, mémoire et connecteurs.

Cette revue est en lecture seule sur les services et données : pas de nouvelle mission, génération cloud, installation, indexation ou action métier. Seuls ce rapport et un relevé technique local sont écrits. Trois recherches documentaires utilisent le modèle local d’embeddings ; aucun texte de corpus ni secret n’est publié.

## Vérifications actuelles

| Élément | Preuve constatée | Limite |
|---|---|---|
| Services | Neuf contrôles répondent : Paperclip, n8n, Qdrant, Phoenix, Ollama, RAG et trois superviseurs | Disponibilité ne vaut pas recette métier générale |
| PostgreSQL n8n | Lecture SQL réelle : huit workflows, trois entrées de connexion | Pas de restauration rejouée aujourd’hui |
| Coordination n8n | Une routine active, dépôt/cadrage/lancement/validation ; 2 063 succès et cinq erreurs historiques ; dernier succès le 28 octobre, dernière erreur le 22 | Les succès de coordination ne sont pas des missions produites ; investigation des cinq erreurs non effectuée |
| Paperclip | API interrogée ; aucun run actif ; onze états locaux : quatre approuvés, cinq recettes techniques, un report et un cadrage en attente | Ces nombres ne représentent pas onze missions métier réussies |
| Qdrant | Cinq collections, 145 fragments au total | Un index présent ne garantit pas la qualité des réponses |
| Recherche LBT | Onze documents, 68 fragments indexés ; contrôle des empreintes et index, recherche réelle : vingt fragments retournés | Observations historiques, pas une veille automatique |
| Références laboratoire | Deux documents, quatre fragments ; recherche réussie | Corpus de principes limité |
| Présentation LBT | Quatre documents, 69 fragments ; recherche réussie : huit fragments | Documentation de conception, pas connaissance globale de l’entreprise |
| PY | Collection de deux fragments présente ; contexte désactivé | Aucun historique privé, accès CRM ou Notion entreprise qualifié |
| Ollama | qwen3:4b-instruct et nomic-embed-text disponibles ; embeddings réellement utilisés | Génération libre et voix non testées dans cette revue ; 16 Go de RAM sur ce Mac |
| Tests | 124 tests ciblés Python réussis ; treize tests du modèle de conception réussis | Surtout contrôles techniques, pas évaluation complète d’usage |
| Sauvegarde | Rapport RESTORE-018 du 26 octobre : restauration de données réussie | Preuve historique, pas nouveau test ; sauvegarde et clé encore sur le même Mac selon la procédure |
| Git | HEAD et origin/main synchronisés au dernier commit | Modifications du prototype encore non commitées : ce dernier travail n’est pas intégralement sauvegardé sur GitHub |

Le relevé minimal est conservé dans `.runtime/etat-des-lieux-2026-10-28.json`. Les sources et index autorisés ont été contrôlés avec `rag.catalogues.load/retrieve`, pas seulement via `/health`. Le contexte PY désactivé n’a pas été interrogé.

## Ce que nous appelons mémoire

Quatre objets sont à distinguer :

1. **Documents et recherche sémantique** : fragments, vecteurs et provenance dans Qdrant. Fonctionne sur les corpus autorisés ci-dessus.
2. **Historique de mission** : étapes, décisions et résultats dans Paperclip et les états locaux. Existe pour le parcours actuel.
3. **Conversation durable et mémoire utilisateur/entreprise** : préférences, décisions validées, périmètres individuels et partagés. Pas de service général qualifié aujourd’hui.
4. **Apprentissage de procédures** : transformer une expérience réussie en routine réutilisable. Des profils et procédures existent, mais aucun apprentissage continu général n’a été démontré.

Vectoriser des documents ne fournit donc pas automatiquement une mémoire de travail fiable et actualisée. Les changements de sources, droits et décisions doivent être gérés séparément. Les protections documentaires et commandes existantes ne qualifient pas encore un pilote confidentiel multiutilisateur.

## Le dernier prototype

`/atelier` est le portail relié aux missions réelles. `/atelier/conception` est le parcours SEO illustratif : bureau Pixel, matrice, arborescence, conversation scénarisée, modifications, versions et exports. Ces modifications sont enregistrées dans le navigateur, pas dans le superviseur. Le connecteur Notion et la conversation libre restent à construire.

Usage de conception : ouvrir la mission, choisir une page dans Arborescence, essayer une modification proposée, comparer, appliquer, consulter Versions. Cela éprouve une interaction ; cela ne lance aucune recherche SEO. Les corrections de brouillons ont leurs tests, mais le travail reste non commité au moment de cette revue.

## Hermès : candidat sérieux pour le moteur conversationnel

Le projet examiné est **NousResearch/hermes-agent**. Sa [structure officielle](https://hermes-agent.nousresearch.com/docs/developer-guide/architecture) réunit conversation, appels d’outils et stockage des sessions, avec plusieurs points d’entrée. Notre proposition : évaluer son emploi comme moteur unique de dialogue, relié au superviseur existant, plutôt que lancer deux systèmes autonomes concurrents.

Sa [mémoire persistante](https://hermes-agent.nousresearch.com/docs/user-guide/features/memory) distingue notes et profil, avec mémoire bornée et historique de sessions interrogeable. La documentation recommande des profils distincts pour les agents et un fournisseur externe pour le partage. Cela ne remplace pas les documents métier, leurs droits ni le CRM.

Ses [fournisseurs](https://hermes-agent.nousresearch.com/docs/integrations/providers) permettent différents modèles et des points d’accès compatibles, dont des solutions locales. Utiliser le même fournisseur cloud conserve sa consommation ; Hermès n’est pas une source de calcul gratuite. Le [guide Ollama](https://hermes-agent.nousresearch.com/docs/guides/local-ollama-setup) confirme une piste locale mais souligne le coût de traitement des instructions et outils. Sur ce Mac de 16 Go, qualité, mémoire disponible et délai restent à mesurer ; aucune fluidité n’est garantie.

Décision recommandée : **essai comparatif isolé avant intégration**, sur des données publiques. Vérifier conservation du contexte après redémarrage, citations des sources, proposition d’une tâche sans exécution indue, refus hors périmètre et budget réel. L’intégration ne doit pas contourner les validations natives déjà en place. Installer Hermès sans ce contrat ajouterait surtout de la complexité.

## Graphify : aide au développement, pas fondation de la mémoire métier

Le projet retenu faute de lien fourni est [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify). Son dépôt décrit un graphe du code et de documents, avec requêtes et parcours de relations. Le code est analysé localement ; le traitement sémantique de documents/médias peut appeler un modèle si configuré. Le paquet officiel annoncé est `graphifyy` ; il existe des homonymes.

Intérêt proposé : retrouver les dépendances et points de modification du socle, puis du futur ERP. Cela peut limiter les relectures répétées de fichiers. Les réductions de tokens annoncées par l’éditeur ne sont pas des économies mesurées sur notre projet. Un graphe peut être incomplet, périmé ou porter des relations inférées ; conserver l’accès aux sources.

Décision recommandée : **option secondaire pour le développement**, après un petit comparatif sur des questions connues du dépôt. Ne pas remplacer Qdrant ni bâtir la connaissance clients/réservations sur un graphe de code. Pas d’installation dans cette revue.

## Écrit et voix dans la même conversation

La [documentation vocale Hermès](https://hermes-agent.nousresearch.com/docs/user-guide/features/voice-mode) distingue des chaînes transcription → agent → synthèse et un mode vocal duplex sur Desktop. Nous n’avons testé aucun de ces modes. Le support annoncé ne prouve pas la qualité du français, la latence ni l’adaptation à L’Atelier ; certaines voies dépendent de services audio payants distincts.

Pour le produit, proposer un seul historique écrit/vocal, une transcription corrigeable et une reprise sans répéter le contexte. Le vocal doit servir à préciser, consulter et suivre. Les résultats détaillés et validations restent visibles dans l’interface. Une tâche longue doit pouvoir continuer après la conversation sans maintenir inutilement une session audio.

La fluidité implique détection des fins de phrase, interruption, reprise, réduction de bruit et réponse audio progressive. [LiveKit documente ces mécanismes](https://docs.livekit.io/agents/logic/turns/tuning/) ; c’est une alternative de couche vocale si Hermès ne satisfait pas le parcours. Ne pas ajouter les deux sans besoin mesuré.

Recette proposée : dix minutes de conversation en français, corrections au milieu d’une phrase, interruptions, passage écrit/vocal et reprise après redémarrage ; relever temps jusqu’au premier son, interruptions réussies, erreurs de transcription, conservation du contexte et coût total par session. Les objectifs de délai devront être décidés puis mesurés, pas annoncés comme déjà atteints.

## Pourquoi les tokens augmentent

Deux consommations distinctes : le chat de développement actuel, et les agents lancés par l’application. Le dispositif de suivi local ne mesure pas ce chat et ne permet pas d’expliquer seul l’épuisement du quota Astra.

Exemple vérifié : LAB-78 conserve quatre lancements, 576 120 tokens déclarés dont 489 088 d’entrée en cache déjà inclus. Ce chiffre n’est ni une facture ni un pourcentage de quota. Le plafond applicatif courant permet cinq lancements et contrôle un seuil de 1 000 000 tokens entre les runs ; il ne limite pas un run déjà lancé et n’est pas un budget global journalier. Le parcours multipliant cadrage, production et QA est coûteux pour les demandes simples.

Proposition : assistant léger par défaut ; recherche des seuls fragments pertinents ; outils restreints à la tâche ; spécialiste uniquement si nécessaire ; routines déterministes dans n8n ; modèle puissant réservé aux cas difficiles. Mesurer les coûts par tâche et session, fixer un budget global et des arrêts explicites. La mémoire et les graphes peuvent réduire des lectures ; ils consomment aussi des ressources et ne dispensent pas de mesure.

## Feuille de route recentrée proposée

1. Geler l’enrichissement visuel. Conserver le bureau Pixel comme accès à l’activité.
2. Comparer le moteur actuel et Hermès sur un assistant écrit simple, avec sources, conversation persistante et dépenses mesurées. Décider lequel porte le dialogue.
3. Qualifier une seule mission utile de bout en bout sur des sources autorisées, sans imposer plusieurs agents à chaque question.
4. Ajouter la voix au même fil ; choisir la solution d’après les essais de fluidité et de coût.
5. Brancher Notion en lecture, puis préparer des changements selon le périmètre validé.
6. Construire droits multiutilisateurs, partage et contrat ERP avant un pilote confidentiel.

Graphify peut faire l’objet d’un essai de développement borné, mais n’est pas une dépendance de ce parcours. Aucun pourcentage global d’avancement honnête n’est calculable sans critères d’acceptation stabilisés. Aujourd’hui : laboratoire documentaire exploitable, produit quotidien entreprise à construire.
