# Spécialiste de recherche concurrentielle — LAB-69

## État : intégration préparée, recrutement à approuver

Le candidat « Recherche concurrentielle IA » a été créé par le parcours natif `agent-hires`. Son état est `pending_approval`. L’API de création directe a refusé la création : « Direct agent creation requires board approval ». Aucune approbation n’a été appliquée par l’opérateur. La demande est liée à LAB-69.

Profil : `agents/missions/RESEARCH.md`, adaptation de Trend Researcher déjà conservé dans `vendor/agency-agents/`, commit `4e3ac3ca6604c75113f52c695dbddcc7af928b46`. Ni outils payants, ni prévisions chiffrées, ni contacts, ni permissions du texte amont ne sont repris. Les réveils automatiques sont désactivés ; création d’agents et de skills interdite au candidat.

## Parcours prévu

Après approbation et qualification : un benchmark pourra sélectionner **CMO → RESEARCH → QA**. Les autres demandes resteront **CMO → WRITER → QA**. Le spécialiste remplace le rédacteur sur cette mission et produit le même `execution/livrable.md`, avec critères comparables, sources datées, inconnues et recommandations argumentées. Le nombre minimal de runs reste trois. QA demeure indépendant ; les deux validations humaines et les plafonds restent applicables.

Le champ interne d’étape `WRITER` désigne encore la production et sa correction. L’identité réelle de l’agent et `assigned_role=RESEARCH` sont enregistrés dans l’état du run ; la sous-tâche porte le titre « Recherche concurrentielle ». Les étapes de correction utilisent le même spécialiste, sans sélection d’un autre agent.

## Ce qui est implémenté

- Choix d’une équipe distincte autorisé uniquement pour le benchmark, à partir du catalogue opérateur ; aucune équipe libre fournie par le modèle.
- Profil RESEARCH copié avec les entrées de mission et contrôlé par empreinte.
- Identité et activation du spécialiste figées dans `specialistes.json`, vérifiées avant utilisation et validation ; un changement exige un nouveau cadrage.
- Vérification de l’entreprise, du statut en pause et de l’adaptateur avant toute utilisation. Un candidat non approuvé ne peut pas être lancé.
- Les candidats en attente et agents terminés ne bloquent pas la mise au repos des agents exécutables ni l’exploitation des missions existantes. Ils ne sont jamais réveillés pour contourner leur statut.
- Sauvegarde : conservation des identités et états exacts, y compris le candidat en attente ; compatibilité du contrôle historique pour les anciennes archives.

## Activation encore désactivée

Le catalogue actif reste dans sa version 1 et le benchmark utilise toujours WRITER. `specialists.RESEARCH.enabled=false` dans la configuration. Les 163 tests ciblés passent, dont neuf nouveaux cas : choix limité au benchmark, refus du candidat, profil et correction, indépendance QA, contrôle d’identité et de mapping, retour au rédacteur et états restaurés.

Ces tests utilisent des sorties et des réponses d’API simulées : ils ne prouvent pas un benchmark réel effectué par le nouveau spécialiste. Aucune consommation modèle dans cette préparation.

Sauvegarde et restauration des données vérifiées : [RESTORE-014](recettes/restauration-014.json), cinq agents en pause et le candidat exactement conservé en attente d’approbation, sept états de mission, cinq collections et quatorze historiques Git. Aucun runtime applicatif ni modèle lancé dans la copie restaurée. Cette capture précède le passage de LAB-69 en revue ; la demande native de recrutement était déjà enregistrée. Cela ne qualifie pas le nouveau spécialiste.

## Après l’accord de recrutement

Vérifier la décision native, placer l’agent approuvé en pause, puis effectuer une recette explicitement technique avec cadrage, production RESEARCH et QA. Conserver erreurs éventuelles, empreintes, consommation et restauration des paramètres. Activer l’équipe spécialisée dans le catalogue seulement après résultat concluant ; sinon conserver l’équipe actuelle. Ne pas approuver une mission métier à la place de l’utilisateur.
