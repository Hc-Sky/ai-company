# Cadrage de la vision, Hermès, voix et interface — 30 octobre 2026

Issu d’un brainstorm de l’utilisateur, à compléter avec PY. Ce document propose ; il n’active rien. Hermès, la voix, les connecteurs et l’ERP ne sont pas intégrés à L’Atelier. Il complète l’[audit du même jour](AUDIT_SYSTEME_2026-10-30.md) et en modifie l’ordre.

## La cible telle que comprise

Un système qui connaît l’entreprise et l’aide à fonctionner et à grandir, à l’écrit comme à la voix, pour PY (location de yachts), La Belle Table (livraison à bord, plateaux séminaires) et Sea Toys (location et vente de jouets nautiques livrés à bord). Un CRM/ERP doit devenir le socle métier ; son état reste à confirmer : l’utilisateur ne sait pas encore s’il devra le construire ou si un collaborateur y travaille déjà. Le prototype tourne sur son Mac et son abonnement ; l’entreprise prévoit ensuite d’autres moyens (abonnement plus large, machine dédiée), non chiffrés à ce jour. Les conditions d’usage d’un abonnement pour des agents automatisés restent à vérifier avant ce choix.

| | **Faire tourner** | **Faire grandir** |
| --- | --- | --- |
| But | Retirer les tâches qui coûtent du temps sans valeur | Tester, créer, élargir |
| Exemples | Calendriers, relances de mail, recrutement, assistance sur Salesforce, Notion et la messagerie | Veille technique appliquée, audits récurrents, prototypes, maquettes, design systems, apps, évolution du logiciel, automatisations n8n |
| Risque principal | Une action réelle vers un client ou un candidat | Du bruit, de la dépense, du code mal contrôlé |
| Autonomie | Routines validées, exceptions remontées | Libre pour proposer, validation pour déployer |

## Conséquence pour l’architecture

**L’ERP possède les données et les règles métier. L’Atelier est la couche d’agents, de décision et d’interface.** Il ne doit pas recréer un CRM. Salesforce et Notion restent les sources tant que l’ERP n’est pas prêt : les agents doivent passer par des connecteurs à contrat stable pour survivre à la bascule.

Couches proposées :

1. **Interface** : écrit, voix, vues interactives.
2. **Agent de conversation** : comprend, cherche, propose, délègue.
3. **Autorisation côté serveur** : identité, périmètre par activité, validations. C’est cette couche, pas le modèle, qui décide ce qui est permis.
4. **Exécution suivie** : Paperclip, superviseur, Agency Agents pour le travail long ; n8n pour les routines déterministes.
5. **Connecteurs** : Salesforce, Notion, messagerie, calendrier, puis ERP.
6. **Connaissances** : sources datées avec provenance, Qdrant, décisions.

## Hermès : verdict

**Oui comme candidat sérieux pour l’agent de conversation (couche 2), non comme socle de l’entreprise ni remplaçant de Paperclip. Décision après un essai borné.**

### Ce qui joue pour

