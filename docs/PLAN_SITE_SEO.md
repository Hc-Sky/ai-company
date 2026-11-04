# Plan : site de La Belle Table et agent SEO

Proposition du 3 novembre 2026, **à valider avec l'utilisateur avant tout code**. Rien n'est construit.

## Ce que l'utilisateur veut

- Un site Next.js (ou équivalent), hébergé chez Gandi ou équivalent, dépôt GitHub. Il remplace le domaine labelle-table.com.
- Un agent SEO qui organise les silos sémantiques et le cocon, puis propose des pages et 2 à 4 articles de blog par mois.
- Les données de Google Analytics et de Search Console (comptes existants). Aucun outil de mots-clés payant pour l'instant.
- **Tout se passe dans l'Atelier.** N'importe quel responsable valide un contenu, programme sa mise en ligne, voit en direct si elle a réussi et peut revenir en arrière vite. Personne ne touche GitHub à la main, et le site reste en ligne.

## Le cycle de la semaine, calqué sur noctua

Décision de l'utilisateur du 3 novembre 2026 : une fois le site et son architecture en place, l'agent SEO gère le site exactement comme noctua gère un compte Instagram. Au lieu de publier des posts, il met le site à jour. Tout est automatisé de la même façon.

| Quand | noctua (Instagram) | Atelier (site) | Déjà dans l'Atelier |
|---|---|---|---|
| Dimanche 19 h | `agent_analyste` : statistiques des posts, rapport précédent | Analyste SEO : Search Console et Analytics (requêtes, pages, impressions, clics, positions), croisés avec ce qui a été publié et le rapport précédent | Le rapport du dimanche, l'adoption des recommandations |
| Dimanche 20 h | `agent_veille` : marché et concurrents, mémorisés d'une semaine sur l'autre | Veille SEO : pages et sujets des concurrents, recherches publiques, concurrents mémorisés ; s'inspirer, jamais copier | La recherche web en lecture seule |
| Dimanche 21 h | `orchestrateur_marketing` : calendrier et briefs | Planificateur SEO : pages à créer, à modifier ou à optimiser (titres, maillage, mises à jour), un brief par page, rattaché au cocon | Le métier SEO en pilote, les missions |
| Nuit | Visuel, rédacteur | Rédaction des pages ; Lou pour les visuels | Les métiers, les visuels |
| Avant l'humain | `agent_relecteur` | Contrôle qualité, puis tests automatiques du site | Le contrôle indépendant |
| Lundi matin | Notification, validation sur téléphone | « Nouveau planning SEO » dans l'Atelier ; chaque page validée sur son aperçu réel, puis programmée | Le parcours du rapport, la validation des missions |
| Dans la semaine | `agent_publication` à l'heure prévue, jamais de double post | Publication programmée : demande de fusion, tests, déploiement, vérification en direct, retour arrière | Rien : à construire |
| Après un refus | `agent_erreurs` : une leçon proposée | Identique | Les leçons |

Reste à construire pour ce cycle : les connecteurs Google en lecture seule, la veille et le planificateur hebdomadaires, l'aperçu réel d'une page et la publication programmée avec retour arrière. Ces parties attendent le site, son architecture et les vraies données.

## Le parcours dans l'Atelier

| Étape | Qui | Ce qui se passe |
|---|---|---|
| 1. Plan du mois | Agent SEO | Propose les pages et articles du mois, rattachés au cocon, avec la donnée Search Console qui les justifie |
| 2. Validation du plan | Responsable | Garde, retire ou modifie des sujets |
| 3. Rédaction | Agent SEO, Lou pour les visuels | Écrit chaque page dans le format du site (Markdown ou MDX avec ses métadonnées) |
| 4. Aperçu | Superviseur | Construit la page et la montre telle qu'elle sera en ligne. Déjà fait en mise en page provisoire (rendu « article » : résultat Google, contrôles SEO, page) ; à brancher sur le gabarit du vrai site |
| 5. Validation et date | Responsable | Valide, refuse avec un motif ou programme la mise en ligne |
| 6. Publication | Superviseur, jamais l'agent | À l'heure dite : branche, demande de fusion, tests automatiques, fusion si tout est vert, déploiement |
| 7. Suivi en direct | Superviseur | Déploiement terminé, page accessible, sitemap à jour : succès ou échec affiché dans l'Atelier |
| 8. Retour arrière | Responsable, un bouton | Annule la fusion et redéploie la version précédente |

Le lundi, le bilan de la semaine ajoute les chiffres SEO : pages publiées, impressions, clics et positions.

## Garde-fous

- **L'agent n'a aucun accès à GitHub.** Il écrit dans le dossier de sa mission. Le superviseur publie avec un jeton limité au dépôt du site, autorisé seulement sur le dossier de contenu.
- **Tests avant fusion :** construction du site, liens cassés, titre, description, H1, URL canonique, maillage vers la page mère du silo, pas de doublon de sujet. Un test rouge bloque la publication.
- **Peu de pages, chacune utile.** Google sanctionne les pages produites en masse sans valeur propre : chaque page est validée par un humain.
- **Google en lecture seule.** Un compte de service ajouté comme lecteur à Search Console et à Analytics, jamais d'écriture.
- **Identifiants hors Git**, dans `.runtime/` ou le trousseau, comme le reste.

## À prévoir dès maintenant dans le site

À transmettre à l'assistant qui construit la structure :

1. **Un dossier de contenu séparé du code**, par exemple `content/pages/` et `content/blog/`, en Markdown ou MDX. L'agent n'écrira que là.
2. **Des métadonnées obligatoires et vérifiées par un schéma :** titre, description, slug, silo, page mère, date de publication, image, statut.
3. **Des commandes non interactives :** installation, construction, tests (liens, métadonnées), aperçu d'une page.
4. **Un plan de redirections** de l'ancien site vers le nouveau (301), à partir des URL connues de Search Console.
5. **Un sitemap et un robots.txt générés** à partir du contenu.
6. **Une intégration continue sur GitHub** qui lance les tests à chaque demande de fusion.

## Les étapes

| Phase | Contenu | Dépend de |
|---|---|---|
| 0 | Structure du site, techno, hébergement, dépôt, conventions ci-dessus | Toi et l'autre assistant |
| 1 | Connecteur Search Console et Analytics en lecture seule ; chiffres du domaine actuel dans le bilan | Accès aux comptes Google |
| 2 | Agent SEO : cocon et plan éditorial, en documentaire | Phase 1 pour les données ; possible avant, sur la structure |
| 3 | Rédaction, aperçu réel et validation dans l'Atelier | Phase 0 |
| 4 | Publication programmée, suivi et retour arrière | Phase 0, hébergement choisi |
| 5 | Rythme mensuel automatique, 2 à 4 articles | Phases 2 à 4 |

## Points à décider

- **Accès des autres responsables.** L'Atelier tourne aujourd'hui sur ce Mac, à l'adresse 127.0.0.1 : personne d'autre ne peut l'ouvrir, et les droits multi-utilisateurs n'existent pas. « Tout le monde valide » demande un Atelier hébergé (piste VPS déjà évoquée) et des comptes. C'est un chantier à part entière.
- **Hébergement.** Le retour arrière rapide dépend de l'hébergeur : déploiements versionnés, API de déploiement, Node.js ou site statique. À vérifier sur l'offre Gandi retenue ; sinon, garder chaque version construite et rebasculer sur la précédente.
- **Vraies données.** La Search Console du domaine actuel contient déjà des données réelles. Elles entrent dans le bloc de données prévu plus tard, ou on les branche avant ?
