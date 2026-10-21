# Atelier local Ollama

L’agent **Atelier local Ollama** dans Paperclip utilise `qwen3:4b-instruct` sur le Mac. Les appels de cet atelier passent directement à Ollama, sans Codex ni fournisseur distant. Le chat Codex qui sert à développer l’architecture continue, lui, à consommer son quota.

## Faire un essai seul

1. Ouvrir Paperclip : <http://127.0.0.1:3100> et choisir la société **LAB**.
2. Créer une tâche dans le projet **campaign-demo**.
3. Donner un titre et un brief court dans la description : toutes les informations nécessaires doivent y figurer. Le modèle ne lit pas les fichiers ou les liens mentionnés.
4. Assigner la tâche à **Atelier local Ollama**, puis choisir **À faire / Todo**. Les tâches en Backlog attendent leur promotion.
5. Le résultat apparaît dans la conversation du ticket, puis une demande de validation permet de relire le brouillon. Une validation de contenu n’autorise aucune publication. Aucune nouvelle génération ne suit automatiquement cette validation.

Pour demander une variante, ajouter ses remarques, conserver l’assignation à l’atelier et remettre la tâche en Todo. L’atelier utilise le brief et les quatre derniers commentaires, avec un contexte limité. Si l’interface ne déclenche pas l’exécution, lancer manuellement l’agent depuis le ticket ou sa fiche. Une seule génération à la fois.

Exemples de briefs :

- « Société fictive : nous aidons les artisans à organiser leurs demandes clients. Propose trois angles de publications LinkedIn. Aucun chiffre ni résultat client inventé. »
- « Voici mon texte : […]. Rends-le plus clair et plus court, sans ajouter de faits. »
- « Simule une revue qualité du brouillon ci-dessous. Liste les affirmations sans preuve et les informations manquantes : […]. »
- « Pour tester une future automatisation de réception d’un brief, propose cinq cas normaux et cinq cas d’erreur. Il s’agit d’un plan de test, pas d’une exécution réelle. »

## Limites et fonctionnement

- Modèle de texte léger : sa qualité doit être évaluée sur les cas réels. Il ne remplace pas une revue humaine ou une recette technique.
- Aucun outil, shell, création de tâche enfant, lecture libre du disque ou publication n’est fourni au modèle. Le programme fixe transmet les entrées du ticket à Ollama, sauvegarde sa réponse et la poste dans ce même ticket.
- L’atelier accepte uniquement les tâches de LAB / campaign-demo qui lui sont assignées. Les quatre agents Codex restent en pause. Aucun repli automatique vers Codex.
- Modèle local d’environ 2,5 Go ; contexte 8 192 tokens, sortie limitée à 1 400 tokens ; génération refusée si la sortie est interrompue. Les entrées doivent rester courtes. Mac et services locaux nécessaires.
- Le programme reste un processus du compte macOS : il ne constitue pas une sandbox contre une personne qui pourrait modifier le programme ou son paramétrage. Le texte généré n’est jamais exécuté.
- Pas de réveil périodique. Les réveils à la demande sont activés uniquement pour l’atelier, avec une exécution simultanée au maximum.
- Traces locales dans `outputs/ollama/<tâche>/<exécution>.json` : réponse, compteurs Ollama et durée. Le coût matériel/électricité n’est pas mesuré. Ne pas ajouter de secrets aux briefs.
- La chaîne CMO → Writer → QA et le déclenchement n8n n’ont pas été migrés vers Ollama dans cette étape. L’atelier permet des essais de texte et de processus dans Paperclip.

Pour arrêter : mettre **Atelier local Ollama** en pause dans Paperclip. Pour revenir à Codex sur une autre tâche, choisir explicitement l’agent approprié ; les résultats locaux ne sont pas automatiquement transférés.

Références : [modèle Ollama](https://ollama.com/library/qwen3:4b-instruct), [API de conversation](https://docs.ollama.com/api/chat), [adaptateur Process de Paperclip](https://docs.paperclip.ing/reference/adapters/process/).
