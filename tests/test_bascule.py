"""Bascule : points calculés (redirections, textes, pages juridiques) sur un cerveau d'essai, sans réseau."""
import unittest
from unittest.mock import patch

from coordination import bascule, site_pilotage as s
from tests.test_site_pilotage import SitePilotageTests


class Bascule(unittest.TestCase):
    setUp = SitePilotageTests.setUp

    def test_points_calcules_sans_reseau(self):
        with patch.object(s, 'derniere_mise_en_ligne', return_value={'ok': True}):
            e = bascule.etat(self.base)
        points = {p['cle']: p for p in e['avant']}
        self.assertEqual(points['verification']['etat'], 'ok')
        self.assertIn(points['devis']['etat'], ('inconnu', 'attente'))  # aucun appel réseau sur un cerveau d'essai
        self.assertFalse(e['bascule_faite'])
        self.assertEqual(e['restants'], sum(p['etat'] != 'ok' for p in e['avant']))
        self.assertTrue(all(r['ok'] is None for r in e['redirections']))  # vérifiées seulement après la bascule

    def test_redirections_en_ligne(self):
        reponses = {'https://www.labelle-table.com/gallery/': (301, {'Location': 'https://www.labelle-table.com/galerie/'}, b''),
                    'https://www.labelle-table.com/contact-us/': (200, {}, b'')}
        with patch.object(bascule, '_lire', side_effect=lambda url, methode='GET': reponses.get(url)):
            r = bascule.redirections_en_ligne([{'ancienne': '/gallery/', 'nouvelle': '/galerie/'}, {'ancienne': '/contact-us/', 'nouvelle': '/devis/'}])
        self.assertEqual([x['ok'] for x in r], [True, False])


if __name__ == '__main__':
    unittest.main()
