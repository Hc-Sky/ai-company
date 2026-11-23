# Supabase « la table web » : inventaire du 23 novembre 2026

Lecture seule (transaction `read only`), par la chaîne de connexion de `.env.supabase` (hors Git). Rien n'a été écrit.
Attention : le pooler Supabase ignore `PGOPTIONS` ; forcer la lecture seule dans la session (`set session characteristics as transaction read only`).

## Ce qu'il y a

- Projet `vcfeplfuwobsjchjqbli` (eu-west-3), PostgreSQL 17. C'est la base de l'**ERP** (collègue de l'utilisateur) : 75 tables dans `catalog`, `core`, `crm`, `fulfillment`, `inventory`, `kitchen`, `ops`, `sales`, `transport`, `private` ; 17 migrations (21 sept. → 16 oct. 2026) gérées par l'ERP.
- **Schéma `web` : vide** (aucune table, vue, fonction ni type), créé hors migration, aucun droit accordé hors `postgres`. C'est la place prévue pour le site.
- Sécurité : RLS activée sur toutes les tables, **aucune politique** : l'API publique (`anon`, `authenticated`) ne lit rien ; l'ERP passe par son rôle `fls_app` ou la clé `service_role`. Aucun utilisateur `auth`. Un bucket privé `media` (vide).
- Catalogue ERP (`catalog.products`, 47 produits) : 25 produits traiteur = la **carte yachting** (Package 4/6/8 Pax, brochettes, fromages, charcuterie, boissons ; prix HT et TVA) et 22 produits Sea Toys. **Les 9 plateaux du site n'y sont pas.** Allergènes : `core.allergens` (14 codes), reliés aux ingrédients par `inventory.item_allergens` et `kitchen.item_allergens_resolved`.

## Pistes pour la migration (à valider)

- Le site n'utilise que le schéma `web`, par des rôles dédiés : lecture seule pour la compilation (CI), écriture pour le back-office de l'Atelier ; aucun droit sur les schémas de l'ERP, sauf lecture ciblée du catalogue et des allergènes le jour où les plateaux y entrent.
- Les tables `web` passent par des migrations, coordonnées avec le collègue de l'ERP (même historique `supabase_migrations`).
- Restent locales : analyses SEO (mots-clés, Search Console, concurrents, agence, Nina).
