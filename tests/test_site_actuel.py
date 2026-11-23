from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau, google_seo as g, outils_seo as o, site_actuel as s

AUDIT = [
    {'url': 'https://labelle-table.com/', 'route': '/', 'titre': 'Accueil', 'statut_http': '200', 'problemes': ['Duplicate title tag (1)'], 'dans_le_plan': True},
    {'url': 'https://www.labelle-table.com/', 'route': '/', 'titre': 'Accueil', 'statut_http': '200', 'problemes': ['Low word count (1)'], 'dans_le_plan': True},
    {'url': 'https://www.labelle-table.com/gallery', 'route': '/gallery/', 'titre': 'GALERIE', 'statut_http': '200', 'problemes': [], 'dans_le_plan': False},
    {'url': 'https://www.labelle-table.com/gallery.html', 'route': '/gallery.html/', 'titre': '', 'statut_http': '308', 'problemes': [], 'dans_le_plan': False},
    {'url': 'https://www.labelle-table.com/robots.txt', 'route': '/robots.txt/', 'titre': '', 'statut_http': '200', 'problemes': [], 'dans_le_plan': False},
]


class SiteActuelTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.base = Path(tmp.name) / 'cerveau.sqlite'
        with g._db(self.base) as db:
            db.execute('CREATE TABLE ref_page(route TEXT PRIMARY KEY, statut TEXT, titre TEXT, mot_cle TEXT)')
            db.executemany('INSERT INTO ref_page VALUES(?,?,?,?)', [('/', 'a_construire', 'Accueil', None), ('/galerie/', 'a_construire', 'Galerie', None)])
            db.execute('CREATE TABLE ref_redirection(ancienne TEXT PRIMARY KEY, nouvelle TEXT NOT NULL, decide_le TEXT NOT NULL)')
            db.execute("INSERT INTO ref_redirection VALUES('/gallery/', '/galerie/', '2026-11-04')")
            lignes = [('2026-11-01', 'la belle table', 'https://www.labelle-table.com/', '/', 3, 100, 8.0),
                      ('2026-11-01', 'la belle table', 'https://www.labelle-table.com/gallery', '/gallery/', 0, 60, 9.0),
                      ('2026-11-01', 'traiteur cap d ail', 'https://www.labelle-table.com/', '/', 0, 20, 45.0),
                      ('2026-11-01', 'catering', 'https://www.labelle-table.com/en/faq', '/en/faq/', 0, 14, 11.0)]
            db.executemany('INSERT INTO gsc_ligne(date, requete, page, route, clics, impressions, ctr, position, recupere_le) VALUES(?,?,?,?,?,?,0,?,?)',
                           [(*l[:6], l[6], 'x') for l in lignes])
            db.execute("INSERT INTO gsc_total VALUES('2026-11-01', 3, 194, 0.01, 12.0, 'x')")
            db.execute("INSERT INTO gsc_sitemap VALUES('https://www.labelle-table.com/sitemap.xml', 0, 0, 1, 0, '2026-11-08T05:57:27Z', 'x')")
        garde = patch.object(o, 'audit_site', return_value=AUDIT);garde.start();self.addCleanup(garde.stop)

    def test_redirections_completees_par_search_console(self):
        r = {x['route_actuelle']: x for x in o.redirections_a_prevoir(self.base)}
        self.assertEqual(r['/gallery/']['destination'], '/galerie/');self.assertEqual(r['/gallery/']['vue_par'], ['audit', 'search_console'])
        self.assertEqual((r['/en/faq/']['vue_par'], r['/en/faq/']['destination'], r['/en/faq/']['impressions']), (['search_console'], None, 14))
        self.assertNotIn('/', r);self.assertNotIn('/robots.txt/', r)

    def test_rapport_et_constats(self):
        r = s.rapport(self.base)
        self.assertEqual([p['route'] for p in r['contenu']], ['/', '/gallery/'])
        self.assertEqual(r['pages'][0]['problemes'], ['peu de texte', 'title en double'])
        gsc = r['search_console']
        self.assertEqual([q['requete'] for q in gsc['marque']], ['la belle table']);self.assertEqual(gsc['sans_marque'][0]['requete'], 'traiteur cap d ail')
        titres = [c['titre'] for c in r['constats']]
        for attendu in ['Le site répond avec et sans « www »', 'Sitemap en erreur', 'Redirections à décider', 'Mal placé sur son propre nom']:
            self.assertIn(attendu, titres)
        self.assertIn('/en/faq/', next(c for c in r['constats'] if c['titre'] == 'Redirections à décider')['detail'])

    def test_sans_search_console(self):
        vide = Path(self.base.parent) / 'vide.sqlite'
        with g._db(vide) as db:
            db.execute('CREATE TABLE ref_page(route TEXT PRIMARY KEY, statut TEXT, titre TEXT, mot_cle TEXT)')
            db.execute('CREATE TABLE ref_redirection(ancienne TEXT PRIMARY KEY, nouvelle TEXT NOT NULL, decide_le TEXT NOT NULL)')
        r = s.rapport(vide)
        self.assertNotIn('totaux', r['search_console']);self.assertIn('Redirections à décider', [c['titre'] for c in r['constats']])

    def test_onglet(self):
        from fastapi.testclient import TestClient
        from coordination import missions as m, portal as p
        from tests.test_front import CFG, SNAP
        for garde in [patch.object(m, 'config', return_value=CFG), patch.object(m, 'maintenance', return_value=False), patch.object(p, 'snapshot', return_value=SNAP),
                      patch.object(cerveau, 'BASE', self.base)]:
            garde.start();self.addCleanup(garde.stop)
        client = TestClient(m.app, base_url='http://127.0.0.1:8012');client.get('/')
        # La page « Ancien site » est devenue « Bascule » le 23 novembre 2026 (tests/test_bascule.py) ; son adresse y mène.
        self.assertEqual(client.get('/site/ancien-site', follow_redirects=False).headers['location'], '/site/bascule')


if __name__ == '__main__':
    unittest.main()
