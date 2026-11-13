import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau as c, outils_seo, plan_site, referentiel as r, site_pilotage as s
from tests.test_referentiel import ARCHI, CATALOGUE, COMMISSIONS, HAUT, LIENS, MD, MOTS, PAGES, classeur


class SitePilotageTests(unittest.TestCase):
    """Back-office du site : chaque action est une décision du cerveau, appliquée par la reconstruction et exportée au plan."""

    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        (src / 'catalogue').mkdir();(src / 'catalogue' / r.CATALOGUE).write_bytes(classeur({'Catalogue': CATALOGUE, 'Commissions': COMMISSIONS}))
        for p in (patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d), patch.object(plan_site, 'SORTIE', d / 'site/seo/plan.json'),
                  patch.object(outils_seo, 'redirections_a_prevoir', return_value=[]), patch.object(s, 'JOURNAL', d / 'journal.json')):
            p.start();self.addCleanup(p.stop)
        self.base = d / 'cerveau.sqlite';c.importer_dossier(src, self.base);r.construire(self.base);self.plan = d / 'site/seo/plan.json'

    def routes_publiees(self):
        return {p['route'] for p in json.loads(self.plan.read_text())['pages'] if p['au_lancement']}

    def etat(self, route):
        return next(p['etat'] for p in s.pages(self.base) if p['route'] == route)

    def test_retirer_puis_publier(self):
        route = '/plateaux-aperitifs/planche-charcuterie-apero/'
        self.assertEqual(self.etat(route), 'en_ligne')
        s.retirer(route, self.base);self.assertEqual(self.etat(route), 'retiree');self.assertNotIn(route, self.routes_publiees())
        s.publier(route, self.base);self.assertEqual(self.etat(route), 'en_ligne');self.assertIn(route, self.routes_publiees())
        with self.assertRaises(ValueError):
            s.retirer('/', self.base)

    def test_modifier_une_page(self):
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'titre': 'Nos plateaux', 'h1': 'Plateaux apéritifs livrés', 'title': '', 'description': 'Une description.',
                                   'chapo': 'Un chapô.', 'bloc': ['Bien choisir'], 'texte': ['Un texte.'], 'faq': 'Q : Une question ?\nR : Une réponse.'}, self.base)
        p = s.page(route, self.base)
        self.assertEqual((p['titre'], p['h1'], p['description'], p['chapo']), ('Nos plateaux', 'Plateaux apéritifs livrés', 'Une description.', 'Un chapô.'))
        self.assertEqual(p['textes'][0], {'titre': 'Bien choisir', 'texte': 'Un texte.'});self.assertIn('Q : Une question ?', p['faq'])
        exporte = next(x for x in json.loads(self.plan.read_text())['pages'] if x['route'] == route)
        self.assertEqual(exporte['contenu']['faq'], [{'question': 'Une question ?', 'reponse': 'Une réponse.'}])
        # Un champ vidé n'efface pas la décision existante.
        s.enregistrer_page(route, {'h1': '', 'bloc': ['Bien choisir'], 'texte': ['Un texte.'], 'chapo': 'Un chapô.', 'faq': p['faq']}, self.base)
        self.assertEqual(s.page(route, self.base)['h1'], 'Plateaux apéritifs livrés')

    def test_plateau_corrige_puis_retire(self):
        s.enregistrer_produit('le-jardin-a-partager', {'nom': 'Le Jardin', 'prix_ttc': '66,50', 'en_ligne': 'oui'}, self.base)
        jardin = next(p for p in json.loads(self.plan.read_text())['produits'] if p['id'] == 'le-jardin-a-partager')
        self.assertEqual((jardin['nom'], jardin['prix_ttc']), ('Le Jardin', 66.5))
        with self.assertRaises(ValueError):
            s.enregistrer_produit('le-jardin-a-partager', {'prix_ttc': 'cher', 'en_ligne': 'oui'}, self.base)
        s.enregistrer_produit('le-jardin-a-partager', {'en_ligne': ''}, self.base)
        self.assertNotIn('le-jardin-a-partager', [p['id'] for p in json.loads(self.plan.read_text())['produits']])
        retire = next(p for p in s.produits(self.base) if p['id'] == 'le-jardin-a-partager')
        self.assertFalse(retire['en_ligne']);self.assertEqual(retire['nom'], 'Le Jardin')
        s.enregistrer_produit('le-jardin-a-partager', {'en_ligne': 'oui'}, self.base)
        self.assertIn('le-jardin-a-partager', [p['id'] for p in json.loads(self.plan.read_text())['produits']])

    def test_publier_une_page_optionnelle(self):
        route = '/plateaux-aperitifs/plateau-apero/'  # optionnelle dans l'architecture d'essai
        s.reconstruire(self.base);self.assertEqual(self.etat(route), 'en_attente');self.assertNotIn(route, self.routes_publiees())
        s.publier(route, self.base);self.assertIn(route, self.routes_publiees())

    def test_rouvrir_une_page_fusionnee(self):
        route = '/plateaux-aperitifs/planche-charcuterie-apero/'
        r.decider('fusion', route, {'dans': '/plateaux-aperitifs/'}, chemin=self.base);s.reconstruire(self.base)
        self.assertEqual(self.etat(route), 'fusionnee')
        s.rouvrir(route, self.base);self.assertEqual(self.etat(route), 'en_ligne')
        with self.assertRaises(ValueError):
            s.rouvrir(route, self.base)

    def test_mise_en_ligne_rend_le_resultat_de_la_recette(self):
        class Fini:
            returncode, stdout, stderr = 0, 'Recette SEO : 3 pages publiées\nAucune erreur.\n', ''
        with patch('coordination.recherche.construire_fiches'):
            res = s.mettre_en_ligne(self.base, executer=lambda *a, **k: Fini())
        self.assertTrue(res['ok']);self.assertIn('Aucune erreur.', res['resume']);self.assertEqual(s.derniere_mise_en_ligne()['ok'], True)


if __name__ == '__main__':
    unittest.main()
