"""Schéma `web` du site dans Supabase : migration, droits des rôles, aller-retour du plan.

Sur une base PostgreSQL jetable, jamais sur Supabase : SUPABASE_WEB_TEST_DSN donne une connexion administrateur à un
serveur local (ex. `docker run -e POSTGRES_PASSWORD=essai -p 54399:5432 postgres:17`) ; sans elle, ces tests sont sautés.
"""
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path

from coordination import supabase_web

RACINE = Path(__file__).resolve().parents[1]
MIGRATION = RACINE / 'infra/supabase/migrations/20261123120000_web_site.sql'
ADMIN = os.environ.get('SUPABASE_WEB_TEST_DSN')

PLAN = {
    'genere_le': '2026-11-23T10:00:00+00:00', 'source': 'Essai',
    'pages': [
        {'route': '/', 'titre': 'Accueil', 'gabarit': 'HomePage', 'parent': None, 'silo': None, 'mot_cle': 'traiteur', 'h1': 'Traiteur',
         'title': 'La Belle Table', 'description': 'Plateaux', 'bouton': None, 'ancienne_route': None, 'niveau': 'Accueil', 'porte': 'Jardin',
         'phase': 'Phase 1', 'optionnelle': False, 'publication': 'lancement', 'au_lancement': True,
         'contenu': {'chapo': 'Bienvenue', 'faq': [{'q': 'Livrez-vous ?', 'r': 'Oui.'}]}},
        {'route': '/brunch/', 'titre': 'Brunch', 'gabarit': 'CategoryPage', 'parent': '/', 'silo': 'Brunch', 'mot_cle': None, 'h1': None,
         'title': None, 'description': None, 'bouton': None, 'ancienne_route': '/brunch', 'niveau': 'Page', 'porte': 'Jardin',
         'phase': 'Phase 1', 'optionnelle': True, 'publication': 'plus_tard', 'au_lancement': False},
    ],
    'liens': [{'depart': '/', 'arrivee': '/brunch/', 'ancre': 'Brunch', 'emplacement': 'Menu', 'portee': 'global'},
              {'depart': '*', 'arrivee': '/', 'ancre': None, 'emplacement': 'Pied', 'portee': 'global'}],
    'redirections': [{'ancienne': '/contact-us/', 'nouvelle': '/devis/', 'decide_le': '2026-11-09', 'destination_construite': True}],
    'gabarits': [{'nom': 'HomePage', 'pages': '1', 'blocs': 'Hero · FAQ'}],
    'regles': [{'section': '1. Règles', 'texte': 'Une route = une page.'}, {'section': '1. Règles', 'texte': 'Slash final.'}],
    'produits': [{'id': 'le-duo', 'nom': 'Le Duo', 'prix_ttc': 82.5, 'quantite': '30 pièces', 'convives': '5 à 6',
                  'format': '38 × 28 cm', 'composition': 'Brochettes', 'photo': 'catalogue/photos/duo.png'}],
}


@unittest.skipUnless(ADMIN, 'SUPABASE_WEB_TEST_DSN absent : base PostgreSQL locale jetable requise')
class SchemaWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        cls.base = 'essai_web_' + uuid.uuid4().hex[:8]
        with psycopg.connect(ADMIN, autocommit=True) as cx:
            cx.execute(f'create database {cls.base}')
        cls.admin = psycopg.conninfo.make_conninfo(ADMIN, dbname=cls.base)
        with psycopg.connect(cls.admin, autocommit=True) as cx:
            # Rôles et schéma de l'ERP simulés : la migration ne doit rien y ouvrir.
            cx.execute("do $$ begin if not exists (select from pg_roles where rolname='anon') then create role anon; end if; end $$")
            cx.execute('create schema catalog; create table catalog.products (id bigint primary key, name text)')
            cx.execute(MIGRATION.read_text())
            for role in ('web_lecture', 'web_ecriture'):
                cx.execute(f"alter role {role} password 'essai'")
        cls.ecriture = psycopg.conninfo.make_conninfo(cls.admin, user='web_ecriture', password='essai')
        cls.lecture = psycopg.conninfo.make_conninfo(cls.admin, user='web_lecture', password='essai')

    @classmethod
    def tearDownClass(cls):
        import psycopg
        with psycopg.connect(ADMIN, autocommit=True) as cx:
            cx.execute(f'drop database {cls.base} with (force)')

    def test_aller_retour_identique(self):
        resume = supabase_web.pousser(PLAN, self.ecriture)
        self.assertEqual(resume['pages'], 2)
        self.assertEqual(resume['au_lancement'], 1)
        self.assertEqual(json.dumps(supabase_web.lire(self.lecture), ensure_ascii=False), json.dumps(PLAN, ensure_ascii=False))

    def test_remplacement_complet(self):
        supabase_web.pousser(PLAN, self.ecriture)
        reduit = {**PLAN, 'pages': PLAN['pages'][:1], 'liens': [], 'produits': []}
        supabase_web.pousser(reduit, self.ecriture)
        lu = supabase_web.lire(self.lecture)
        self.assertEqual([p['route'] for p in lu['pages']], ['/'])
        self.assertEqual(lu['liens'], [])
        self.assertEqual(lu['produits'], [])

    def test_lecture_ne_peut_pas_ecrire(self):
        import psycopg
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            supabase_web.pousser(PLAN, self.lecture)

    def test_aucun_droit_sur_l_erp(self):
        import psycopg
        for dsn in (self.lecture, self.ecriture):
            with psycopg.connect(dsn) as cx, self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cx.execute('select * from catalog.products')

    def test_api_publique_ne_voit_rien(self):
        import psycopg
        with psycopg.connect(self.admin) as cx:
            droits = cx.execute("select has_schema_privilege('anon', 'web', 'usage')").fetchone()[0]
        self.assertFalse(droits)

    def test_echec_au_milieu_ne_change_rien(self):
        supabase_web.pousser(PLAN, self.ecriture)
        casse = {**PLAN, 'pages': [{**PLAN['pages'][0], 'publication': 'inconnue'}]}
        import psycopg
        with self.assertRaises(psycopg.errors.CheckViolation):
            supabase_web.pousser(casse, self.ecriture)
        self.assertEqual(len(supabase_web.lire(self.lecture)['pages']), 2)


class Adresse(unittest.TestCase):
    def test_lue_dans_le_fichier(self):
        with tempfile.NamedTemporaryFile('w', suffix='.env', delete=False) as f:
            f.write('SUPABASE_URL=https://x.supabase.co\nSUPABASE_WEB_ECRITURE_URL=postgresql://w:p@h/db\n')
        self.assertEqual(supabase_web.adresse(env=f.name), 'postgresql://w:p@h/db')
        with self.assertRaises(KeyError):
            supabase_web.adresse('SUPABASE_WEB_LECTURE_URL', env=f.name)
        os.unlink(f.name)


if __name__ == '__main__':
    unittest.main()
