from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau, outils_seo, plan_site

PAGES = [  # route, titre, gabarit, parent, silo, statut, optionnelle, mot_cle, volume, niveau, porte, phase, h1, bouton
    ('/', 'Accueil', 'HomePage', None, None, 'a_construire', 0, None, None, 'Accueil', None, None, 'La table, composée', 'Prendre rendez-vous'),
    ('/plateaux-aperitifs/', 'Plateaux', 'PillarPage', '/', 'plateaux', 'a_construire', 0, 'plateau apéritif', 880, 'Pilier', 'À terre', 'Phase 1', 'Plateaux apéritifs', 'Commander'),
    ('/plateaux-aperitifs/planches-apero/', 'Planches apéro', 'CategoryPage', '/plateaux-aperitifs/', 'plateaux', 'a_construire', 0, 'planche apero', 590, 'Catégorie', 'À terre', 'Phase 1', 'Planche apéro', 'Commander'),
    ('/plateaux-aperitifs/planches-apero/xl/', 'XL', 'ContentPage', '/plateaux-aperitifs/planches-apero/', 'plateaux', 'a_construire', 0, 'planche apero xl', 30, None, None, None, None, None),
    ('/plateaux-aperitifs/vision/', 'Vision', 'ContentPage', '/plateaux-aperitifs/', 'plateaux', 'vision', 0, 'x', 10, 'Sous-page', 'À terre', 'Phase 2', None, None),
    ('/en/yacht-provisioning/', 'Yacht', 'PillarPage', '/', 'yachting', 'a_construire', 0, 'yacht provisioning', 90, 'Pilier', 'À bord', 'Phase 1', 'Yacht provisioning', 'Book'),
    ('/en/yacht-provisioning/boat/', 'Boat', 'ContentPage', '/en/yacht-provisioning/', 'yachting', 'a_construire', 0, 'boat catering', 20, None, None, None, None, None),
    ('/galerie/', 'Galerie', 'GalleryPage', '/', None, 'a_construire', 0, None, None, 'Pilier', 'Support', 'Phase 1', 'Nos réalisations', None),
    ('/plateaux-aperitifs/option/', 'Option', 'LightPage', '/plateaux-aperitifs/', 'plateaux', 'a_construire', 1, 'plateau option', 10, None, None, None, None, None),
]


class PlanSiteTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.base = Path(tmp.name) / 'cerveau.sqlite'
        with cerveau.connecter(self.base) as db:
            db.execute('CREATE TABLE ref_page(route TEXT PRIMARY KEY, titre TEXT, type TEXT, gabarit TEXT, parent TEXT, silo TEXT, statut TEXT NOT NULL, optionnelle INTEGER NOT NULL DEFAULT 0, '
                       'mot_cle TEXT, volume INTEGER, kd REAL, niveau TEXT, porte TEXT, phase TEXT, h1 TEXT, bouton TEXT, ancienne_route TEXT, provenance TEXT NOT NULL)')
            db.executemany("INSERT INTO ref_page(route, titre, gabarit, parent, silo, statut, optionnelle, mot_cle, volume, niveau, porte, phase, h1, bouton, provenance) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,'t')", PAGES)
            db.execute("ALTER TABLE ref_page ADD COLUMN title TEXT");db.execute("ALTER TABLE ref_page ADD COLUMN description TEXT");db.execute("ALTER TABLE ref_page ADD COLUMN publication TEXT")
            db.execute("UPDATE ref_page SET title='Planche apéro | La Belle Table', publication='lancement' WHERE route='/plateaux-aperitifs/planches-apero/'")
            db.execute("UPDATE ref_page SET publication='plus_tard' WHERE route='/galerie/'")
            db.execute('CREATE TABLE ref_lien(depart TEXT NOT NULL, arrivee TEXT NOT NULL, ancre TEXT, emplacement TEXT, portee TEXT NOT NULL, source TEXT NOT NULL, provenance TEXT NOT NULL)')
            db.executemany("INSERT INTO ref_lien VALUES(?,?,?,?,?,?,'t')", [
                ('*', '/plateaux-aperitifs/', 'Plateaux', 'En-tête', 'global', 'architecture'),
                ('/plateaux-aperitifs/', '/plateaux-aperitifs/planches-apero/', 'Planches apéro', 'Bloc « Catégories »', 'contenu', 'architecture'),
                ('/plateaux-aperitifs/', '/plateaux-aperitifs/vision/', 'Vision', 'Bloc', 'contenu', 'architecture'),
                ('/plateaux-aperitifs/', '/galerie/', 'Galerie', 'Bloc', 'contenu', 'classeur')])
            db.execute('CREATE TABLE ref_gabarit(nom TEXT PRIMARY KEY, pages TEXT, blocs TEXT NOT NULL, provenance TEXT NOT NULL)')
            db.execute("INSERT INTO ref_gabarit VALUES('CategoryPage', '12', 'Fil d’Ariane · Hero court', 't')")
            db.execute('CREATE TABLE ref_regle(id INTEGER PRIMARY KEY, section TEXT NOT NULL, texte TEXT NOT NULL, provenance TEXT NOT NULL)')
            db.execute("INSERT INTO ref_regle(section, texte, provenance) VALUES('1. Règles générales', 'Une route = une page statique', 't')")
            db.execute('CREATE TABLE ref_redirection(ancienne TEXT PRIMARY KEY, nouvelle TEXT NOT NULL, decide_le TEXT NOT NULL)')
            db.executemany('INSERT INTO ref_redirection VALUES(?,?,?)', [('/gallery/', '/galerie/', '2026-11-04'), ('/contact-us/', '/contact/', '2026-11-04')])
        audit = [{'url': f'https://www.labelle-table.com{r}', 'route': r, 'titre': '', 'statut_http': '200', 'problemes': [], 'dans_le_plan': False} for r in ('/gallery/', '/contact-us/', '/blog/')]
        garde = patch.object(outils_seo, 'audit_site', return_value=audit);garde.start();self.addCleanup(garde.stop)

    def test_export(self):
        plan = plan_site.export(self.base)
        pages = {p['route']: p for p in plan['pages']}
        self.assertNotIn('/plateaux-aperitifs/vision/', pages)
        xl = pages['/plateaux-aperitifs/planches-apero/xl/']
        self.assertEqual((xl['porte'], xl['phase'], xl['niveau']), ('À terre', 'Phase 1', 'Page'))
        self.assertEqual(pages['/en/yacht-provisioning/boat/']['porte'], 'À bord');self.assertEqual(pages['/']['porte'], 'Support')
        self.assertNotIn('volume', xl)
        self.assertEqual([(l['depart'], l['arrivee']) for l in plan['liens']], [('/plateaux-aperitifs/', '/plateaux-aperitifs/planches-apero/'), ('*', '/plateaux-aperitifs/')])
        r = {x['ancienne']: x for x in plan['redirections']}
        self.assertEqual((r['/gallery/']['nouvelle'], r['/gallery/']['destination_construite']), ('/galerie/', True))
        self.assertIs(r['/contact-us/']['destination_construite'], False);self.assertIsNone(r['/blog/']['nouvelle'])
        self.assertEqual((pages['/plateaux-aperitifs/planches-apero/']['title'], pages['/plateaux-aperitifs/planches-apero/']['publication']), ('Planche apéro | La Belle Table', 'lancement'))
        self.assertEqual((pages['/galerie/']['publication'], pages['/galerie/']['au_lancement']), ('plus_tard', False))
        self.assertEqual((xl['publication'], xl['au_lancement'], xl['title'], xl['description']), ('lancement', True, None, None))
        resume = plan_site.resume(plan)
        self.assertEqual(resume['par_porte'], {'Support': {'Phase 1': 2}, 'À terre': {'Phase 1': 4}, 'À bord': {'Phase 1': 2}})
        self.assertEqual((resume['redirections_a_decider'], resume['redirections_sans_page'], resume['sans_h1']), (['/blog/'], ['/contact-us/ → /contact/'], 3))
        self.assertEqual((resume['au_lancement'], resume['sans_title'], resume['sans_description']), (6, 5, 6))


if __name__ == '__main__':
    unittest.main()
