# Clarifier une demande dans Paperclip — LAB-53

## Usage quotidien

Dans le projet de réception des missions, décrire librement le besoin dans une tâche principale, sans choisir d’agent ou préparer de prompt. Si le nom du contexte actif est clairement présent, le coordinateur peut le reconnaître. Sinon, une question native propose les contextes autorisés. Il n’est plus nécessaire d’écrire une ligne technique « Contexte : … » ; ce format reste accepté.

Le coordinateur lit ensuite les références du contexte et prépare le cadrage. Si des précisions indispensables manquent, il pose une à trois questions dans la même tâche. Répondre dans le bloc de questions Paperclip. Les réponses sont conservées avec cette version et transmises au coordinateur pour reformuler son cadrage. Elles ne donnent aucun nouveau droit, outil ou accès.

Un cadrage suffisamment précis propose une confirmation **Lancer la mission avec ce cadrage ?**. Répondre à une question n’accepte jamais cette confirmation à votre place. La production et le contrôle indépendant démarrent uniquement après validation du cadrage. La validation du résultat demeure séparée.

Les commentaires libres ne sont pas encore transformés en réponses : utiliser le bloc natif. Un commentaire peut rendre une demande de validation obsolète selon les règles de Paperclip. Pour changer substantiellement l’objectif, modifier la description : une nouvelle version est alors préparée et les anciennes réponses ne sont pas appliquées silencieusement au nouveau brief.

## Fonctionnement et limites

- Questions réservées à une réponse humaine, sans réveil automatique d’un agent par Paperclip. Le superviseur reprend au prochain passage (habituellement une minute).
- La question de contexte précède tout appel modèle. Le contexte PY reste désactivé ; aucune intégration métier n’est ajoutée.
- Au plus deux échanges de clarification après le premier cadrage, avec trois questions et 2 000 caractères de réponse par question au maximum. Au-delà, arrêt et revue opérateur.
- Les recadrages sont de vrais lancements du CMO, facturés/consommés selon le moteur utilisé et inclus dans le même plafond de cinq lancements et le seuil de consommation de la version. Deux clarifications laissent uniquement la production et le QA ; une correction supplémentaire peut donc être refusée par le budget.
- Les sources, profils et entrées d’origine restent figés. Les cadrages remplacés sont conservés dans le dossier d’exécution, et les questions/réponses dans l’état privé sauvegardé.
- Une réponse à une ancienne question, un changement de brief ou de connaissances, un contexte désactivé, une réponse d’agent, une annulation ou un lancement incertain n’entraîne pas de production automatique.

La qualité des questions dépend encore du modèle et des références fournies. Les consignes demandent de lire le contexte et les réponses précédentes, puis de poser seulement les questions qui changent réellement le résultat ; la qualité n’est pas garantie par un simple schéma. Le trio de profils Agency Agents reste fixe : cadrage, production, QA. La sélection dynamique d’autres spécialistes et une interface de chat dédiée viendront ensuite.

Les protections de LAB-43 restent actives. LAB-42 reste ouvert et les données confidentielles restent exclues. Ce parcours ne connecte ni Notion, ni Salesforce, ni les emails de l’entreprise.

## Preuves et incidents de recette

[LAB-54](http://127.0.0.1:3100/LAB/issues/LAB-54) contient la démonstration : le CMO réel a demandé le destinataire et le format, deux réponses **témoins** ont été renseignées par la recette, puis un second run réel a produit un cadrage adapté (note de 300 mots pour l’équipe interne et les dirigeants). La confirmation de lancement est en attente ; aucune production ni publication n’a été lancée. Les réponses de démonstration ne sont pas des choix métier exprimés par l’utilisateur.

[La preuve de recette](recettes/dialogue-053.json) conserve deux incidents : mauvais routage du rôle de clarification avant le second appel, puis contrôle du gel du cadrage appliqué trop tôt après un recadrage réussi. Les corrections ont des tests de régression. Après vérification, la reprise du premier incident a été explicite, sans appel incertain rejoué. Le cadrage déjà produit lors du second incident a été présenté après revue opérateur, sans troisième appel. Il ne s’agit donc pas d’une recette réelle entièrement automatique et sans incident après toutes les corrections.

Les 132 tests ciblés passent, dont la transition automatique questions → réponses → nouveau cadrage → confirmation, avec sorties modèle témoins. Le backend natif Paperclip et deux runs du CMO ont été éprouvés réellement séparément. Au total : deux appels agents, 253 880 tokens déclarés, coût monétaire non chiffré. Une prochaine mission permettra d’observer le parcours corrigé entièrement automatique avec le modèle réel.

La sauvegarde [RESTORE-011](recettes/restauration-011.json) a été restaurée : trois missions, quatre collections, 76 fragments et neuf historiques Git. Services prêts, maintenance levée et cinq agents en pause.

Internet — premier périmètre LAB-59 livré : liens HTTPS publics acquis automatiquement et recherche native live dans les missions réutilisables. LAB-60 v2 : trois pages, huit images embarquées, recherche et consultation observées, cadrage prêt sans import manuel. 146 tests ciblés et douze essais système passent. Réseau des commandes toujours coupé ; pages privées, rendu JS général et reprise autonome des incidents restent hors qualification. [Usage et preuves](WEB_PUBLIC_MISSIONS.md).
