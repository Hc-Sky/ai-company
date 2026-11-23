-- Site de La Belle Table : contenu publié, dans le schéma `web` de Supabase « la table web » (base de l'ERP).
--
-- L'Atelier reste la source (cerveau SEO, décisions de l'utilisateur) : « Mettre en ligne » remplace ici tout le contenu
-- d'un coup (coordination/supabase_web.py), puis la compilation du site le lit (même forme que seo/plan.json).
-- Rien dans ce fichier ne touche aux schémas de l'ERP. Aucun mot de passe : les rôles en reçoivent un à part
-- (`alter role ... password`), hors Git. RLS active partout ; l'API publique (anon, authenticated) ne voit rien.

create schema if not exists web;
comment on schema web is 'Site de La Belle Table : contenu publié par l''Atelier, lu à la compilation du site.';

create table web.pages (
  route          text primary key check (route like '/%'),
  ordre          integer not null,
  titre          text not null,
  gabarit        text not null,
  parent         text,
  silo           text,
  mot_cle        text,
  h1             text,
  title          text,
  description    text,
  bouton         text,
  ancienne_route text,
  niveau         text not null,
  porte          text not null,
  phase          text not null,
  optionnelle    boolean not null default false,
  publication    text not null check (publication in ('lancement', 'apres_validation', 'plus_tard')),
  au_lancement   boolean not null,
  contenu        json  -- json (et non jsonb) : garde l'ordre des blocs et des clés
);

create table web.liens (
  depart      text not null,
  arrivee     text not null,
  emplacement text not null,
  ordre       integer not null,
  ancre       text,
  portee      text not null,
  primary key (depart, arrivee, emplacement)
);

create table web.redirections (
  ancienne               text primary key,
  nouvelle               text,
  decide_le              text,
  destination_construite boolean
);

create table web.gabarits (
  nom   text primary key,
  ordre integer not null,
  pages text,
  blocs text
);

create table web.regles (
  ordre   integer primary key,
  section text not null,
  texte   text not null
);

-- Les plateaux du site. erp_product_id : le produit de catalog.products le jour où le plateau entre dans l'ERP
-- (pas de clé étrangère : le site ne dépend pas du schéma de l'ERP).
create table web.produits (
  id             text primary key,
  ordre          integer not null,
  nom            text not null,
  prix_ttc       numeric(10, 2),
  quantite       text,
  convives       text,
  format         text,
  composition    text,
  photo          text,
  erp_product_id bigint
);

-- Une ligne par mise en ligne : quand, depuis quel export, avec quel décompte.
create table web.publications (
  id        bigint generated always as identity primary key,
  publie_le timestamptz not null default now(),
  genere_le timestamptz,
  source    text,
  resume    jsonb not null
);

-- Rôles du site : lecture pour la compilation (CI), écriture pour l'Atelier. Aucun droit hors du schéma `web`.
do $$ begin
  if not exists (select from pg_roles where rolname = 'web_lecture') then create role web_lecture login; end if;
  if not exists (select from pg_roles where rolname = 'web_ecriture') then create role web_ecriture login; end if;
end $$;

grant usage on schema web to web_lecture, web_ecriture;
grant select on all tables in schema web to web_lecture;
grant select, insert, update, delete on all tables in schema web to web_ecriture;
grant usage on all sequences in schema web to web_ecriture;

do $$ declare t text; begin
  foreach t in array array['pages', 'liens', 'redirections', 'gabarits', 'regles', 'produits', 'publications'] loop
    execute format('alter table web.%I enable row level security', t);
    execute format('create policy lecture on web.%I for select to web_lecture, web_ecriture using (true)', t);
    execute format('create policy ecriture on web.%I for all to web_ecriture using (true) with check (true)', t);
  end loop;
end $$;
