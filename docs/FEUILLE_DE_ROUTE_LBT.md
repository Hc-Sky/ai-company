# Feuille de route : site de La Belle Table

Mise à jour : 24 novembre 2026. Ordre de priorité : d'abord ce qui bloque la mise en ligne, puis ce qui la rend mesurable et utile, puis le reste. Cocher au fil des lots ; l'état détaillé reste dans `REPRISE_DEVELOPPEMENT.md`.

Décisions du 17 novembre : **pas de boutique, tout passe par le devis** ; site sur **Cloudflare**, données du site sur **Supabase** (projet « la table web »), Atelier plus tard sur un **VPS**, devis vers l'**ERP** par **n8n** avec e-mail à Logan.

## 1. Bloquant pour la mise en ligne

| # | Tâche | Qui | État |
|---|---|---|---|
| 1.1 | Redirections 301 et en-têtes au format Cloudflare (`_redirects`, `_headers`), à la place de `vercel.json` | Claude | fait (PR du site n° 21) |
| 1.2 | Bandeau de consentement (CNIL, Consent Mode v2) relié à GTM | Claude | fait (PR du site n° 22) |
| 1.3 | Fusionner les PR du site n° 19 (sous-menus) et n° 20 (GTM) | Claude | fait |
| 1.4 | Corriger l'accueil : « Vous pouvez également ~~demander~~ un devis » (mot perdu dans l'export du 17 novembre) | Utilisateur, dans l'onglet « Site » | à faire |
| 1.5 | Formulaire de devis → fonction Cloudflare `/api/devis` → webhook n8n (ERP + e-mail à Logan) | Claude | fait côté site (PR du site n° 40) ; attend les réglages n8n du collègue |
| 1.6 | CI/CD : qualité (HTML, recette, tests navigateur, accessibilité), aperçu par PR, production contrôlée en ligne avec retour arrière, `master` protégé (PR du site n° 23, 24) | Claude | fait ; envoi réel inactif jusqu'aux secrets Cloudflare |
| 1.6 b | Poser les secrets `CLOUDFLARE_API_TOKEN` (Cloudflare Pages : Edit) et `CLOUDFLARE_ACCOUNT_ID` : le staging s'active, l'ancien site reste en ligne | Utilisateur | fait le 23 novembre : staging `https://lbt-staging.pages.dev` (projet à part, PR du site n° 34 ; le projet `la-belle-table` déjà présent dans le compte, d'origine inconnue, n'est pas touché) |
| 1.6 c | Essais complets sur le staging (chaîne, aperçus, mises à jour depuis l'Atelier) avant toute bascule | Utilisateur + Claude | après 1.6 b |
| 1.7 | Domaine : accès DNS de labelle-table.com, règle apex → www, date de bascule de l'ancien site | Utilisateur | attend |
| 1.8 | Textes juridiques : CGV, mentions légales, confidentialité (structure du modèle shop.tableauxparis.com, texte propre à LBT) | Claude rédige, l'utilisateur valide | rédigées le 24 novembre (document Claude « Pages juridiques du site — projet de textes ») ; attend les 14 infos de la société |
| 1.9 | Description Google des CGV (« commande en ligne » via order-catering.com) | Utilisateur | réglé : la description parle de devis, pas de commande en ligne |

## 2. Mesure

| # | Tâche | Qui | État |
|---|---|---|---|
| 2.1 | Créer la propriété GA4 et la balise Google dans GTM (`G-…`), publier ; réglages dans le README du site, section « Mesure d'audience » | Utilisateur | fait le 23 novembre (G-WZ1M5WDYD0, consentement requis) |
| 2.2 | Donner l'accès « Lecteur » GA4 au compte `atelier-lecture@…` | Utilisateur | fait : GA4 relié à l'Atelier (24 novembre) |
| 2.3 | Brancher GA4 dans l'Atelier (`configurer … --ga4`), tuile de l'accueil | Claude | après 2.1–2.2 |
| 2.4 | Soumettre le sitemap dans Search Console après la bascule | Claude | après 1.7 |

## 3. Contenus

| # | Tâche | Qui | État |
|---|---|---|---|
| 3.1 | Page « À propos » : fait main, laboratoire sur les hauteurs de Nice, lien Instagram ; storytelling de proximité (fournisseurs, circuit court, hygiène, labo, livraison) | Claude rédige, l'utilisateur valide | attend l'adresse Instagram |
| 3.2 | 18 blocs de texte encore « à rédiger » | Agence SEO / utilisateur | il ne reste que « À propos » (24 novembre) |
| 3.3 | Valider les pages de l'agence dans « À valider » | Utilisateur | en cours |
| 3.4 | Photos des plateaux | La Belle Table | attend |

## 4. Données et back-office

| # | Tâche | Qui | État |
|---|---|---|---|
| 4.0 | Historique des modifications du site, avec retour à l'état d'avant (`/site/historique`, déclencheurs SQLite sur `decision`, passé retrouvé dans les sauvegardes) | Claude | fait (PR n° 140) |
| 4.1 | Inventaire de Supabase « la table web » (tables existantes, RLS) | Claude | fait le 23 novembre : base de l'ERP, schéma `web` vide réservé au site (`docs/SUPABASE_INVENTAIRE.md`) |
| 4.2 | Données du site dans Supabase (schéma `web`) : le back-office y envoie le plan, la CI du site le lit | Claude | fait le 23 novembre (PR n° 158, 159 ; PR du site n° 35) |
| 4.3 | Publication depuis le back-office : « Envoyer sur le staging » vérifie, envoie dans Supabase et reconstruit le staging | Claude | fait le 23 novembre (PR n° 159, 164) ; bascule du domaine : page « Bascule » |
| 4.4 | Connexion à l'ERP : catalogue, prix, allergènes, mise à jour des plateaux ; devis reçus dans l'ERP | Claude | attend le nom de l'ERP et son API |

## 5. Plus tard

- Agence SEO, lot 3 : optimisation des pages publiées, enrichies des variantes absorbées.
- Boutique order-catering.com (carte yachting), une fois le catalogue complet ; paiement en ligne par prestataire.
- Atelier sur un VPS (accès de l'équipe hors de ce Mac).
- Plateaux en 3D : chantier lancé le 24 novembre (photogrammétrie, `scan3d/` de l'Atelier, essai `essais/modele-3d/` du site) ; visuels Canva.

## Ce que La Belle Table doit fournir

E-mail de Logan · nom et accès de l'ERP · accès Cloudflare et DNS · propriété GA4 · adresse Instagram · informations de la société (raison sociale, SIRET, siège, hébergeur, directeur de publication) · photos · description des CGV.
