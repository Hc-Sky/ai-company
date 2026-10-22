# Parcours autonome des liens — exigence de livraison

Exigence utilisateur confirmée : le parcours normal demande → liens → sources → clarification → cadrage → production/QA doit fonctionner sans intervention technique de Codex, sans exports ou modification manuelle du manifeste/configuration par l’utilisateur. Les seules interventions normales sont les précisions réellement nécessaires et les validations de décision.

Critères de recette : dépôt d’une mission neuve avec liens publics pris en charge ; acquisition contrôlée par le superviseur ; sources et visuels enregistrés/versionnés et fournis aux capacités adaptées ; conservation des réponses ; cadrage proposé sans redemander les liens ni exiger le format que l’équipe doit proposer ; validation séparée ; consommation visible ; échecs explicites et actionnables dans l’outil ; reprise après redémarrage sans doublon. Tester aussi page inaccessible, page exigeant une connexion et capacité indisponible sans boucle coûteuse. Aucune ouverture générale du réseau aux agents ni contournement d’authentification. Le dépannage manuel de LAB-56 ne satisfait pas cette exigence.

## État constaté

LAB-56 a été débloqué par une acquisition opérateur dans le navigateur le 22 octobre 2026. Quatre sources textuelles sont indexées dans un catalogue propre à la présentation et deux captures initiales sont conservées. Les agents gardent leurs restrictions réseau ; l’ancien catalogue de benchmark est conservé. Cela ne constitue pas un import automatique ou un accès visuel complet par tous les agents.

Suivi : LAB-59. Cette capacité doit être livrée et éprouvée avant de qualifier le parcours comme prêt à l’emploi.

## Premier périmètre automatique éprouvé

L’acquisition HTTPS publique de HTML statique et de paquets __bundler, leurs images embarquées et la recherche web native sont intégrées au parcours. LAB-60 v2 a produit un cadrage prêt sans import manuel. LAB-59 reste en cours pour le rendu navigateur général, les formats supplémentaires et la reprise autonome des incidents. [Fonctionnement, preuves et limites](WEB_PUBLIC_MISSIONS.md).
