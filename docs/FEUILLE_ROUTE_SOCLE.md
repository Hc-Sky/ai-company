# Feuille de route — compléter le socle avant contextualisation entreprise

> **Historique des lots et de leurs preuves. L’ordre en vigueur est dans [REPRISE_DEVELOPPEMENT.md](REPRISE_DEVELOPPEMENT.md) ;** il remplace le « prochain incrément » ci-dessous, déjà livré.

Avancée produit du 29 octobre : [pilote de préparation SEO](PILOTE_PREPARATION_SEO.md). Données désignées, profil métier versionné et contrôles de transmission intégrés au dossier existant ; recette technique réussie, sans exécution réelle d’un spécialiste. Prochain incrément : dépôt de fichiers/ZIP et traçabilité, selon le [cap de supervision](CAP_PRODUIT_SUPERVISION_DONNEES_METIERS_2026-10-29.md). Cette avancée ne clôture pas les limites d’isolation, de restauration ou de mise en production recensées ci-dessous.

Priorité confirmée par l'utilisateur le 21 octobre 2026 : compléter le projet générique ; l'adaptation à Prestigious Yachting et aux autres activités viendra dans un second temps. Les besoins PY sont conservés en réserve et son contexte est désactivé. Une installation complète ne signifie pas l'activation de tous les outils optionnels : chaque capacité doit avoir un usage et une recette.

## État de départ

Paperclip, n8n, Ollama, Qdrant et Phoenix sont installés. Des chaînes fictives, un benchmark réel approuvé et un parcours documentaire réutilisable ont des preuves. Des profils Agency Agents sélectionnés sont adaptés et versionnés. Une sauvegarde chiffrée et deux restaurations des données couvrent maintenant les missions, quatre collections et cinq historiques Git. Le redémarrage contrôlé des services et la récupération d’une interruption simulée sont éprouvés (LAB-41). Le socle n'est pas encore une plateforme de production autonome, multi-utilisateurs ou multi-entreprises.

## Ordre des prochains lots

| Lot | Résultat attendu | Critère de sortie observable |
|---|---|---|
| **1. Missions réutilisables** | Une nouvelle demande ne nécessite pas de script propre à la mission. | Dépôt, cadrage, lancement, QA et validation finale éprouvés ; version modifiée et doublon refusés ; états et livrables visibles. Recette principale réussie, limites documentées. |
| **2. Fiabilité et reprise — recette locale réussie** | Le socle peut être arrêté, redémarré et réparé sans perdre son état ni rejouer les actions. | Démarrage documenté des services ; arrêt contrôlé d'un worker ; restauration des instructions ; reprise explicite des états incertains ; nouvelle sauvegarde/restauration couvrant toutes les collections et missions. Copie hors machine et clé séparée à organiser. |
| **3. Connaissances et permissions** | Contextes, projets et documents ont des périmètres techniques cohérents. | Version, fraîcheur, suppression et refus hors projet vérifiés ; aucune donnée sensible avant isolation éprouvée ; corpus de questions étalon. Les consignes dans les prompts ne suffisent pas à satisfaire cette étape. |
| **4. Usage, coûts et alertes** | L'opérateur comprend consommation, échecs et décisions nécessaires. | Plafonds et alertes effectivement testés ; traces reliées aux tâches ; coût non tarifé explicitement signalé ; aucun succès UI pour un résultat incertain. Mesurer les délais et la fiabilité sur un protocole fixe. |
| **5. Catalogue de capacités** | Choisir une équipe et un parcours parmi des capacités réellement validées. | Profils versionnés, critères et droits par capacité ; nouveaux rôles testés avant activation. Le trio documentaire actuel ne vaut pas une équipe libre de développement, prospection ou administration. |
| **6. Outils et exécution contrôlée** | Les agents peuvent accomplir certaines actions, pas seulement proposer du texte. | Adaptateur à périmètre explicite, autorisation d'action, vérification du résultat, échec et doublon éprouvés. OpenClaw est optionnel, à introduire pour un besoin concret après stabilisation. Pas d'accès général au Mac ou aux comptes par défaut. |
| **7. Interfaces et visualisation** | Voir les agents et décisions à partir d'événements réels. | Statuts, liens et approbations synchronisés ; pas d'activité visuelle inventée. Pixel Agents intégré au portail : agents réels, mouvements, bulles de décisions et relais issus des étapes enregistrées. Dialogue libre et recette générale restent ouverts. |
| **8. Recette générale** | Évaluer le système au-delà d'une démonstration réussie. | Jeu préétabli de missions, pannes et refus ; résultats mesurés, limites connues et runbooks à jour. Les objectifs de disponibilité, délai et taux de succès du cahier des charges restent à mesurer. |
| **9. Pilote entreprise** | Ajouter le contexte et les intégrations d'une activité choisie. | Sources et droits choisis, réponses de référence, pilote accompagné, puis élargissement selon la qualité. PY, Notion, historique de mails et Salesforce appartiennent à ce lot ultérieur. |

