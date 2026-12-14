# Versionnement du système

État vérifié le 27 octobre 2026.

## Dépôt de référence

Le dépôt Git local est `/Users/webmarketing/Documents/Travail/ai-company` (depuis le 14 décembre 2026).
Le compte GitHub connecté à Codex est `Hc-Sky`. Le dépôt privé `https://github.com/Hc-Sky/ai-company` est créé et configuré comme distant `origin`. Sa visibilité privée a été vérifiée via le connecteur GitHub. L’authentification Git du Mac est établie avec GitHub CLI sous le compte `Hc-Sky`. Le premier envoi de la branche `main` et de son historique a réussi le 27 octobre 2026. La branche locale suit désormais `origin/main`.

GitHub CLI est installé. Pour les prochains envois : `git push`. Vérifier ensuite que la branche distante possède exactement le même commit que la branche locale. Ne jamais forcer l’envoi pour contourner une divergence.

Avant publication, une recherche de formats usuels de clés privées et jetons a examiné 808 objets de l’historique sans correspondance. Ce contrôle ciblé ne garantit pas l’absence de toute donnée sensible.

## Contenu suivi

- Code de coordination et interface, moteur et ressources Pixel Agents.
- Profils et instructions des agents, catalogue des capacités et politiques de fonctionnement.
- Documentation, feuille de route, rapports de vérification et dépendances figées.
- Infrastructure et trois définitions n8n dans `infra/workflows/` : campagne contrôlée, benchmark La Belle Table et missions réutilisables.
- Configuration d’exemple `infra/.env.example`, contenant uniquement des valeurs à remplacer.

Les définitions n8n présentes dans Git ne constituent pas une synchronisation automatique avec les workflows actifs. Après une modification dans n8n, exporter la définition sans identifiants, vérifier les différences, puis enregistrer la nouvelle version. La même règle s’applique aux réglages modifiés directement dans Paperclip : répercuter les réglages reproductibles dans les fichiers de référence et conserver les données dans une sauvegarde.

## À chaque évolution

1. Vérifier les différences et les fichiers nouveaux ; exclure les données privées et secrets.
2. Effectuer les vérifications adaptées au changement.
3. Créer un commit décrivant le résultat obtenu.
4. Envoyer les commits sur le dépôt privé une fois le distant configuré.
5. Pour un jalon stable, utiliser un tag décrivant la version ; si les données ou leur structure changent, conserver une sauvegarde datée associée au commit.

Un retour à un ancien commit ne restaure pas les bases de données. Pour revenir à un état complet, utiliser le code et la sauvegarde compatibles, selon la procédure de restauration.

## Données et secrets

Les fichiers `.env`, secrets, journaux, caches, dépendances installées, données `.runtime/` et archives `backups/` sont exclus de Git. Les bases de données, missions et conversations relèvent des sauvegardes chiffrées décrites dans `SAUVEGARDE_RESTAURATION.md` et `EXPLOITATION_LOCALE.md`.

Avant la première publication, examiner aussi l’historique Git pour détecter un ancien secret. Le caractère privé du dépôt ne remplace pas cette vérification. La sauvegarde hors du Mac et la conservation séparée de sa clé restent un chantier distinct.
