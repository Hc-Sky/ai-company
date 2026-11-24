# Cap produit : superviser l’activité, donner du contexte, mobiliser les bons métiers

Cadrage du 29 octobre 2026, issu des dernières précisions utilisateur. Il complète la [vision UX](VISION_PRODUIT_ET_RECHERCHE_UX.md) et le [premier parcours continu livré](PARCOURS_CONTINU_PREMIER_LOT.md). Les éléments cibles ci-dessous ne sont pas des fonctionnalités déjà activées.

Avancée du même jour : [préparation SEO livrée](PILOTE_PREPARATION_SEO.md), avec désignation des documents, blocage des entrées manquantes et profil Agency Agents versionné porté par le rôle de production existant. La recette est technique ; une production réelle reste à éprouver. Le dépôt ZIP et le recrutement d’autres métiers restent à construire. Le tableau ci-dessous décrit l’état de départ de ce cadrage.

## Produit attendu

L’entrée principale devient un **espace de pilotage de l’activité** : projets, missions et automatisations, agents responsables, exceptions, résultats et décisions. La conversation permet d’interroger cette activité et de lancer un nouveau travail sans apprendre l’architecture technique.

Le bureau Pixel reste une vue vivante de l’équipe, intégrée au pilotage et agrandissable. Le dossier de mission livré fournit le parcours de préparation et de suivi ; il ne constitue pas à lui seul le futur accueil global. Le CRM/ERP métier conserve ses données et règles. L’Atelier lui apporte cette couche d’assistance et de supervision.

## Écart entre le présent et la cible

| Besoin | Aujourd’hui | Suite requise |
| --- | --- | --- |
| Préparer puis suivre une mission | Dossier persistant, fiche relue, lien natif, questions et documents | Clarification plus riche et conversation de supervision après lancement |
| Comprendre l’activité globale | Missions, agents et relais déjà projetés depuis Paperclip | Vue commune projets/routines, exceptions, résultats et indicateurs réels |
| Fournir des données au bon moment | Corpus autorisés et acquisition Web des missions ; pas d’envoi ZIP dans le nouveau dossier | Détection des entrées manquantes, dépôt, aperçu et rattachement au bon contexte |
| Choisir un métier | Trois références Agency Agents importées ; parcours bornés analyse/benchmark/contenu | Registre de profils qualifiés, sélection selon la mission et rattachement visible |
| Donner de l’autonomie | Orchestration et validations existantes, routines n8n du laboratoire | Règles propres à chaque routine opérationnelle et connecteur, exceptions et reçus |
| Comprendre les connaissances | Sources versionnées et recherche vectorielle existantes | Graphe navigable relié aux sources, dates, versions et autorisations |
| Droits d’entreprise | Un opérateur local | Contrôles serveur avant ouverture à plusieurs rôles ; administration complète ultérieure |

## Le chemin d’une mission

1. **Comprendre le résultat attendu.** Clarifier le problème et le périmètre, en réutilisant les informations déjà disponibles et encore valides.
2. **Vérifier les entrées utiles.** Afficher « disponible », « à fournir », « à confirmer ». Demander seulement les données nécessaires au résultat. Si une analyse documentaire est possible mais qu’un audit exhaustif ne l’est pas, proposer ce périmètre explicitement.
3. **Recueillir le contexte manquant.** Selon le cas : documents, ZIP d’exports, liens, images, catalogue ou accès à un connecteur. Expliquer ce qui sera utilisé et pourquoi. Une absence d’accès n’est pas une absence de donnée dans l’entreprise.
4. **Préparer le plan et les métiers.** Choisir les compétences, les outils qualifiés et le format du résultat ; montrer les limites et les décisions attendues.
5. **Exécuter dans l’autorisation applicable.** Les routines connues suivent leurs règles approuvées. Un nouveau projet ou une nouvelle action extérieure suit la validation nécessaire au rôle et à son périmètre.
6. **Produire, vérifier et conserver.** Résultat adapté au contenu, versions, sources, contrôle qualité, puis mise à disposition et indexation selon la politique du contexte.

### Exemple SEO

Le système identifie l’objectif : benchmark, architecture sémantique, audit technique ou rédaction. Ces travaux n’ont pas les mêmes entrées. Le site et les offres peuvent suffire à une proposition documentaire ; des conclusions sur les performances ou l’indexation demandent des données adaptées. Le spécialiste vérifie les accès et les manques au lieu de remplir des indicateurs fictifs.

S’il manque des exports utiles, l’utilisateur voit une demande précise, par exemple un export de pages ou de performances avec la période souhaitée et la raison. Le système conserve ce rattachement dans la mission. Le ZIP n’est pas exécuté ; il est inventorié, contrôlé, borné en volume et en profondeur puis extrait dans un espace prévu. Refuser chemins sortants, liens symboliques, archives chiffrées non prises en charge et expansion excessive fait partie de l’implémentation à qualifier.

Les documents reçus restent des données. Ils n’accordent pas d’autorisations aux agents. Leur provenance, contexte, date, version et droits accompagnent l’indexation. Notion pourra servir de référentiel et d’espace de restitution ; Qdrant restera une voie de recherche sur les contenus autorisés. L’envoi à Notion n’est pas relié à ce parcours aujourd’hui et ne doit pas devenir un transfert implicite de tout fichier reçu.

## Agency Agents : recruter une compétence utilisable

