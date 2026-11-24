# Bilan du déploiement — 21 octobre 2026

> **Document historique, non actualisé depuis le 26 octobre 2026.** État et priorités en vigueur : [REPRISE_DEVELOPPEMENT.md](REPRISE_DEVELOPPEMENT.md).

> **Interface quotidienne — LAB-74, 26 octobre.** L’Atelier est disponible sur http://127.0.0.1:8012/atelier et ouvert par le lanceur existant. Dépôt, questions, validations natives, résultats et états réels des agents. 179 tests ciblés ; recette navigateur et clôture d’un témoin sans nouvelle production. [Mode d’emploi et limites](INTERFACE_QUOTIDIENNE.md).

> **Mise à jour du 26 octobre — LAB-69.** Premier spécialiste RESEARCH approuvé, qualifié dans LAB-70 et activé pour les nouveaux benchmarks. Trois runs réels, QA PASS, 163 tests ciblés. Les autres missions conservent WRITER. [État, preuves et limites](SPECIALISTE_RECHERCHE.md).

> **Suite du système — LAB-44 / LAB-64, 22 octobre.** Catalogue versionné des trois parcours documentaires, consignes et contrôles adaptés au choix du CMO, capacités prévues explicitement indisponibles. Équipe toujours CMO → WRITER → QA ; choix de nouveaux spécialistes à qualifier. [Détails](CATALOGUE_CAPACITES.md). LAB-56 a entre-temps terminé sa production documentaire et reçu la validation de l’utilisateur ; aucun support visuel fabriqué.

> **Retrait documentaire éprouvé : LAB-50, suite LAB-42.** Registre de refus des usages futurs, plans opérateur en deux temps et inventaire des copies connues. Recette réelle sur témoins Qdrant/Ollama ; 98 tests ciblés passent. Aucun document métier retiré ou effacé. L’effacement exhaustif et la remise en service complète des anciennes sauvegardes restent à qualifier. Voir [la procédure](RETRAIT_CONSERVATION.md).

> **Lancement unique éprouvé le 22 octobre : LAB-49.** Double-clic sur `Lancer le laboratoire.command` : ouverture de Docker/Ollama si nécessaire, attente des moteurs, relance des services absents, contrôle des catalogues et ouverture de Paperclip. Docker arrêté et services manquants remis en route réellement ; second clic sans doublon ; arrêt complet puis relance réussie. 71 tests ciblés passent ; pas de reboot macOS ni appel modèle pour cette recette. Voir [le mode d’emploi](EXPLOITATION_LOCALE.md).

> **Isolation des commandes éprouvée : suite LAB-42, recette LAB-48.** Lecture limitée à la mission et aux chemins système minimaux, écriture dans execution/, réseau des commandes coupé. Douze essais système et un run agent vérifié ; deux incidents de préparation conservés, dont un run sans livrable. Agents remis en pause, aucune donnée confidentielle utilisée. Cela ne qualifie pas tous les outils de lecture ni la conservation/purge ; LAB-42 reste en cours. Voir [les détails](ISOLATION_COMMANDES.md).

> **Connaissances et versions renforcées : LAB-42 en cours.** Le superviseur lie les nouvelles missions à un catalogue précis, refuse les sources modifiées, supprimées ou périmées et invalide les anciens cadrages après changement de version. Recette réelle Qdrant/Ollama et 59 tests ciblés réussis, sans génération IA. Isolation des fichiers accessibles aux agents et politique de purge encore à éprouver ; aucune donnée confidentielle admise. Voir [les preuves et limites](CONNAISSANCES_PERMISSIONS.md).

> **Fiabilité locale éprouvée : LAB-41.** Arrêt et redémarrage des cinq services natifs et quatre conteneurs ; récupération après interruption simulée, instructions et configurations restaurées sans appel modèle. Nouvelle sauvegarde restaurée, puis retestée depuis l’archive seule : quatre collections, 76 fragments, deux états de mission et cinq historiques Git. La copie hors machine, un vrai redémarrage macOS et la réinstallation complète sur un autre Mac restent à éprouver. Voir [la procédure d’exploitation](EXPLOITATION_LOCALE.md).

