# Rapport d’avancement — entreprise IA

État vérifié le 22 octobre 2026 à partir de Paperclip, des services locaux, de la feuille de route, du guide de déploiement et des rapports de recette. Ce document constate l’avancement ; aucune nouvelle intégration ni mission IA n’a été lancée pour le produire.

## Position actuelle

Le socle est un laboratoire local fonctionnel, avec un parcours documentaire réutilisable et des cas réellement exécutés. Le chantier principal est la sécurisation des connaissances et des accès, LAB-42. Le passage à une plateforme d’entreprise autonome, multi-utilisateurs et exploitée en continu reste à réaliser.

Les neuf services contrôlés répondent : Paperclip, n8n, Ollama, Qdrant, Phoenix, recherche documentaire et trois services de coordination. La maintenance est levée ; les cinq agents sont en pause. Les deux contextes de missions actifs sont Laboratoire et La Belle Table. Le contexte Prestigious Yachting est désactivé conformément à la décision de différer l’adaptation métier.

## Réalisations

- **Pilotage :** Paperclip centralise les tâches, leurs étapes, les résultats et les validations. CEO, CMO, Writer et QA sont configurés ; le parcours documentaire effectivement éprouvé est CMO → Writer → QA, encadré par un superviseur.
- **Missions réutilisables :** dépôt d’une demande, proposition de cadrage, confirmation de lancement, production, contrôle qualité et validation finale. Les doublons et cadrages modifiés sont refusés. Une correction puis une relecture sont prévues au maximum. La recette LAB-34 est une validation technique opérateur, distincte d’une approbation métier utilisateur.
- **Cas réalisés :** campagnes fictives et brouillons approuvés, traitement d’un rejet avec correction, puis benchmark réel La Belle Table. LAB-29 est terminé et approuvé pour l’analyse ; les agents ont produit les livrables à partir d’onze observations publiques préparées par l’opérateur. La collecte des sites n’était pas une navigation autonome des agents.
- **Agency Agents :** trois profils sélectionnés, adaptés et versionnés ont été utilisés réellement. Le dépôt complet ne constitue pas une équipe entière activée.
- **Automatisation :** n8n transmet les missions et vérifie périodiquement la boîte de réception. La chaîne conserve les validations humaines. Les anciens workflows de démonstration ne doivent pas être confondus avec le parcours générique actif.
- **Ollama :** embeddings locaux pour la recherche et atelier de génération locale pour des essais courts. La chaîne CMO/Writer/QA reste sur Codex ; elle consomme son quota. L’atelier n’a pas de lecture libre des fichiers ni d’outils d’action.
- **Connaissances :** séparation des corpus, versions et empreintes vérifiées, refus de sources modifiées, supprimées ou expirées, activation contrôlée d’un nouveau catalogue. Retirer une source des recherches n’efface pas ses copies historiques.
- **Protection des commandes :** pour les nouvelles missions, lecture limitée au dossier de mission et aux chemins système minimaux, écriture dans execution/, réseau des commandes coupé. Douze essais système et une recette agent réelle ont des preuves. Les incidents de préparation sont conservés. Tous les outils natifs de lecture et le processus client lui-même ne sont pas qualifiés par cette preuve.
- **Observabilité :** Phoenix conserve les traces instrumentées et permet de relier les étapes aux tâches. La mesure globale des coûts, les plafonds et les alertes restent incomplets.
- **Exploitation :** lancement unique macOS, arrêt contrôlé, redémarrage sans doublon et récupération après interruption simulée. Le lanceur ouvre Docker/Ollama si nécessaire, vérifie les services et ouvre Paperclip.
- **Sauvegarde :** paquet chiffré et restaurations réelles dans des moteurs isolés. RESTORE-005 vérifie 514 fichiers, quatre collections / 76 fragments, huit historiques Git, les bases et la récupération des identifiants sans exposition. Archive et clé restent sur ce Mac ; la récupération complète sur un autre Mac n’est pas démontrée.

Les derniers contrôles enregistrés totalisent **98 tests ciblés réussis**. Ce nombre ne constitue pas une couverture exhaustive de toutes les exigences. Le redémarrage après arrêt des services a été testé ; un reboot macOS n’est pas revendiqué.

## Position par rapport à la feuille de route

| Lot | État constaté | Travail restant |
|---|---|---|
| 1. Missions réutilisables — LAB-40 | Terminé sur le parcours documentaire pris en charge | Élargissement à d’autres capacités ultérieurement. |
| 2. Fiabilité et reprise — LAB-41 + LAB-49 | Recettes locales réussies, lanceur unique disponible | Copie hors machine et réinstallation sur un autre Mac, suivies dans LAB-46. |
| 3. Connaissances et permissions — LAB-42 | **En cours, priorité actuelle** | Autres voies de lecture, révocation, conservation et purge des copies ; rôles multi-utilisateurs et recherche avancée à qualifier. |
| 4. Usage, coûts et alertes — LAB-43 | Bases présentes, lot à compléter | Plafonds, alertes, consommation exploitable, délais et fiabilité mesurés. |
| 5. Catalogue de capacités — LAB-44 | Trois profils documentaires utilisés | Catalogue de parcours validés, choix d’équipe et nouveaux rôles éprouvés. |
| 6. Outils et actions contrôlées — LAB-44 | À développer selon les usages | Connecteurs à droits limités, autorisation d’action et vérification du résultat. OpenClaw reste une option. |
| 7. Interfaces et visualisation — LAB-45 | Interface Paperclip disponible ; couche visuelle supplémentaire non réalisée | Pixel Agents / CLAW3D reliés à de vrais événements si retenus. |
| 8. Recette générale — LAB-45 et lots transverses | Plusieurs recettes ciblées, campagne globale à construire | Protocole commun de missions, pannes et refus ; critères de disponibilité et de qualité mesurés. |
| 9. Pilote entreprise | Reporté conformément à la décision utilisateur | Sources autorisées, intégrations et pilote PY après stabilisation du socle. |

