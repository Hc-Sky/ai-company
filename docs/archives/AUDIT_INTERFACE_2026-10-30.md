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

## Charte retenue le même jour

Direction prise par Claude à la demande de l’utilisateur, à valider : la passerelle d’un bateau. Bleu mer, lignes de carte marine, jaune de pavillon réservé à l’action principale, police Avenir Next sans dépendance externe. L’accueil affiche une phrase issue de l’état réel (« Une décision vous attend »), le bureau Pixel Agents en direct, puis un journal de bord en lignes. Les noms affichent le poste (« Alex, CEO ») ; l’assistant de la page Demande s’appelle désormais « Votre assistant » pour ne plus se confondre avec le CEO. Les missions fermées sont masquées par défaut.

## Remodelage : une mission, une page

Le travail n’est plus éclaté. `/atelier/mission` réunit le besoin, les documents, le cadrage, les validations et le résultat, avec une ligne d’étapes. L’accueil liste les brouillons et les missions et ouvre cette page ; le panneau latéral et le formulaire qui sautait la préparation sont supprimés. Boutons ajoutés : fermer une mission, retirer un brouillon. L’agent d’essai Milo reste dans Paperclip, hors de l’écran.

Dans un dossier, l’assistant répond maintenant à partir des textes du dossier et du corpus de l’activité, avec ses sources. L’extraction de la fiche reste séparée et ne reçoit aucun document. Une réponse invalide n’annule pas la fiche.

## Refonte de l’application

Barre latérale commune, accueil centré sur les décisions, page Missions en tableau et en liste, propriétés sur la page Mission, charte sobre de type système (la charte « passerelle » est abandonnée sur retour de l’utilisateur). Le bureau Pixel Agents rejoint la page Équipe, rendu à zoom entier. Un clic sur un agent ouvre son activité réelle : mission, messages et actions, lus dans le journal Paperclip et actualisés pendant un run. Les commandes ne sont jamais affichées brutes. La réflexion interne n’est pas présente dans ces journaux.

## Vérification

Parcours automatisé dans Chrome : navigation, création, recherche, filtres, liste, graphe, lecture, ajout (ouverture de la fenêtre seulement), équipe, capacités, mission ouverte, largeur de 390 px. Aucune erreur JavaScript ni débordement. Aucun envoi, aucune mission, aucun modèle lancé. Suite de tests complète réussie. Ce parcours ne juge pas la clarté : seul un utilisateur peut le dire.

## Ce qui reste à faire

2. **Mission ouverte :** contenu encore dense, petits boutons et libellés techniques.
3. **Tickets Paperclip :** sept tickets d’essai encore ouverts (LAB-3, 4, 5, 9, 18, 19, 21) ; six lots de feuille de route (LAB-42 à 46, LAB-59) sans agent.
4. **Page Demande et Bibliothèque :** recolorées, mais pas recomposées comme l’accueil.
5. **Charte :** tokens communs posés, mais `office.css` et `library.css` gardent de nombreuses couleurs propres et des règles mortes, dont celles de la vue en volume. Le code de l’ancien formulaire de mission est masqué, pas supprimé.
6. **Assistant :** dans un dossier, il ne lit toujours pas les documents ajoutés.
