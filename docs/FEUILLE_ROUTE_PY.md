# Prestigious Yachting — trajectoire du pilote entreprise

**Reporté par l'utilisateur : priorité au socle générique.** Ce document conserve les besoins exprimés pour une phase ultérieure. Le contexte PY est désactivé ; aucune connexion métier ni collecte d'historiques à effectuer maintenant.

## Objectif exprimé

Un assistant interne qui retrouve les connaissances autorisées sur Prestigious Yachting, La Belle Table et Sea Toys, prépare des réponses et des brouillons de mails adaptés au client, puis aide à automatiser des tâches répétitives. Notion est la priorité d'intégration, avant l'élargissement à Salesforce, aux outils de site et aux workflows n8n.

## Ordre proposé

1. **Missions réutilisables** : terminer la recette du dépôt, du cadrage, du lancement explicite et de la validation finale. Contexte PY initial préparé à partir de la description utilisateur, sans données clients.
2. **Sources et accès du pilote** : choisir un petit périmètre Notion en lecture seule, les responsables des pages, les règles de fraîcheur et les exclusions. Éprouver les droits, les suppressions et l'isolation avant de prendre des données sensibles.
3. **Assistant de connaissances** : un rôle généraliste avec recherche dans les seules sources accessibles. Réponses avec liens et dates, distinction PY/LBT/Sea Toys et signalement des inconnues. Tester avec une vingtaine de questions réelles et leurs réponses de référence.
4. **Brouillons de mails** : ajouter des échanges représentatifs sélectionnés, le contexte nécessaire de la demande et des exemples de ton par situation. Séparer les clients ; évaluer les brouillons avec les personnes qui répondent habituellement. Aucun envoi dans cette étape.
5. **Actions bornées** : une fois les brouillons utiles, connecter une action précisément autorisée (par exemple créer un brouillon dans la messagerie ou préparer une mise à jour CRM), avec contrôle du destinataire, des faits, des doublons et des erreurs.
6. **Exploitation** : démarrage, alertes, quotas, sauvegarde hors machine, restauration complète et responsabilités avant usage à plus grande échelle.

Cet ordre est une proposition de déploiement, pas une autorisation d'accès aux comptes ou d'envoi. Un assistant à connaissance globale ne signifie pas copier tous les historiques dans un contexte commun.

## Éléments utiles pour démarrer

- Une carte des espaces Notion, des types de documents et de leurs responsables ; un petit ensemble représentatif de pages à sélectionner.
- Les activités, offres, vocabulaire, conditions et procédures à considérer comme références, avec les dates et personnes qui les valident.
- Environ dix à vingt exemples de questions récurrentes et les réponses attendues, y compris des questions auxquelles l'agent doit répondre « je ne sais pas ».
- Pour le futur pilote de mails, quelques échanges représentatifs de plusieurs situations, avec l'accord d'utilisation nécessaire et les informations non utiles retirées ; pas une exportation massive en première étape.
- Qui peut consulter quelles données, qui valide les brouillons, quelles actions restent manuelles et quel budget d'usage est acceptable.

Les identifiants de connexion seront fournis via les mécanismes sécurisés des outils retenus, jamais dans les pages de contexte, les prompts ou le dépôt Git. Aucun de ces accès n'a été installé par l'enregistrement du contexte initial.
