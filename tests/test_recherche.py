import unittest
from unittest.mock import patch

from coordination import cerveau, recherche as r
from tests.test_referentiel import ConstructionTests


class OutilsTests(unittest.TestCase):
    def test_normalisation_francaise(self):
        self.assertEqual(r.normaliser('Planches apéritives'), r.normaliser('planche aperitive'))
        self.assertEqual(r.normaliser('Fromages'), r.normaliser('fromage'))

    def test_fusion_rrf(self):
        self.assertEqual(r.fusionner(['a', 'b', 'c'], ['c', 'a']), ['a', 'c', 'b'])
        self.assertEqual(r.fusionner(['x'], []), ['x'])


class FichesTests(ConstructionTests):
    def setUp(self):
        super().setUp()
        patcher = patch.object(cerveau, 'BASE', self.base);patcher.start();self.addCleanup(patcher.stop)
        self.fiches = r.construire_fiches(self.base)

    def test_fiches_et_plein_texte(self):
        self.assertEqual(self.fiches['genres']['page'], 6);self.assertEqual(self.fiches['genres']['regle'], 2);self.assertIn('gabarit', self.fiches['genres'])
        texte = self.db.execute("SELECT texte FROM ref_fiche WHERE id='page:/plateaux-aperitifs/'").fetchone()[0]
        self.assertIn('Mot-clé principal : plateau apéritif', texte);self.assertIn('Plateau Apéro (H2)', texte)
        resultat = r.rechercher('plateaux apéritifs', chemin=self.base)
        self.assertEqual(resultat['methode'], 'plein texte');self.assertEqual(resultat['resultats'][0]['id'], 'page:/plateaux-aperitifs/')
        self.assertEqual(r.rechercher('ancre', genre='regle', chemin=self.base)['resultats'][0]['genre'], 'regle')
        self.assertEqual(r.rechercher('?!', chemin=self.base)['resultats'], [])

    def test_meme_fiches_meme_empreinte(self):
        self.assertEqual(r.construire_fiches(self.base)['empreinte'], self.fiches['empreinte'])


if __name__ == '__main__':
    unittest.main()