Dans le guide initial : S0 à S4 disposent de réalisations et de recettes locales, avec des limites de sécurité encore ouvertes. S5 est partiel : traces présentes, pilotage des coûts incomplet. Une partie du travail de S8 est déjà engagée grâce aux tests de reprise et de restauration. S6 OpenClaw, S7 visualisation et S9 production limitée ne sont pas validées. Le travail avance par dépendances réelles, pas uniquement dans l’ordre numérique.

## Ce que l’on peut utiliser aujourd’hui

Confier une analyse, un benchmark ou un contenu à partir de sources non confidentielles déjà autorisées ; consulter le cadrage et le résultat ; accepter ou refuser ; obtenir un contrôle qualité ; essayer des tâches de texte courtes dans l’atelier Ollama ; relancer le laboratoire en un seul lancement.

La modularité est démontrée pour ce parcours documentaire. Ajouter une entreprise demande encore de préparer son contexte, ses sources et ses permissions. Le système ne compose pas librement une équipe et des intégrations arbitraires à partir de n’importe quelle demande.

L’accès global à Notion, Salesforce, aux mails et aux données privées de PY n’est pas en place. L’envoi autonome de mails, les modifications CRM et les autres actions métier externes ne sont pas qualifiés. Le fonctionnement permanent sans supervision, la protection multi-utilisateurs et le basculement complet de la chaîne sur Ollama ne sont pas démontrés. Aucune donnée confidentielle n’est admise à ce stade.

## Suite logique

1. Terminer LAB-42 : autres lectures de fichiers, révocation et sort de chaque copie lors d’un retrait de document.
2. Compléter LAB-43 : plafonds, alertes, consommation et visibilité des échecs.
3. Organiser LAB-46 : destination hors machine, clé conservée séparément et récupération testée.
4. Élargir progressivement les capacités et les outils avec des recettes propres à chaque action.
5. Conduire une recette générale, puis préparer le pilote PY, Notion en priorité selon les usages choisis.

Les trois premières priorités peuvent avancer partiellement en parallèle. Aucun pourcentage global fiable n’est déduit du nombre de logiciels installés ou de tickets terminés. Le jalon actuel est : **laboratoire exploitable et parcours documentaire éprouvé ; sécurisation et préparation de l’exploitation entreprise en cours.**

## Repères et preuves

- [Feuille de route](../FEUILLE_ROUTE_SOCLE.md).
- [Benchmark réel et ses limites](../BENCHMARK_REEL.md), résultat approuvé dans [LAB-29](http://127.0.0.1:3100/LAB/issues/LAB-29).
- [Missions réutilisables](../MISSIONS_REUTILISABLES.md) et [recette LAB-34](../recettes/missions-reutilisables-001.json).
- [Connaissances](../CONNAISSANCES_PERMISSIONS.md), [isolation des commandes](../ISOLATION_COMMANDES.md), [LAB-42 en cours](http://127.0.0.1:3100/LAB/issues/LAB-42).
- [Lancement et exploitation](../EXPLOITATION_LOCALE.md), [recette LAB-49](../recettes/lanceur-049.json).
- [Dernière restauration de données](../recettes/restauration-005.json).

Complément du 22 octobre — LAB-50 : registre de retrait et inventaire non destructif des copies connues ajoutés et éprouvés. Aucun retrait métier appliqué. [Preuves et limites](../RETRAIT_CONSERVATION.md). Le lot LAB-42 reste en cours.

LAB-51 : préparation hors ligne d’une ancienne configuration en conservant les retraits récents et les contextes désactivés. Archive chiffrée réellement restaurée, décisions postérieures simulées sur témoins ; aucune activation ni modification métier. [Procédure et limites](../RECONCILIATION_RESTAURATION.md). LAB-42 reste en cours.

LAB-52 : contrôle préalable des entrées de mission renforcé (liens, fichiers spéciaux, configurations imbriquées et bornes de parcours). 105 tests ciblés réussis, douze essais système repassés, cinq dossiers existants compatibles. Aucun contenu métier modifié ni appel modèle ; autres outils natifs toujours à qualifier. [Procédure et limites](../CONTROLE_ENTREES_MISSION.md). LAB-42 reste en cours.

LAB-43 en cours : [suivi de consommation et alertes](../USAGE_COUTS_ALERTES.md) ajouté aux prochaines étapes du parcours réutilisable. 116 tests ciblés réussis, deux alertes techniques reçues dans Paperclip sans appel modèle ; rapport historique disponible. Plafonds par version et contrôles entre runs, pas de quota compte ou montant facturé déduit. LAB-42 reste ouvert ; priorité actuelle à l’usage puis l’interface.

LAB-53 : dialogue de clarification dans Paperclip ajouté. Questions natives humaines, reconnaissance ou sélection du contexte actif, réponses conservées dans la version et recadrage avant validation. Deux runs CMO réels dans LAB-54 ; deux défauts corrigés, finalisation du cadrage après revue opérateur, aucune production. 132 tests ciblés réussis. [Usage, preuves et limites](../DIALOGUE_MISSIONS.md). Équipe toujours fixe ; sélection de spécialistes et interface dédiée ultérieures.