## Règles de suivi

Pour chaque lot : conserver un état constaté, des preuves, les incidents et les limites. Distinguer « configuré », « testé techniquement », « approuvé humainement » et « prêt pour une exploitation continue ». Aucun pourcentage global n'est déduit du nombre de composants installés.

Le cahier des charges et le guide de déploiement restent les références. Notamment : F-009/010 pour arrêt et coûts, F-019/020 pour reprise/restauration, F-021/022/023 pour utilisateurs et recherche, F-024 pour autorisations d'actions, F-026/028/030 pour bureau, équipe développement et modèles. Ces dernières capacités ne sont pas déclarées terminées par la seule recette documentaire.

Preuves du lot 2 : [exploitation locale](EXPLOITATION_LOCALE.md), [redémarrage et récupération](recettes/fiabilite-041.json), [restauration actualisée](recettes/restauration-002.json), [archive seule](recettes/restauration-002-archive-seule.json). La copie hors machine et le rétablissement complet sur un autre Mac restent ouverts ; aucune disponibilité continue n’est déduite de ces tests.

LAB-42 en cours : liaison des missions aux versions documentaires, contrôle de fraîcheur (30 jours), retrait des sources et refus hors contexte éprouvés avec Qdrant/Ollama. Voir [connaissances et permissions](CONNAISSANCES_PERMISSIONS.md). L’isolation des lectures de fichiers des agents et la conservation/purge restent à éprouver ; aucune donnée confidentielle admise.

Suite LAB-42 : isolation des commandes des nouvelles missions activée, douze essais système et recette Paperclip LAB-48 réussis ; incidents LAB-47 conservés. [Détails](ISOLATION_COMMANDES.md). Autres outils de lecture et règles de conservation/purge encore à éprouver.

LAB-49 terminé le 22 octobre : lanceur macOS unique à la racine, démarrage de Docker/Ollama si besoin, services relancés et vérifiés, second clic sans doublon. [Preuve](recettes/lanceur-049.json). Cela complète l’exploitation locale sans clôturer LAB-42 ni la récupération sur une autre machine.

LAB-50, sous-étape LAB-42 terminée : registre de retrait et inventaire des copies connues éprouvés avec témoins. Les sources retirées sont refusées pour les usages futurs, y compris après changement de version. Prévisualisation en deux temps, aucun effacement métier. [Procédure et limites](RETRAIT_CONSERVATION.md). L’effacement exhaustif, la remise en service complète d’une ancienne archive et les autres voies de lecture restent ouverts.

LAB-51 : préparation hors ligne d’une ancienne configuration en conservant les retraits récents et les contextes désactivés. Archive chiffrée réellement restaurée, décisions postérieures simulées sur témoins ; aucune activation ni modification métier. [Procédure et limites](RECONCILIATION_RESTAURATION.md). LAB-42 reste en cours.

