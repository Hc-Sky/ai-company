# Prototype de conception — bureau et mission SEO

> **Retiré du portail le 30 octobre 2026.** Code récupérable dans l’historique Git, jusqu’au commit `de080b5`.

Livraison du 28 octobre 2026. Point d’entrée : http://127.0.0.1:8012/atelier/conception ; lien « Essayer la conception » dans l’Atelier actuel.

## Intention et périmètre

Éprouver un parcours complet avant le branchement des agents : bureau vivant → brief → intentions → arborescence → modification ciblée → comparaison → version → revue et export. Cette conception applique la direction consignée dans [VISION_PRODUIT_ET_RECHERCHE_UX.md](VISION_PRODUIT_ET_RECHERCHE_UX.md).

Le moteur Pixel Agents et ses ressources existantes sont conservés avec un adaptateur de démonstration distinct. L’espace de travail place le résultat au centre et la conversation à côté, avec le bureau compact. Sur écran étroit, trois accès persistants séparent Travail, Conversation et Équipe. Les déplacements et réponses sont scénarisés et identifiés comme tels.

Il ne s’agit pas d’une analyse SEO de La Belle Table : pages, expressions, intentions et priorités servent à éprouver l’interface. Les faits de départ viennent du contexte fourni par l’utilisateur ; les hypothèses sont identifiées. Aucun volume de recherche, trafic ou positionnement n’est inventé. Aucun appel de modèle, mission Paperclip, décision métier, publication ou connexion Notion n’est exécuté par cette page.

## Parcours à essayer

1. Entrer dans la mission et préciser le brief.
2. Explorer la matrice, filtrer les expressions puis ouvrir une page.
3. Dans l’arborescence, sélectionner « Plateaux traiteur » : son brief et le contexte du message portent sur cette page.
4. Essayer « Séparer entreprises / particuliers ». Lire l’avant/après, puis appliquer ou garder l’actuel.
5. Ouvrir Versions : consulter l’ancienne structure ou la restaurer dans une nouvelle version.
6. Modifier directement un titre, un objectif ou un rattachement ; enregistrer une nouvelle version ou annuler les changements.
7. Ouvrir un agent pour consulter son rôle et lui adresser la prochaine demande dans le même fil.
8. Relire la version dans Revue et essayer les exports.

La demande libre est conservée dans le fil ; les réponses générales restent limitées aux scénarios annoncés. « Préciser ce brief » ajoute une piste de travail, sans prétendre produire une vraie recherche.

## Persistance et exports

- Versions, sélection, conversation et brouillons conservés dans ce navigateur (`atelier.conception.seo.v1`). Pas de synchronisation multiutilisateur ni de stockage serveur.
- Les versions précédentes ne sont pas écrasées ; la restauration crée une version supplémentaire. Les déplacements cycliques et les propositions périmées sont refusés.
- HTML : dossier lisible comprenant tableau de structure, briefs et provenance, avec styles d’impression. L’impression PDF dépend du navigateur ; aucun moteur de génération PDF ajouté.
- CSV : matrice de la version courante avec provenance et volumes explicitement non renseignés ; cellules pouvant être interprétées comme formules neutralisées.
- JSON : pages et sources structurées de la version courante.
- Le bouton de réinitialisation concerne uniquement cette démonstration et demande confirmation dans l’interface.

## Vérifications

Le parcours brief → matrice → sélection d’une page → proposition → application → restauration → rechargement a été exercé dans le navigateur. La reprise a également conservé les versions après réouverture le lendemain. Revue et décision locale ont été vérifiées uniquement sur la démonstration.

Les trois exports ont été téléchargés et leur contenu comparé : version 3, huit pages, sources et avertissements conservés. La mise en page du fichier HTML téléchargé et l’impression PDF n’ont pas fait l’objet d’une recette visuelle de sortie ; l’ouverture du fichier local a été refusée par la politique du navigateur et n’a pas été contournée.

L’affichage grand écran et les vues Travail / Conversation / Équipe sur écran étroit ont été inspectés. Aucun débordement horizontal de la page n’a été observé au format étroit (largeur CSS mesurée de 341 px). Cela ne remplace pas une recette sur téléphone physique. Le navigateur ne remonte aucune erreur de console lors du parcours vérifié.

Contrôles automatisés : tests du modèle de versions et brouillons, 32 tests portail/bureau (dont six pour les routes de conception), syntaxe JavaScript et vérification des différences. Les tests ne qualifient pas l’utilité du produit ni les futures exécutions réelles.

## Organisation technique

- `interface/conception/` : page, styles, interactions, modèle local et moteur Pixel compilé.
- `interface/src/conception-office.ts` : adaptateur de démonstration sans accès aux missions réelles.
- `node interface/build/build-conception.mjs` : reconstruction du moteur avec la dépendance esbuild déjà présente.
- Routes statiques de conception dans `coordination/portal.py`, liste de fichiers autorisés, HTML limité à localhost, sans création de session métier ni consultation du superviseur.
- Le service des missions a été redémarré le 27 octobre après vérification de l’absence de mission/exécution active sous verrou de distribution. Aucun autre service n’a été redémarré. Le lanceur habituel dessert aussi le prototype ; aucun service supplémentaire n’est nécessaire.

## Suite

Recueillir les retours d’usage sur ce parcours, puis construire sa première tranche réelle : conversation durable par mission, résultats structurés, révisions reliées à une exécution qualifiée et données sourcées. Notion et les autres connecteurs restent des lots distincts. La présence du prototype ne ferme pas ces lots de la feuille de route.
