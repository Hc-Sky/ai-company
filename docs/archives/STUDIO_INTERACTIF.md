# Studio interactif — 27 octobre 2026

> **Retiré du portail le 30 octobre 2026.** Code récupérable dans l’historique Git, jusqu’au commit `de080b5`.

## Intention

La demande utilisateur est de revoir l’ensemble de l’ergonomie et du design : présence d’une équipe, interactions directes et usage quotidien pratique. Le précédent panneau documentaire améliorait la lecture sans repenser le parcours. Cette version remplace l’organisation permanente en deux colonnes par un studio et des espaces de travail ouverts à la demande.

Références consultées :
- Gather, présence spatiale et accès à une personne : https://www.gather.town/virtual-office
- Sage X3, processus visuels donnant directement accès aux fonctions : https://online-help.sagex3.com/erp/12/en-us/Content/FCT/GESAPR.htm
- Linear, recherche et accès rapides aux actions : https://linear.app/docs/select-issues
- Spline, états interactifs et scènes en volume : https://docs.spline.design/basics/what-is-spline

Ces références ont nourri la conception ; aucun service externe ni abonnement n’a été ajouté.

## Fonctions livrées

- Vue en volume en CSS 3D : postes ouvrant les agents natifs, bibliothèque ouvrant les dossiers, table ouvrant une nouvelle demande. Ce n’est pas un ERP 3D complet ni une simulation des déplacements Paperclip.
- Bureau Pixel Agents toujours accessible par bascule. Les mouvements et relectures restent dans ce moteur existant ; la vue en volume utilise des postes fixes et représente les états remontés.
- Prénoms de présentation associés aux identifiants natifs stables : Léa (CMO), Noé (recherche), Iris (rédaction), Sam (qualité), Alex (direction), Milo (Ollama). Aucun agent natif renommé ou nouvel agent créé.
- État d’activité des postes issu des runs, file d’attente et demandes natives ; demandes techniques filtrées dans la vue volume. Perte de connexion explicitée.
- Dossiers sous forme de cartes, filtres existants, raccourci vers les missions attendant l’utilisateur.
- Recherche de missions/actions par texte et identifiant, ouverture par Cmd/Ctrl K.
- Panneau de travail à la demande, fermeture par bouton, fond ou Échap ; boucle de tabulation et rôle de dialogue lors de l’ouverture.
- Formulaire de demande visible lors d’une nouvelle mission ; les missions existantes donnent la priorité au livrable. Historique et contexte regroupés dans un volet dépliable.
- Adaptation CSS aux écrans étroits et respect du réglage système réduisant les animations.

## Vérification

26 tests portail/bureau réussis, syntaxe JavaScript vérifiée et bundle Pixel Agents reconstruit. Navigateur : vue volume inspectée visuellement, clic Léa puis ouverture de LAB-78, recherche LAB-56 et ouverture, formulaire de nouvelle demande ouvert sans soumission. Bascule dossiers/studio/Pixel Agents vérifiée. Un défaut de rendu Canvas lorsque le bureau était masqué a été corrigé ; session neuve sans erreur console après bascule. Aucun nouveau run modèle ou décision métier. Aucun nouvel accès Notion.

Les PDF/CSV conservent les limites de vérification du lot précédent. Le parcours mobile est prévu dans les styles, mais n’a pas fait l’objet d’une recette complète sur appareil mobile.

## Prochaines capacités

Conversation libre avec un spécialiste dans la mission et connecteur Notion restent à construire. Le studio ne les simule pas. La validation de cette direction ergonomique et une utilisation réelle permettront d’ajuster la densité, le vocabulaire et la place du bureau avant d’élargir les fonctionnalités.


## Réorientation après retour utilisateur

Le 27 octobre, l’utilisateur précise que la 3D est une inspiration et souhaite conserver le bureau Pixel animé au premier plan. Le mode Pixel est rétabli par défaut ; la vue volume reste secondaire. La suite relève d’une conception de parcours, avec espace de pilotage pour quelques responsables, autonomie mixte et cas SEO/arborescence. Voir [la recherche UX et la vision produit](../VISION_PRODUIT_ET_RECHERCHE_UX.md). Les défauts de conversation et d’objets de travail n’ont pas été résolus par la refonte visuelle.

Le 28 octobre, un [prototype du parcours SEO](../CONCEPTION_PARCOURS_SEO.md) est disponible à `/atelier/conception`, accessible depuis l’interface actuelle. Il permet de tester les objets de travail, la conversation scénarisée, les versions et les exports avec un bureau Pixel conservé. Son état local reste distinct des missions réelles ; le branchement opérationnel reste à construire.