- Projet actif, licence MIT, environ 258 000 étoiles : [dépôt officiel](https://github.com/NousResearch/hermes-agent).
- Mémoire, recherche dans les sessions, tâches planifiées, [connexion MCP avec filtrage des outils par serveur](https://hermes-agent.nousresearch.com/docs/user-guide/features/mcp) : exactement ce qu’il faudrait reconstruire autrement.
- [Adaptateur `hermes_local` pour Paperclip](https://docs.paperclip.ing/reference/adapters/hermes-local). Le paquet `hermes-paperclip-adapter` est présent dans notre installation de Paperclip ; il n’a pas été essayé.
- Déjà lancé ici le 28 octobre avec notre modèle local : [essai](ESSAI_ASSISTANT_HERMES_ET_ROUTAGE.md).

### Ce qui impose des limites

- **Mono-utilisateur par conception.** Sa [politique de sécurité](https://raw.githubusercontent.com/NousResearch/hermes-agent/main/SECURITY.md) le définit comme un agent personnel : tous les appelants autorisés ont la même confiance, aucune capacité n’est différenciée par utilisateur. Pour séparer les niveaux de confiance, elle recommande des instances distinctes. **Il ne peut donc pas porter seul les droits d’une entreprise.**
- **Ses garde-fous internes ne sont pas une frontière.** Seul l’isolement au niveau du système en est une. Dès qu’il lit du contenu non contrôlé (mails, Web), la politique recommande de confiner tout le processus.
- **Skills et plugins s’exécutent avec tous ses privilèges.** Son apprentissage automatique de compétences s’oppose à nos profils versionnés et relus : à désactiver ou à soumettre à relecture.
- **Rythme très rapide.** Huit versions entre le 8 et le 23 octobre, dont une [construite depuis le mauvais commit](https://github.com/NousResearch/hermes-agent/releases). Il faut figer une version et la mettre à jour volontairement. Notre essai porte sur une révision antérieure à la dernière publication (`0431192d`).
- **Failles publiées nombreuses, comptages à vérifier.** [Une source](https://neuraltrust.ai/blog/hermes-agent-security) évoque 27 CVE entre avril et juillet 2026, toutes corrigées ; à confronter à la base NVD. Cela peut refléter autant l’attention des chercheurs que la faiblesse du code.
- **Aucun cloisonnement décrit par l’adaptateur Paperclip.** Remplacer Codex par Hermès pour les missions ferait perdre l’isolation éprouvée de LAB-42 : c’est un lot séparé et je ne le recommande pas à ce stade.

### Essai de décision

Une instance isolée, version figée, données publiques, sans apprentissage automatique. Un serveur MCP local donne accès en lecture à l’activité de L’Atelier et à un dossier, plus un seul outil qui propose une mission sans la lancer.

Critères : réponse juste à « où en est ce projet ? » et « qu’est-ce qui attend mon avis ? », citation des sources, refus d’une action non autorisée, tenue après redémarrage, consommation réelle, comparaison avec le modèle actuel et avec un modèle plus puissant. **Si Hermès n’apporte pas nettement plus qu’une boucle d’outils simple autour d’un bon modèle, on ne l’adopte pas.**

## Voix

Votre exigence est une vraie discussion. C’est la partie la plus difficile, et ce qui la rend fluide n’est pas le même composant que ce qui rend l’agent compétent.

- **Hermès seul ne suffit pas.** Il propose la voix dans son terminal, Telegram, Discord et son application de bureau, [pas dans un portail Web comme le nôtre](https://hermes-agent.nousresearch.com/docs/user-guide/features/voice-mode). En mode enchaîné, sa documentation donne environ 0,5 à 2 s pour la transcription et 1 à 2 s pour la synthèse, hors modèle : trop lent pour une discussion naturelle, selon mon estimation à mesurer. L’interruption existe.
- **Le bon schéma est celui de son mode GPT-Live :** un modèle vocal en duplex écoute et parle, puis délègue les vraies tâches à l’agent. Il est annoncé à 0,05 $ par minute, inactivité comprise, et réservé à son application de bureau.
- **Pour L’Atelier :** une connexion WebRTC dans le navigateur, un modèle vocal temps réel en façade, et les outils de l’agent derrière. [LiveKit Agents](https://docs.livekit.io/agents/logic/turns/) est un bon candidat : interruption, distinction entre vraie coupure et simple « mm-hm », reprise après fausse interruption. [Pipecat](https://www.forasoft.com/blog/article/pipecat-vs-livekit-agents) est l’alternative. Commencer directement avec une API temps réel est plus rapide à essayer ; LiveKit vaudra surtout si le fournisseur doit changer.
- **Voix locale :** [Voxtral Realtime](https://www.eweek.com/news/mistral-ai-voxtral-transcribe-2-launch/) couvre le français en poids ouverts, avec 480 ms annoncés par Mistral et non vérifiés. Sur ce Mac de 16 Go, faire tourner transcription, modèle et synthèse ensemble n’est pas réaliste sans mesure. **Démarrer dans le cloud sur des données non confidentielles, et traiter la confidentialité de l’audio avant les données de PY.**
- **Non établi :** la qualité d’une synthèse vocale française en faible latence ; ma recherche n’a rien donné de fiable. À écouter et à mesurer.

Mesures à l’essai : temps jusqu’au premier son, interruptions réussies, erreurs de transcription en français avec noms de bateaux et termes métier, coût par conversation, passage de la voix à l’écrit dans le même fil.

## Interface

### Ce que je lis du retour « ça ne me donne pas envie »

Il compte plus que mon classement de l’audit : un outil qu’on n’a pas envie d’ouvrir ne prouvera jamais rien. Mais c’est la quatrième interface en une semaine (studio, conception, parcours continu, bibliothèque). Mon hypothèse : le problème n’est pas seulement l’esthétique. L’écran est organisé autour de **nos concepts internes** (mission, dossier, cadrage, apport, reçu) et non de **votre journée**, et il n’y a aucune donnée de travail réelle à manipuler. Une nouvelle peinture aurait le même sort.

### La 3D

Je n’ai trouvé aucun ERP 3D publié par un éditeur établi, ni d’étude sur ce cas précis. Les [recherches](https://bib.dbvis.de/publications/view/868) sur la visualisation donnent des résultats dépendant de la tâche : la 2D gagne en général pour la vue d’ensemble et la recherche visuelle, la 3D aide sur certains cas ciblés et [souvent de peu](https://openaccess.city.ac.uk/id/eprint/15025/). Donc : **la 3D ou le spatial pour s’orienter et donner envie, jamais pour lire, comparer ou décider.**

### Trois directions à maquetter

| | Idée | Force | Risque |
| --- | --- | --- | --- |
| **A. La Riviera vivante** | L’accueil est la vraie côte, de Monaco à Saint-Tropez : yachts, livraisons et jouets en cours. On zoome d’une activité vers un client, un bateau, une décision | Originale et justifiée : votre métier est réellement géographique | Sans données réelles, c’est un décor. Le recrutement ou les mails n’ont pas de place naturelle |
| **B. La table de travail** | Un grand plan zoomable où décisions, relances, candidats et idées sont des objets qu’on déplace, ouvre et groupe | La plus productive, pour de vrai travail | Moins spectaculaire ; peut devenir un fouillis |
| **C. La conversation d’abord** | Écran presque vide, briefing parlé le matin ; l’agent fait apparaître les objets utiles, tirés d’une [bibliothèque de composants bornée](https://copilotkit.ai/blog/the-developer-s-guide-to-generative-ui-in-2026) | La plus proche de votre idée de discussion | Difficile de voir ce qui existe sans demander |

**Recommandation : B comme espace de travail, C comme manière de s’en servir, A comme porte d’entrée.** On pointe un objet et on parle : « décale cette relance à jeudi ». Le bureau Pixel Agents reste la vue de l’équipe et ses liens aux événements réels sont conservés, mais il n’est plus le centre de l’écran.

### Méthode

Une maquette navigable et autonome, sur des données fictives clairement signalées, avec trois scènes réelles de votre journée. Le vrai portail n’est pas touché avant que vous ayez dit « là, j’ai envie de travailler dedans ».

## Ordre révisé

1. **Assainir** : points A1 à A5 de l’audit. Inchangé, c’est court.
2. **Maquetter et essayer la voix** dans la même maquette : trois directions, puis un essai vocal.
3. **Essai Hermès** ci-dessus, en parallèle de la maquette.
4. **Première valeur réelle sans donnée confidentielle** : veille technique hebdomadaire appliquée à vos activités et audit récurrent du système. Ils font tourner le moteur existant, sont utiles dès le premier jour et ne contactent personne.
5. **Cadrage avec PY et contrat avec l’ERP**, puis premier connecteur en lecture et brouillons de relance, jamais d’envoi automatique au départ.
6. **Avant l’ouverture à l’équipe** : hébergement, comptes, droits.

La mission d’architecture SEO n’est plus la priorité : elle était un cas de test, pas votre besoin principal. Les [critères déjà écrits](../CRITERES_MISSION_SEO_LBT_2026-10-30.md) restent valables si elle redevient utile.

## Idée à garder : apprendre des retours

Demande de l’utilisateur : qu’un retour négatif serve aux travaux suivants (mails, façon de travailler). Aujourd’hui, le motif d’un refus ne sert qu’à la version suivante de la même mission. Principe proposé : un retour devient une règle proposée, validée par un humain, datée, limitée à un périmètre (activité, type de travail, agent) et révocable. Rien n’est appris automatiquement sans relecture. À construire après la preuve du cocon sémantique, en mesurant si l’erreur revient.

## À recueillir avec PY

- **Temps perdu :** les trois à cinq tâches qui coûtent le plus, par activité et par personne.
- **Utilisateurs :** qui, sur quels appareils, à quelle échéance.
- **ERP :** technologie, modules prévus, équipe, calendrier, existence d’une API.
- **Outils :** usage réel de Salesforce, Notion, messagerie et calendrier ; ce qui est administrable et par qui.
- **Sensibilité :** données clients, candidats (RGPD), règles sur l’envoi à des fournisseurs de modèles, notamment l’audio.
- **Budget :** plafond mensuel pour les modèles et la voix.
- **Interdits :** ce qu’un agent ne doit jamais faire sans humain.
- **Exemple concret :** une vraie relance et un vrai parcours de recrutement, de bout en bout.

## Limites de cette recherche

Sources de qualité inégale, surtout les comparatifs commerciaux et les comptages de failles. La maturité réelle de Hermès pour un usage d’équipe n’a pas été éprouvée ici. L’interface actuelle n’a pas été rouverte dans le navigateur pour ce cadrage : mon analyse repose sur le code, les documents et votre retour.