> **Parcours documentaire réutilisable testé : LAB-33/34/35/36/37, lot LAB-40.** Dépôt Paperclip, cadrage, confirmation de lancement, production, QA et confirmation finale ; trois exécutions réelles réussies et 37 tests ciblés. Les deux confirmations de la recette ont été appliquées par l'opérateur sur une tâche technique, sans prétendre à une validation métier utilisateur. Workflow n8n dédié, sources et espace propres à la version ; refus des anciens cadrages et lancements en double. Les vérifications planifiées récentes ont un statut success ; l'incident des anciens enregistrements d'historique incomplets est conservé séparément. PY est reporté et désactivé à la demande de l'utilisateur. Voir [le mode d'emploi](MISSIONS_REUTILISABLES.md) et [la feuille de route du socle](FEUILLE_ROUTE_SOCLE.md).

> **Premier cas métier réel exécuté : benchmark La Belle Table, LAB-29/30/31/32.** n8n a transmis la mission, Qdrant/Ollama a fourni le contexte de onze observations publiques et CMO → Writer → QA a produit le cadrage, le rapport, le comparatif et un verdict documentaire PASS. Trois profils Agency Agents adaptés et versionnés ont été chargés pendant les runs. Deux incidents de précontrôle conservés, dont une reprise opérateur avant analyse après création du dépôt Git. Trois runs d'analyse réussis, réglages restaurés et agents remis en pause ; validation humaine acceptée le 21 octobre 2026 et LAB-29 clôturé après vérification de l’empreinte du rapport. Voir [le parcours et ses limites](BENCHMARK_REEL.md).

> **Sauvegarde chiffrée et restauration des données validées : LAB-28.** Un paquet existant a restauré les bases et fichiers dans des moteurs séparés : 300 fichiers vérifiés, clés n8n déchiffrées sans affichage, index et traces retrouvés. Services sources sains ; aucune relance d’agent. Reprise applicative complète et copie hors machine restent à éprouver. Voir [la procédure](SAUVEGARDE_RESTAURATION.md).

> **Rejet et correction réels éprouvés dans LAB-25.** Défaut éditorial détecté, une correction Writer, QA final PASS. Deux revues supplémentaires ont été nécessaires pour réparer le cadrage du cas de test. Lots approuvés inchangés, agents en pause, aucune publication. Voir [la recette et ses incidents](recettes/CORRECTION_REELLE.md).

> **Campagne intégrée n8n validée techniquement : LAB-22/23/24.** Quatre envois n8n, une seule campagne, trois runs modèles réussis, QA PASS. Même parent retrouvé après redémarrage du service de liaison. Nouveau lot validé dans Paperclip le 21 octobre 2026 ; LAB-22 clôturé. Aucun envoi ni publication. Voir [le fonctionnement et les limites](archives/INTEGRATION_N8N_CAMPAGNE.md).

> **Ajout Ollama : atelier local disponible et testé dans LAB-18.** Modèle Qwen3 4B, réponse livrée avec validation humaine, zéro appel Codex pour le test ; les quatre agents Codex restent en pause. Voir [le mode d’emploi](ATELIER_OLLAMA.md). La chaîne complète n’est pas encore migrée vers Ollama.

> **Dernière mise à jour : campagne via relais validée après reprise contrôlée (LAB-14/15/16).** Trois runs réussis, trois brouillons PASS, deux sous-tâches créées par relais. Trois brouillons validés par l’utilisateur le 21 octobre 2026 ; LAB-14 clôturé. Aucun envoi ni publication. Voir `projects/campaign-demo/recette-chaine-001/synthese-validation.md`. Le déclenchement depuis n8n a été éprouvé ensuite dans LAB-22 ; le fonctionnement continu reste à éprouver.

Bilan consolidé à partir du guide, des fichiers et des recettes. Les tableaux intègrent les étapes réalisées ; les écarts de l’audit initial sont conservés comme historique. Les six services ont répondu lors du contrôle final Phoenix. Cela ne prouve pas une disponibilité permanente.

## Conclusion

Le laboratoire local fonctionne pour des scénarios fictifs contrôlés et a exécuté une première mission réelle bornée : le benchmark La Belle Table, désormais validé humainement. Deux chaînes fictives ont des preuves : stratégie validée → trois brouillons → revue QA ; brief manuel n8n → recherche documentaire → ticket Paperclip avec sources → reprise sans doublon. LAB-22 les relie sur le brief fictif approuvé. Le benchmark utilise désormais un corpus public séparé et des instructions adaptées. Cela ne démontre pas une exploitation continue ou une autonomie pour des briefs arbitraires.

## Phases du guide — état actualisé

| Phase | État | Limite principale |
|---|---|---|
| S0 Préparation | Sources consolidées | Git et lanceurs versionnés ; sauvegarde globale chiffrée et restauration de données testées, copie hors machine à organiser. |
| S1 Paperclip + Codex | Validé sur scénario local | Exécution technique et stratégie produites ; lanceur commun disponible ; Docker Desktop et Ollama à ouvrir au préalable, démarrage automatique macOS non installé. |
| S2 Équipe de quatre agents | Recette contrôlée validée | CMO → Writer → QA via relais ; LAB-14 approuvé. Correction réelle éprouvée ensuite dans LAB-25, avec incidents de cadrage conservés. |
| S3 n8n | Campagne pilote intégrée | Quatre envois manuels, une campagne CMO → Writer → QA, reprise de la liaison sans doublon ; supervision continue et notifications restent à compléter. |
| S4 Recherche documentaire | Validé sur deux documents fictifs | Ollama, Qdrant et API protégée testés ; corpus réel, droits par projet et tests d’obsolescence restent à traiter. |
| S5 Observabilité et coûts | Pilote Phoenix validé | Cinq étapes RAG/Ollama corrélées ; refus tracé et recherche disponible pendant une panne du collecteur. Codex/n8n et coûts abonnement non rapprochés. |
| S6 OpenClaw | Non démontré, optionnel | À ajouter seulement pour un besoin d’outils ou d’interactions identifié. |
| S7 Visualisation | Non démontré, optionnel | Nécessite de vrais événements et une intégration adaptée. |
| S8 Recette complète et restauration | Données restaurées en copie isolée | Correction réelle, panne du collecteur et restauration des données éprouvées. Redémarrage des services locaux éprouvé ; récupération complète sur un autre Mac, isolation élargie et copie hors machine restent à tester. |
| S9 Production limitée | Non atteinte | Dépend des validations précédentes et du périmètre réel. |

## Preuves principales

- projects/codex-smoke-test/hello.txt : premier test technique.
- projects/campaign-demo/strategie.md et validation-strategie.md : stratégie et accord humain.
- projects/campaign-demo/brouillons-linkedin.md : trois textes fictifs.
- projects/campaign-demo/controle-qualite.md : verdict PASS sur ces contenus uniquement.
- docs/rag/recette-locale.json : deux recherches réelles, accès sans clé refusé, versions et empreintes contrôlées.
- work/n8n-rag-resultat.json dans l’espace de travail Codex : recette LAB-RAG-001, deux transmissions successives, un seul ticket LAB-8 (1b7b6036-3204-4142-9bfe-9d2ff66d84cf), sources vérifiées dans le ticket, clôturé après test. CMO et routine remis en pause ; aucune exécution du CMO ni publication pendant cette recette.

## Écarts relevés lors de l’audit initial (historique)

Les points Git et état documentaire ont depuis été traités. Les autres écarts restent à examiner selon les recettes ultérieures ci-dessous.

1. docs/ETAT_DEPLOIEMENT.md décrit un état antérieur : approbation encore annoncée en attente, n8n et RAG annoncés non réalisés. Il doit être actualisé.
2. Le dépôt principal possède un commit initial, mais les répertoires applicatifs apparaissent non suivis. Initialiser Git ne suffit pas à historiser les modifications. Examiner les fichiers avant tout ajout afin de conserver les secrets exclus.
3. Scripts et preuves sont répartis entre ai-company et Documents/ChatGPT/PY/work. Centraliser les éléments utiles à l’exploitation.
4. La routine de réception exige maintenant brief_context. Adapter les anciens workflows avant de les réutiliser.
5. Certains marqueurs du contexte transmis, notamment preview_only, décrivent l’étape de préparation ; les distinguer du résultat effectif de transmission pour éviter un suivi ambigu.
6. Les empreintes des images Docker utilisées ont été figées dans des fichiers complémentaires. Vérifier leur usage systématique dans les procédures de démarrage.
7. Une sauvegarde SQL avait été signalée pendant le déploiement ; son emplacement et son actualité n’ont pas été revalidés ici. La sauvegarde locale du code RAG existe, mais ne remplace pas celle des bases, volumes, clés et configurations. Aucun test de restauration complet attesté.
8. Une interruption liée au quota avait affecté la rédaction. Des fichiers exploitables et un QA ultérieur existent, mais la reprise automatique face à cette situation n’est pas validée.

## Ordre de travail proposé

1. Consolider l’état, Git, les exports des workflows sans secrets et les procédures de démarrage/arrêt.
2. Valider humainement le nouveau lot LAB-22 ; étendre ensuite le pilote à un autre brief approuvé et éprouver un rejet réel. Le chemin de correction est borné et testé automatiquement, sans rejet provoqué sur cette campagne.
3. Étendre le pilote Phoenix validé aux étapes accessibles de la chaîne intégrée, avec liaison brief/ticket. Mesurer tokens, durées, erreurs et coûts réellement disponibles. Ne pas assimiler un coût absent à un coût nul.
4. Tester indisponibilité des services, documents modifiés/supprimés, refus de publication au point d’action, isolation et reprise après redémarrage.
5. Sauvegarder bases, volumes, configurations et clés de façon adaptée ; restaurer sur un environnement séparé et mesurer la perte de données et le délai de reprise.
6. Définir le premier usage métier réel et ses sources autorisées ; ensuite seulement préparer une production limitée. Ajouter OpenClaw ou une visualisation si ce besoin le justifie.

Aucune preuve de publication réelle, d’autonomie complète, d’isolation entre organisations ou de capacité de production n’est déduite des tests locaux réussis.


## Mise à jour après campagne du 21 octobre 2026

LAB-9/10/11 : plan CMO, trois nouveaux brouillons et QA réalisés. La campagne assistée est documentée et les textes sont PASS ; le blocage documentaire initial B1 a été levé après preuve opérateur. La délégation autonome reste non validée (API refusée depuis la sandbox du CMO, timeout à 120 secondes). LAB-9 reste en revue pour décision humaine, Writer et QA terminés. Agents en pause, instructions et délais initiaux restaurés. Voir docs/recettes/e2e-campagne-001.json et projects/campaign-demo/recette-e2e/synthese-validation.md. Aucun envoi ni publication.


## Coordination limitée — test du 21 octobre 2026

LAB-12 → LAB-13 : création automatique d’une tâche Writer à partir d’une demande fichier du CMO, via relais borné côté opérateur. Run CMO réussi ; sept tests automatisés passent. Aucun accès réseau ajouté à la sandbox de l’agent, aucun Writer lancé ni publication. Agents et réglages initiaux restaurés, relais arrêté. L’accès API natif et la chaîne autonome complète restent non validés. Voir docs/decisions/ADR-002-coordination-locale.md et docs/recettes/delegation-relais-001.json.


## Validation humaine de LAB-14

Le 21 octobre 2026, l’utilisateur a validé les trois brouillons de LAB-CHAINE-001. Décision consignée dans Paperclip, empreinte du lot inchangée, LAB-14 terminé. Aucun envoi ni publication autorisé. Agents toujours en pause. Voir projects/campaign-demo/recette-chaine-001/validation-humaine.md.


## Phoenix — recette du 21 octobre 2026

Phoenix 20.23.0 en local avec image figée, stockage persistant et traces sans contenu. PHOENIX-001 : recherche authentifiée sur DEMO-001/002, génération Ollama, cinq étapes corrélées reçues ; 670 tokens d’entrée et 358 de sortie déclarés par Ollama. Accès sans clé valide refusé avec erreur tracée ; sentinelles privées absentes des traces ; recherche toujours disponible lorsque Phoenix est arrêté ; traces conservées après redémarrage. Dix-sept tests ciblés passent. Aucun agent réveillé, aucune publication ni appel Codex par cette recette. Le statut de pause de l’atelier est conservé. Voir docs/OBSERVABILITE.md et docs/recettes/phoenix-001.json. Prochaine étape : relier la chaîne contrôlée au brief n8n puis éprouver correction/reprise.


## Campagne n8n — recette du 21 octobre 2026

Workflow manuel Q8nChainDemo001AB importé sans publication. Brief d5964cb1-45c9-457f-a6c7-32c7ef30d415 vérifié et transmis avec les deux sources figées. Exécutions n8n 14/15/16/17 réussies : lancement, doublon pendant traitement, reprise après redémarrage du service de liaison, puis relecture après achèvement. Une mission parent LAB-22 et deux enfants LAB-23/24, trois runs modèles réussis, trois brouillons et QA PASS. Cinq étapes Phoenix reçues avec le même identifiant de trace pour l’acceptation et les étapes supervisées ; RAG relié par l’identifiant du brief. Refus d’accès sans clé, d’autre projet et de publication vérifiés. Vingt tests ciblés passent, dont la limite de correction et le refus d’un nouveau corpus non approuvé. Cinq agents LAB remis ou conservés en pause. Nouvelle demande de validation humaine préparée dans LAB-22 ; celle de LAB-14 ne s’applique pas à ce nouveau lot. Aucun envoi ni publication. Voir docs/recettes/n8n-integration-001.json et docs/recettes/n8n-chaine-001.json.


## Validation humaine de LAB-22

Le 21 octobre 2026, l’utilisateur a accepté dans Paperclip la demande de validation des trois brouillons. Acceptation vérifiée, empreinte du lot inchangée et LAB-22 terminé. Les cinq agents LAB restent en pause. Validation de contenu uniquement ; aucune publication ni aucun envoi. Voir projects/campaign-demo/recette-n8n-001/validation-humaine.md.


## Rejet et correction réels — LAB-25

Recette technique sur copie du lot LAB-22 approuvé : premier QA NEEDS_REVISION, correction Writer unique, maintien du rejet sur le plan de test, réparations opérateur des références puis du calendrier, verdict final PASS. Cinq runs réels au total ; aucune boucle de deuxième correction Writer. Les trois runs initialement prévus ont été complétés par deux revues QA dues à des erreurs de préparation du superviseur. Vingt-trois tests ciblés passent ; huit spans vérifiés dans Phoenix sur les trois traces du parcours. Les lots approuvés LAB-14 et LAB-22 sont inchangés, les cinq agents LAB en pause et les réglages Writer/QA restaurés. LAB-25 clôturé comme test technique ; aucune approbation humaine de nouveaux contenus ni publication déduite. Prochaine étape : véritables sauvegardes des données et clés, puis restauration dans un environnement séparé. Cette inspection portait seulement sur backups/ et ses copies de code ; les sauvegardes horaires SQL natives de Paperclip ont été retrouvées ensuite dans .runtime.


## Sauvegarde et restauration — RESTORE-001

LAB-28 terminé. Paquet global AES-256-GCM avec clé distincte hors Git ; exports PostgreSQL adaptés aux deux versions en place, snapshots Qdrant et sauvegarde SQLite en ligne. Restauration du paquet seul sans contact avec les applications sources : 300 fichiers conformes aux empreintes, deux missions approuvées et cinq agents en pause retrouvés, six workflows et trois identifiants n8n déchiffrés (sans export de leur contenu), deux clés locales comparées, deux points Qdrant et alias conformes avec recherche réelle, 39 spans et 17 traces Phoenix. Corruption et mauvaise clé refusées dans le test de chiffrement. Ressources de restauration et fichiers temporaires déchiffrés supprimés ; services sources sains. La clé de paquet et les archives restent sur ce Mac ; aucune copie hors machine ni planification ajoutée. Les sessions de connexion Codex/Claude et les poids Ollama ne sont pas inclus. La restauration de données est démontrée, pas une reprise applicative complète sur machine neuve. Voir docs/SAUVEGARDE_RESTAURATION.md et docs/recettes/restauration-001.json.

LAB-51 : préparation hors ligne d’une ancienne configuration en conservant les retraits récents et les contextes désactivés. Archive chiffrée réellement restaurée, décisions postérieures simulées sur témoins ; aucune activation ni modification métier. [Procédure et limites](RECONCILIATION_RESTAURATION.md). LAB-42 reste en cours.

LAB-52 : contrôle préalable des entrées de mission renforcé (liens, fichiers spéciaux, configurations imbriquées et bornes de parcours). 105 tests ciblés réussis, douze essais système repassés, cinq dossiers existants compatibles. Aucun contenu métier modifié ni appel modèle ; autres outils natifs toujours à qualifier. [Procédure et limites](CONTROLE_ENTREES_MISSION.md). LAB-42 reste en cours.

LAB-43 en cours : [suivi de consommation et alertes](USAGE_COUTS_ALERTES.md) ajouté aux prochaines étapes du parcours réutilisable. 116 tests ciblés réussis, deux alertes techniques reçues dans Paperclip sans appel modèle ; rapport historique disponible. Plafonds par version et contrôles entre runs, pas de quota compte ou montant facturé déduit. LAB-42 reste ouvert ; priorité actuelle à l’usage puis l’interface.

LAB-53 : dialogue de clarification dans Paperclip ajouté. Questions natives humaines, reconnaissance ou sélection du contexte actif, réponses conservées dans la version et recadrage avant validation. Deux runs CMO réels dans LAB-54 ; deux défauts corrigés, finalisation du cadrage après revue opérateur, aucune production. 132 tests ciblés réussis. [Usage, preuves et limites](DIALOGUE_MISSIONS.md). Équipe toujours fixe ; sélection de spécialistes et interface dédiée ultérieures.

Internet — premier périmètre LAB-59 livré : liens HTTPS publics acquis automatiquement et recherche native live dans les missions réutilisables. LAB-60 v2 : trois pages, huit images embarquées, recherche et consultation observées, cadrage prêt sans import manuel. 146 tests ciblés et douze essais système passent. Réseau des commandes toujours coupé ; pages privées, rendu JS général et reprise autonome des incidents restent hors qualification. [Usage et preuves](WEB_PUBLIC_MISSIONS.md).
