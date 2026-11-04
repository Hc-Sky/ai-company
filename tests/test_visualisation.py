import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau, obsidian, recherche, visualisation as v
from tests.test_referentiel import ConstructionTests


class VisualisationTests(ConstructionTests):
    def setUp(self):
        super().setUp()
        patcher = patch.object(cerveau, 'BASE', self.base);patcher.start();self.addCleanup(patcher.stop)
        recherche.construire_fiches(self.base)

    def test_graphe(self):
        g = v.graphe(self.base)
        pages = {n['id']: n for n in g['noeuds'] if n['genre'] == 'page'}
        self.assertEqual(pages['/plateaux-aperitifs/']['couleur'], 0);self.assertIsNone(pages['/buffets/']['couleur'])  # vision en gris
        self.assertIn({'source': '/plateaux-aperitifs/', 'target': '/', 'genre': 'parent'}, g['liens'])
        self.assertTrue(any(n['genre'] == 'mot_cle' for n in g['noeuds']));self.assertEqual([s['id'] for s in g['legende']], ['plateaux'])

    def test_controles_et_carre(self):
        etats = {c['nom']: c for c in v.controles(self.base)}
        self.assertEqual(etats['Lignes perdues à l’import']['etat'], 'ok')
        self.assertEqual(etats['Fiches indexées en vecteurs']['etat'], 'attention')  # aucun index construit dans ce jeu
        self.assertFalse(v.carre(self.base))

    def test_cohesion_sans_nom_de_silo(self):
        textes = []

        def faux(modele, liste, role='document'):
            textes.extend(liste)
            return [[1.0, 0.0] if 'apér' in t.lower() or 'apero' in t.lower() else [0.0, 1.0] for t in liste]
        with patch.object(recherche, 'plonger', faux):
            hors = v.cohesion_silos('bge-m3', {}, {'plateaux': 'Plateaux et apéritifs'}, self.base)
        self.assertTrue(textes);self.assertFalse(any('silo' in t.lower() for t in textes))  # le nom du silo n'entre pas dans le vecteur
        self.assertIsInstance(hors, list)

    def test_export_obsidian(self):
        with TemporaryDirectory() as tmp:
            coffre = Path(tmp) / 'coffre';coffre.mkdir();(coffre / 'Mes notes.md').write_text('à garder')
            bilan = obsidian.exporter(coffre, self.base)
            note = next((coffre / 'Pages').rglob('Plateaux et apéritifs.md')).read_text()
            self.assertIn('route: "/plateaux-aperitifs/"', note);self.assertIn('[[MC - plateau apéritif]]', note);self.assertIn('[[Silo - Plateaux et apéritifs]]', note)
            self.assertIn('colorGroups', (coffre / '.obsidian/graph.json').read_text())
            obsidian.exporter(coffre, self.base)  # réexport : remplace ses notes, garde celles de l'utilisateur
            self.assertEqual((coffre / 'Mes notes.md').read_text(), 'à garder');self.assertGreater(bilan['notes'], 6)
            self.assertEqual(len(json.loads((coffre / obsidian.MANIFESTE).read_text())), bilan['notes'] + 1)


if __name__ == '__main__':
    unittest.main()