LAB-52 : contrôle préalable des entrées de mission renforcé (liens, fichiers spéciaux, configurations imbriquées et bornes de parcours). 105 tests ciblés réussis, douze essais système repassés, cinq dossiers existants compatibles. Aucun contenu métier modifié ni appel modèle ; autres outils natifs toujours à qualifier. [Procédure et limites](CONTROLE_ENTREES_MISSION.md). LAB-42 reste en cours.

Décision du 22 octobre : priorité déplacée vers LAB-43, puis l’interface quotidienne. LAB-42 reste ouvert avec ses limites documentées et aucune donnée confidentielle admise. LAB-43 en cours : suivi des tokens/durées par mission, réservations persistantes, plafonds de cinq lancements et seuil d’un million de tokens par version, alertes natives éprouvées sur témoins ; coût monétaire et quota compte inconnus. [Périmètre, preuves et suite](USAGE_COUTS_ALERTES.md).

LAB-53 : dialogue de clarification dans Paperclip ajouté. Questions natives humaines, reconnaissance ou sélection du contexte actif, réponses conservées dans la version et recadrage avant validation. Deux runs CMO réels dans LAB-54 ; deux défauts corrigés, finalisation du cadrage après revue opérateur, aucune production. 132 tests ciblés réussis. [Usage, preuves et limites](DIALOGUE_MISSIONS.md). Équipe toujours fixe ; sélection de spécialistes et interface dédiée ultérieures.

Exigence utilisateur du 22 octobre : aucun traitement technique manuel dans le parcours normal. L’acquisition des liens, la préparation des sources et la coordination doivent être autonomes ; questions utiles et validations restent humaines. Le dépannage de LAB-56 ne qualifie pas cette capacité. Priorité LAB-59 : [critères de livraison](ACQUISITION_LIENS_AUTONOMIE.md).

Internet — premier périmètre LAB-59 livré : liens HTTPS publics acquis automatiquement et recherche native live dans les missions réutilisables. LAB-60 v2 : trois pages, huit images embarquées, recherche et consultation observées, cadrage prêt sans import manuel. 146 tests ciblés et douze essais système passent. Réseau des commandes toujours coupé ; pages privées, rendu JS général et reprise autonome des incidents restent hors qualification. [Usage et preuves](WEB_PUBLIC_MISSIONS.md).

LAB-56 : production documentaire réellement terminée puis validée par l’utilisateur le 22 octobre. Trois formats comparés, trame en huit séquences et grille de décisions ; QA PASS. Pas de support visuel fabriqué. [Preuve](recettes/lbt-presentation-056.json).

Suite choisie par l’utilisateur : développement du système d’agents. LAB-44 en cours, premier lot LAB-64 : [catalogue des capacités](CATALOGUE_CAPACITES.md). Trois parcours documentaires explicites, choix par le CMO, consignes et contrôle adaptés, capacités prévues séparées. Équipe encore fixe ; nouveaux spécialistes et outils à qualifier avant activation.

LAB-69 : [premier spécialiste de recherche](SPECIALISTE_RECHERCHE.md) préparé avec une équipe benchmark distincte, sans run supplémentaire. 163 tests ciblés passent. Recrutement natif en attente d’approbation utilisateur ; activation désactivée et catalogue actuel inchangé. Recette réelle du spécialiste encore à effectuer après approbation.

26 octobre — LAB-69 : recrutement approuvé par l’utilisateur, recette réelle LAB-70 réussie (CMO, RESEARCH, QA), puis activation du catalogue version 2. Les nouveaux benchmarks engagent le spécialiste ; analyse et contenu gardent WRITER. 163 tests ciblés passent. [Preuves et limites](SPECIALISTE_RECHERCHE.md). LAB-44 reste ouvert pour les autres capacités ; interface et visualisation restent à construire.

