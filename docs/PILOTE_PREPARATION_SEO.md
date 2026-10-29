# Préparation SEO : données nécessaires et profil métier

Livraison du 29 octobre 2026. Le dossier de préparation existant accueille désormais le choix d’un parcours SEO documentaire, les documents à transmettre et l’expertise associée. Accès : http://127.0.0.1:8012/atelier/assistant?nouveau=1.

## Usage livré

Après description du besoin, une demande parlant de SEO, d’arborescence ou de sémantique propose le parcours spécialisé. Le choix reste explicite et visible ; aucun profil n’est attribué en secret par une simple occurrence d’un mot. Le type de travail peut aussi être choisi dans la préparation.

L’architecture documentaire demande un document décrivant le site, un document décrivant les offres et un périmètre. Les documents du contexte autorisé sont présentés avec identifiant, URL éventuelle et date. Un même document peut remplir les deux usages si son contenu convient. Les états distinguent **à désigner**, **disponible** et **à fournir**. La disponibilité du fichier n’établit pas sa complétude commerciale : son contenu reste à vérifier au cadrage.

Le bouton de cadrage est désactivé tant que les choix ne sont pas enregistrés et les entrées requises disponibles. Le serveur refait le contrôle ; modifier l’interface ou appeler directement la route ne permet pas de passer cette étape. Sources et profil remplacés exigent une actualisation. Les modifications de fiche et de sélection partagent la révision du dossier pour éviter les écrasements entre onglets.

L’audit SEO complet est un autre choix, **en préparation uniquement**. Il affiche notamment les besoins d’inventaire/crawl et de performances datées, sans prétendre les avoir reçus. Il reste non lançable dans ce pilote. Les parcours généraux existants gardent leur fonctionnement.

## Profil Agency Agents et exécution

Le profil amont `marketing/marketing-seo-specialist.md` est importé depuis la même révision que les références déjà installées : `4e3ac3ca6604c75113f52c695dbddcc7af928b46`, dépôt [Agency Agents](https://github.com/msitarzewski/agency-agents). Empreinte dans `vendor/agency-agents/MANIFEST.json`, licence MIT conservée. Aucun script amont exécuté.

Le runtime utilise une adaptation courte : `agents/missions/SEO_ARCHITECT.md`. Le registre `coordination/professions.json` lie son empreinte, celle de la référence amont, son rôle et ses limites. Il ne charge pas les permissions d’outils annoncées dans le document amont.

Cette expertise est **portée par le rôle WRITER existant, affiché Iris**. Ce lot ne crée ni nouvelle identité Paperclip, ni nouvel accès, ni groupe de modèles en parallèle. Le cadrage reste à Léa, la production reçoit le profil SEO adapté et Sam contrôle le résultat. Le profil est visible dans le suivi de la mission spécialisée.

À la transmission, le serveur rattache la préparation au ticket créé. L’intake attend un reçu confirmé : une description contenant un identifiant de dossier ne suffit pas à engager le profil. Le worker contrôle l’association exacte mission/dossier/contexte, copie le profil et fige `preparation-metier.json` dans les entrées versionnées. Le contrôle de lancement et le worker revérifient ces empreintes.

Le cadrage doit rester de type `analyse` et inclure les sources désignées lorsqu’il se dit prêt. L’exécution respecte les outils, délais, validations et limites déjà en place. Le profil demande une arborescence documentaire, des intentions identifiées comme hypothétiques, des briefs et des références. Il ne permet pas de promettre un audit technique, des positions ou des volumes sans preuves.

## Recette et limites

- **122 tests serveur ciblés réussis**, dont dix nouveaux sur les données nécessaires, sources étrangères/remplacées, audit non lançable, révisions, association au ticket, empreintes et instructions de production/qualité. Les anciens parcours et dossiers sont couverts par la régression.
- **Quatre essais HTTP Postman réussis** : les deux cas de dépôt existants, puis sélection SEO conservée à travers une vraie requête HTTP vers le substitut Paperclip, et absence de POST natif quand une entrée manque. Les fichiers et SQLite utilisent des témoins temporaires.
- **Navigateur réel** : choix du parcours, blocage sans désignation, sélection `LBT-SITE` et `LBT-MENU`, vérification sans génération, déblocage du cadrage, blocage du mode audit complet et conservation après rechargement. Aucune erreur JavaScript observée. Absence de débordement horizontal constatée à 390 px ; ce n’est pas une recette sur téléphone physique.
- **Aucun cadrage ou spécialiste réel lancé pendant la recette**. L’injection et les contrôles du profil sont testés, mais une première production SEO via Codex reste à éprouver et à relire. Le pilote n’est pas présenté comme une qualification générale de qualité SEO.

Une copie SQLite locale a été conservée avant le changement, hors Git. Le portail a été relancé sous verrou et après contrôle d’absence de mission/génération actives. Cela ne constitue pas une restauration éprouvée sur une autre machine.

Le dépôt ZIP, l’import de nouvelles pièces, leur indexation et l’envoi vers Notion restent le lot suivant. Aucune fausse commande d’import n’est affichée. Les capacités de graphes, rôles d’entreprise, routage OmniRoute et nouvelle scène Pixel n’ont pas été activées par ce lot.

Contrat et schémas : [contrat des dossiers](CONTRAT_DOSSIERS_ASSISTANT.md), [OpenAPI](../api/atelier-workspaces.openapi.json). Recette HTTP reproductible : [simulation du dossier](../postman/simulations/workspace/workspace.context.md).