Le dépôt [Agency Agents](https://github.com/msitarzewski/agency-agents) contient des profils spécialisés. Le profil [SEO Specialist](https://github.com/msitarzewski/agency-agents/blob/main/marketing/marketing-seo-specialist.md) couvre notamment audit, stratégie de contenu et architecture. Ces instructions fournissent une base métier ; elles ne créent pas les accès aux données ni les outils d’exécution.

Notre import actuel ne contient que les références recherche de tendances, synthèse et contrôle de réalité. Le catalogue du superviseur n’engage pas automatiquement un expert SEO, un monteur ou un designer. Le profil SEO n’est pas présenté comme déjà installé ou exécuté.

Le registre à construire doit associer : identité et version du profil, compétences, types de mission, données requises, outils autorisés, capacités réellement éprouvées, format de sortie, contrôles de qualité et limites de consommation. Chaque affectation conserve le profil utilisé et la raison du choix. Un rôle peut être porté par un agent ou une sous-tâche ; le nombre de personnages n’est pas le nombre de modèles appelés en parallèle.

Premier métier recommandé : **SEO**, pour prolonger notre cas réel existant. Ensuite, choisir une capacité de production visuelle précise plutôt qu’une étiquette générale « création ». Un profil vidéo sans moteur de génération/montage, fichiers de travail et rendu vérifié ne permet pas de promettre un film.

Le recrutement doit sélectionner des versions revues du catalogue, avec le minimum d’accès nécessaire. Il ne télécharge ni n’exécute aveuglément des scripts à chaque mission. Une compétence absente ou non qualifiée doit apparaître comme telle dans l’interface.

## Pixel Agents : une représentation du vrai travail

Les améliorations proposées portent sur l’adaptateur déjà intégré, pas sur l’ajout d’un autre serveur Pixel :

- Scène mieux proportionnée, déplacements plus courts, zones de projet et de mission lisibles ; éviter les changements automatiques de caméra pendant la lecture.
- Noms et spécialités cohérents ; au clic, ouvrir tâche, état, dernière action datée, outils employés et résultat associé.
- Métiers affectés à la mission visibles ; mouvements de travail reliés à des événements confirmés. Les mouvements de repos restent décoratifs.
- Objets utiles : décisions en attente, résultats prêts, routines à surveiller, sources demandées. Les mêmes destinations existent hors du décor et au clavier.
- Une vue compacte accompagne le cockpit et le dossier, avec un bouton pour agrandir l’équipe. Les animations respectent la pause et les préférences d’accessibilité.

« Pourquoi l’agent agit » doit montrer déclencheur, objectif, règle appliquée, sources et résultat observé. Il n’est pas nécessaire d’exposer un raisonnement interne pour rendre le travail compréhensible.

## Pilotage et autonomie

Le cockpit devra montrer les projets actifs, les prochaines décisions, l’activité récente, les routines et leur dernière exécution, ainsi que les erreurs ou données manquantes. Les statistiques sont liées à des faits disponibles : exécutions terminées, délais, réponses attendues, dernières vérifications et consommations connues. Les indicateurs commerciaux attendent les données des outils métier.

L’assistant de supervision doit pouvoir répondre à « où en est ce projet ? », « pourquoi cette relance est-elle prévue ? », « qu’est-ce qui attend mon avis ? » et recevoir des retours rattachés à la bonne mission/version. Le premier lot livré s’arrête encore aux échanges de préparation et aux cartes natives après transmission ; ce dialogue transversal reste à construire.

Pour une routine telle qu’une relance email, prévoir périmètre, déclencheur, destinataires autorisés, contenu, fréquence, responsable, arrêts et gestion des exceptions. L’affichage d’un calendrier ou d’un badge n’active pas l’envoi. Le connecteur et le reçu d’action doivent confirmer ce qui a réellement eu lieu.

La gestion administrative complète peut venir après la V1. En revanche, avant d’ouvrir à plusieurs collaborateurs, le serveur devra contrôler qui peut créer un projet, engager une routine, modifier son périmètre ou approuver une action. Un bouton masqué n’est pas un contrôle de droits. La V1 actuelle reste limitée à l’opérateur local.

## Graphe de connaissances

Commencer par nos relations réelles : **projet → mission → sources → livrables → versions → décisions**, complétées par les agents et routines associés. Cliquer sur un nœud ouvre l’objet ; filtrer par projet, entreprise ou date garde un graphe lisible. Ajouter une donnée emprunte le même chemin d’import, de provenance et de rattachement que dans une mission.

Les liens explicitement enregistrés et les rapprochements suggérés doivent être distingués. Chaque lien conserve sa provenance et sa date ; une hypothèse n’est pas présentée comme un fait. Les autorisations sont filtrées côté serveur avant de fournir les nœuds au navigateur. Un contexte désactivé ne doit pas réapparaître par son voisinage.

Une première vue peut être construite depuis nos registres existants. L’adoption de Graphify reste une décision distincte, fondée sur le [travail de recherche déjà consigné](archives/RECHERCHE_GRAPHIFY_2026-10-28.md) et une comparaison sur nos questions. Une jolie vue de graphe ne démontre pas une meilleure mémoire ou une réponse plus juste.

## Ordre conseillé après le lot livré

1. Qualifier la préparation d’une mission SEO : entrées attendues, détection des manques et spécialiste versionné.
2. Livrer le dépôt de données et sa traçabilité ; relier un premier rendu structuré au vrai travail, avec modification ciblée et versions.
3. Unifier la supervision des missions/routines et intégrer le bureau Pixel au même espace ; ajouter la conversation de supervision sur ces objets.
4. Exposer le graphe des relations déjà connues et l’ajout de sources, puis évaluer les enrichissements utiles.
5. Éprouver une routine opérationnelle réelle et ses exceptions, avant une gestion administrative plus large.

Le pilote OmniRoute de développement est un chantier d’exploitation distinct : [vérification et prérequis](archives/OMNIROUTE_DEVELOPPEMENT_2026-10-29.md). Il ne doit pas retarder l’utilité quotidienne de la mission ni activer des actions métier par effet de bord.
