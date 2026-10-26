# Spécialiste de recherche concurrentielle — LAB-69

## État actuel : spécialiste qualifié et activé le 26 octobre 2026

Le recrutement de « Recherche concurrentielle IA » a été approuvé par l’utilisateur le 26 octobre, après préparation par le parcours natif `agent-hires`. L’opérateur n’a pas approuvé ce recrutement à sa place. L’agent est maintenant en pause, sans réveil automatique. La demande est liée à LAB-69.

Profil : `agents/missions/RESEARCH.md`, adaptation de Trend Researcher déjà conservé dans `vendor/agency-agents/`, commit `4e3ac3ca6604c75113f52c695dbddcc7af928b46`. Ni outils payants, ni prévisions chiffrées, ni contacts, ni permissions du texte amont ne sont repris. Les réveils automatiques sont désactivés ; création d’agents et de skills interdite au candidat.

## Parcours prévu

Les nouvelles missions classées benchmark sélectionnent **CMO → RESEARCH → QA**. Les autres demandes utilisent **CMO → WRITER → QA**. Le spécialiste remplace le rédacteur sur cette mission et produit le même `execution/livrable.md`, avec critères comparables, sources datées, inconnues et recommandations argumentées. Le nombre minimal de runs reste trois. QA demeure indépendant ; les deux validations humaines et les plafonds restent applicables.

Le champ interne d’étape `WRITER` désigne encore la production et sa correction. L’identité réelle de l’agent et `assigned_role=RESEARCH` sont enregistrés dans l’état du run ; la sous-tâche porte le titre « Recherche concurrentielle ». Les étapes de correction utilisent le même spécialiste, sans sélection d’un autre agent.

## Ce qui est implémenté

- Choix d’une équipe distincte autorisé uniquement pour le benchmark, à partir du catalogue opérateur ; aucune équipe libre fournie par le modèle.
- Profil RESEARCH copié avec les entrées de mission et contrôlé par empreinte.
- Identité et activation du spécialiste figées dans `specialistes.json`, vérifiées avant utilisation et validation ; un changement exige un nouveau cadrage.
- Vérification de l’entreprise, du statut en pause et de l’adaptateur avant toute utilisation. Un candidat non approuvé ne peut pas être lancé.
- Les candidats en attente et agents terminés ne bloquent pas la mise au repos des agents exécutables ni l’exploitation des missions existantes. Ils ne sont jamais réveillés pour contourner leur statut.
- Sauvegarde : conservation des identités et états exacts, y compris le candidat en attente ; compatibilité du contrôle historique pour les anciennes archives.

## Qualification réelle et activation

[LAB-70](http://127.0.0.1:3100/LAB/issues/LAB-70) a exécuté le cadrage CMO, la production avec l’identité propre de RESEARCH (LAB-72), puis QA indépendant (LAB-73). Le comparatif de Neranzoula et Lenôtre s’appuie sur les observations locales du 21 octobre, sans nouvelle collecte. QA PASS, empreinte du livrable vérifiée, paramètres restaurés et six agents en pause.

Le catalogue candidat et la configuration étaient privés au processus de recette, sous verrou de dispatch ; le catalogue actif n’a pas changé pendant les runs. L’opérateur a accepté uniquement le lancement d’une recette explicitement technique. La confirmation finale est restée en attente puis a expiré à la clôture ; aucune approbation métier n’est déduite du test.

Trois runs réussis, 708 761 tokens déclarés au total (cache déjà inclus, pas un montant facturé), aucune mesure de quota restant. Quatre commandes ont échoué à l’intérieur des runs ; les agents ont terminé sans modification opérateur des livrables. La conformité finale a été vérifiée par le superviseur et QA. Voir [preuves, empreintes, consommation et incidents](recettes/specialiste-recherche-069-qualification.json).

Après PASS seulement, la configuration candidate a été activée à l’identique : catalogue version 2, `specialists.RESEARCH.enabled=true`. Les liaisons de la mission et le verdict QA ont été revérifiés contre les fichiers actifs. Les 164 tests ciblés passent avec cette configuration, y compris le correctif de démarrage des moteurs de restauration. Les missions historiques conservent leurs équipes et confirmations d’origine.

La préparation précédente et son absence d’appels modèles sont conservées dans [le relevé du 22 octobre](recettes/specialiste-recherche-069.json). Sa sauvegarde RESTORE-014 conserve le candidat en attente ; elle précède son approbation et ne prouve pas l’état actif du 26 octobre.

## Limites

Ce spécialiste reste documentaire, limité aux sources autorisées et au web public pris en charge. Il n’active ni publication, ni messagerie, ni développement, ni compte privé. Une recette réussie ne garantit pas le classement sémantique de toutes les demandes ou une disponibilité continue. La bibliothèque Agency Agents complète n’est pas activée.

## Sauvegarde de l’état activé

RESTORE-015 a échoué dans le moteur PostgreSQL jetable : le contrôle avait reconnu le serveur provisoire d’initialisation, arrêté avant le serveur final. Le script officiel de l’image utilisée confirme que ce serveur provisoire écoute seulement sur socket Unix. Le contrôle attend désormais la disponibilité TCP sur la boucle locale, sans port publié. La même archive chiffrée a ensuite passé [RESTORE-016](recettes/restauration-016.json) : six agents en pause, huit états de mission, cinq collections et quinze historiques Git. L’échec initial reste conservé ; aucune donnée du laboratoire actif n’a été modifiée par la restauration.

Une nouvelle capture intégrant le correctif a également passé [RESTORE-017](recettes/restauration-017.json). Les moteurs de test et fichiers temporaires ont été supprimés ; aucun modèle n’a été lancé par les opérations de sauvegarde/restauration.
