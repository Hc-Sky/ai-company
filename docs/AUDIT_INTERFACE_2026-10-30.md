# État des lieux de l’interface — 30 octobre 2026

Retour de l’utilisateur : des éléments anciens et nouveaux mélangés, une charte différente selon les pages, des boutons incompris. Constat vérifié dans un navigateur réel, page par page.

## Ce qu’on a trouvé

- **Quatre sites en un :** deux logos, deux slogans, trois navigations, charte verte et charte violette. `/atelier/conception`, une fausse démo aux réponses scénarisées, était liée depuis le vrai portail.
- **Une action, cinq noms :** « Confier une idée », « Une idée ? Confiez-la à l’équipe », « Une nouvelle idée », « Un nouveau besoin », « Parler à Alex ». Il existait aussi deux façons de créer une mission, dont une qui sautait la préparation.
- **Données d’essai mêlées aux vraies :** dossiers « Recette — … » et fichiers de démonstration dans la bibliothèque.
- **Commandes parasites :** « Vue en volume », barre flottante en doublon, slogans au-dessus de chaque titre.

## Ce qui a changé

- Démos retirées du portail : `/atelier/conception` et `interface/prototype/`, récupérables dans Git jusqu’au commit `de080b5`.
- Une seule barre sur toutes les pages : **Accueil, Nouvelle demande, Bibliothèque, Équipe**, avec un socle commun `interface/shell.css`.
- Une seule entrée pour créer : **Nouvelle demande**, qui passe par le dossier préparé.
- Dossiers d’essai masqués dans la bibliothèque et « Mes dossiers », sans suppression sur le disque.
- Conservés : bureau Pixel Agents, grille, liste, graphe interactif, grande lecture, validations natives.

## Vérification

Parcours automatisé dans Chrome : navigation, création, recherche, filtres, liste, graphe, lecture, ajout (ouverture de la fenêtre seulement), équipe, capacités, mission ouverte, largeur de 390 px. Aucune erreur JavaScript ni débordement. Aucun envoi, aucune mission, aucun modèle lancé. Suite de tests complète réussie. Ce parcours ne juge pas la clarté : seul un utilisateur peut le dire.

## Ce qui reste à faire

1. **Identité de l’équipe, à décider :** Alex est à la fois l’assistant qui répond et le CEO du bureau. Milo est un agent d’essai. « Direction du laboratoire fictif » et « CMO IA » s’affichent tels quels.
2. **Accueil :** le bureau animé occupe l’essentiel de l’écran, alors que les décisions à prendre sont sur le côté. Proposition : un bandeau « À valider » en tête et un bureau plus petit.
3. **Mission ouverte :** titre brut, référence LAB, « Votre espace de travail » peu clair.
4. **Missions anciennes :** LAB-86 attend une revue et LAB-54 un lancement ; à clore ou reprendre sur décision de l’utilisateur.
5. **Charte :** tokens communs posés, mais `office.css` et `library.css` gardent de nombreuses couleurs propres et des règles mortes, dont celles de la vue en volume. Le code de l’ancien formulaire de mission est masqué, pas supprimé.
6. **Assistant :** dans un dossier, il ne lit toujours pas les documents ajoutés.