LAB-74 — premier espace quotidien livré : [L’Atelier](INTERFACE_QUOTIDIENNE.md), relié à Paperclip et au superviseur existant. Dépôt, questions, décisions distinctes, résultats, révision et états agents réels. Le lanceur habituel ouvre le portail. Recette navigateur LAB-75, clôture du témoin LAB-77 sans modèle supplémentaire, 179 tests ciblés. Un défaut de transmission du choix de contexte et un affichage d’usage vide ont été corrigés. Bureau animé, dialogue libre, recette générale et pilote entreprise restent ouverts ; LAB-45 n’est pas clôturé par ce premier lot.

26 octobre — [Bureau Pixel Agents connecté](BUREAU_PIXEL_AGENTS.md) : moteur tiers réellement intégré, six agents natifs, animation conditionnée aux runs Paperclip, questions et validations existantes, relais datés et relecture historique explicite. 76 tests ciblés passent ; navigateur vérifié avec LAB-78 et la carte LAB-54 non soumise. Aucun nouveau run modèle pour cette recette. Première visualisation réelle livrée ; LAB-45 reste ouvert pour la recette générale et les usages quotidiens à éprouver.


27 octobre — clarification de la cible produit : bureau Pixel maintenu en entrée principale ; premier public = quelques responsables ; autonomie mixte (routines connues et validation des nouvelles actions). [Recherche UX et parcours de référence](VISION_PRODUIT_ET_RECHERCHE_UX.md) : analyse sémantique → arborescence SEO, conversation durable et objets de travail interactifs, puis Notion et futur CRM/ERP. Cette orientation ne clôture aucun lot technique et n’active aucune intégration métier.

28 octobre — [Premier assistant écrit local](ASSISTANT_ECRIT_LOCAL.md) : conversation persistée par contexte dans SQLite, recherche documentaire autorisée, sources datées et compteurs de génération ; transfert explicite vers un brouillon de mission, sans lancement à ce stade. Appel direct Ollama retenu pour ce lot ; Hermès reste en évaluation. 58 tests ciblés passent. Les essais réels ont montré des limites de clarification et un défaut de rappel corrigé sur le scénario témoin. Mémoire longue/partagée, recette qualitative générale, sauvegarde de la nouvelle base, multiutilisateur et voix restent ouverts.


### 29 octobre 2026 — contexte manquant dans le dossier

Ajout livré : textes, fichiers et références publiques, avec reçu de lecture, aperçu, exclusion et choix des sources SEO. Les entrées lisibles sont liées et figées dans la mission native. Aucun ajout à la mémoire partagée, au graphe ou à Notion. Mode d’emploi : [APPORTER_DU_CONTEXTE.md](APPORTER_DU_CONTEXTE.md). L’exécution réelle d’une mission utilisant ces nouvelles pièces reste à qualifier après validation du besoin ; les recettes de ce lot ne lancent pas de spécialiste.


### 30 octobre 2026 — bibliothèque visuelle intégrée

Remplacement du formulaire documentaire empilé par une bibliothèque commune accessible depuis le pilotage et les missions : vignettes, liste, graphe de provenance, grande lecture centrale et ajout dans une fenêtre dédiée. Ce lot donne une interface au graphe des relations déjà connues ; il n’installe pas Graphify ni une extraction sémantique de la mémoire métier. Voir [BIBLIOTHEQUE_VISUELLE_2026-10-30.md](BIBLIOTHEQUE_VISUELLE_2026-10-30.md).


### 30 octobre 2026 — préalables à la première mission SEO

La sauvegarde chiffrée omettait `.runtime/assistant` (dossiers, conversations, apports). Elle le capture désormais, avec copie en ligne des bases SQLite et contrôle à la restauration : [recette 019](recettes/restauration-019.json), aucun modèle appelé. Les archives antérieures ne contiennent pas ces données. Copie hors machine toujours à organiser. Critères de la mission fixés avant lancement : [CRITERES_MISSION_SEO_LBT_2026-10-30.md](CRITERES_MISSION_SEO_LBT_2026-10-30.md).
