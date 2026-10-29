# OmniRoute pour notre développement — vérification du 29 octobre 2026

Préférence exprimée : privilégier les abonnements Codex et Claude existants, sans bascule implicite vers une API payante. Cette étude concerne les outils qui développent le projet, indépendamment du moteur conversationnel de L’Atelier.

## État constaté sur ce Mac

| Élément | Vérification |
| --- | --- |
| OmniRoute | Binaire absent du PATH, répertoires usuels de configuration absents, aucun service en écoute sur 20128. Non installé et non utilisé dans cette conversation. |
| Codex CLI | Version 0.163.0 ; `codex login status` indique une connexion ChatGPT. |
| Configuration Codex | Aucun profil ni fournisseur personnalisé déclaré dans le fichier utilisateur inspecté. Aucun changement effectué. |
| Claude Code | Version 2.1.303 ; sa commande de statut indique `loggedIn=false`, `authMethod=none`. Cela ne permet pas de conclure à l’absence d’un abonnement sur le compte de l’utilisateur. |
| Node | 26.12.0. Le paquet npm consulté, OmniRoute 3.8.52, accepte les versions 24 à 26. Son contenu décompressé annoncé est d’environ 461 Mo, hors dépendances. Aucune installation faite. |

Les commandes de statut et les noms des paramètres ont été inspectés sans extraire de jeton, d’adresse de compte ou de mot de passe. Aucun abonnement n’a été activé ou modifié. Les détails techniques du paquet peuvent évoluer : [paquet npm](https://www.npmjs.com/package/omniroute).

## Compatibilité : trois questions différentes

1. **Le client sait-il envoyer ses requêtes à une passerelle ?** La documentation [Codex — connexion à une passerelle](https://learn.chatgpt.com/docs/enterprise/connect-to-a-gateway) prévoit une configuration de fournisseur et plusieurs méthodes d’authentification. Cela n’établit pas la compatibilité d’un produit tiers donné ni l’accès à ses modèles. Le profil, l’authentification et la route choisie doivent être vérifiés dans le client cible.
2. **La passerelle propose-t-elle un connecteur vers notre accès existant ?** OmniRoute documente un fournisseur [Codex App-Server](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.53/docs/guides/CODEX-APP-SERVER-PROVIDER.md), qui passe par le client officiel. Cette description est une affirmation de l’éditeur, pas une recette réalisée chez nous ni une garantie contractuelle indépendante. Le guide distingue ce connecteur d’un autre mode qui rejoue des jetons OAuth ; ne pas assimiler les deux.
3. **L’utilisation reste-t-elle comprise dans l’abonnement ?** Les [permissions Sign in with ChatGPT](https://learn.chatgpt.com/docs/sign-in-with-chatgpt) précisent que l’utilisation d’une app autorisée reste déduite des limites existantes. Une passerelle ne crée pas de crédits et les modèles des autres fournisseurs exigent leur propre accès.

Le protocole [Codex App Server](https://learn.chatgpt.com/docs/app-server) expose notamment sessions, authentification et événements. Le transport WebSocket est expérimental ; pour une expérimentation locale, prévoir écoute loopback et authentification. Le binaire installé annonce les options correspondantes. Ces constats ne qualifient pas encore l’adaptateur OmniRoute.

## Cas particulier de Claude

La documentation [Claude Code — passerelles](https://code.claude.com/docs/en/llm-gateway) explique les formats compatibles et indique qu’Anthropic ne prend pas en charge le routage de Claude Code vers des modèles non-Claude. Les possibilités annoncées par un routeur tiers doivent donc être distinguées du support officiel.

Les [conditions d’accès aux abonnements Claude](https://support.claude.com/en/articles/13189465-log-in-to-your-claude-account) réservent leur usage inclus aux applications natives ordinaires ; certains outils tiers peuvent être autorisés avec des crédits d’usage, lesquels peuvent être facturés. La présence d’un connecteur OAuth dans OmniRoute ne permet donc pas de promettre une réserve de quota Claude gratuite et mutualisable. Aucun jeton Claude n’a été importé ni récupéré.

Pour le développement avec l’abonnement déjà détenu, le premier prérequis est de reconnecter Claude Code dans son parcours natif. Cette connexion n’a pas été lancée par la vérification. La mutualisation Claude dans OmniRoute reste non qualifiée.

## Mise en place recommandée, non encore exécutée

1. Préparer une installation **isolée et versionnée** d’OmniRoute, après choix de la version réellement distribuée. Les pages de guide étudiées sont sur `release/v3.8.53`, tandis que npm annonçait 3.8.52 ; vérifier l’adaptateur dans le paquet retenu.
2. Qualifier d’abord la branche Codex via le client officiel et un accès autorisé. Séparer identifiants de passerelle et connexion amont ; ne pas copier tout `~/.codex` dans un service ni importer les jetons de cette conversation. Une éventuelle connexion nouvelle doit passer par son consentement explicite.
3. Utiliser un profil de test séparé, sans modifier les réglages par défaut de Codex ni de Claude. La [documentation OmniRoute pour les CLI](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.53/docs/guides/CLI-INTEGRATIONS.md) prévoit aussi des lancements par processus ; vérifier les commandes du paquet installé avant usage.
4. Garder une seule route au départ : pas de repli cloud payant, pas de rotation automatique d’abonnements, pas de compression sur le premier témoin. Le client Codex amont doit conserver sa route directe : ne pas créer une boucle client → passerelle → client configuré vers cette même passerelle.
5. Faire une courte modification sur un dépôt témoin public/local : flux de réponse, appel d’outil, différence de fichier, vérification, interruption et reprise. Comparer qualité, durée et consommation constatée avec le parcours direct. Une réponse « OK » seule ne qualifie pas un outil de développement.
6. Après réussite, ajouter les règles utiles de sélection selon la tâche et les accès réellement disponibles. Le modèle et le fournisseur effectifs doivent être visibles. Le bureau desktop se configure et se vérifie séparément ; la conversation déjà ouverte ne change pas de route par le simple démarrage du service.

Le premier essai envisagé est personnel et local pour le développement. L’usage des comptes pour un service partagé entre collaborateurs exige une qualification distincte. Les modèles, fonctions et quotas ne sont pas interchangeables entre les deux outils.

## Ce qui peut réduire la consommation dès maintenant

Découper les livraisons, conserver un état de projet bref et versionné, limiter les relectures de longs historiques, utiliser les contrôles locaux sans génération et choisir la puissance du modèle selon la difficulté. La sélection d’un moteur différent ne doit pas supprimer les sources, les contraintes ou les validations nécessaires.

**Conclusion actuelle :** OmniRoute mérite un pilote Codex séparé. Il n’est pas encore configuré ; les abonnements ne sont pas mutualisés ; Claude Code doit d’abord être connecté. Aucun gain chiffré ni prise en charge de ce chat par OmniRoute n’est annoncé.
