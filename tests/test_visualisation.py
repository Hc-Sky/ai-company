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

    def test_tsne_separe_les_groupes(self):
        import numpy
        rng = numpy.random.default_rng(1)
        a = rng.normal(0, 0.05, (30, 20)) + numpy.eye(20)[0];b = rng.normal(0, 0.05, (30, 20)) + numpy.eye(20)[1]
        y = v.tsne(numpy.vstack([a, b]), perplexite=8, iterations=400)
        # t-SNE étale chaque groupe : le bon critère est le voisinage, pas la distance au centre.
        distances = numpy.linalg.norm(y[:, None] - y[None, :], axis=2);numpy.fill_diagonal(distances, numpy.inf)
        voisin = distances.argmin(axis=1);groupe = numpy.arange(60) // 30
        self.assertGreaterEqual((groupe[voisin] == groupe).mean(), 0.95)  # méthode stochastique : 98 % mesuré

    def test_arborescence(self):
        a = v.arbre(self.base)['donnees']
        noeuds = {n['url']: n for n in a['noeuds']}
        self.assertNotIn('/buffets/', noeuds)  # la vision n'entre pas dans l'arborescence du site à construire
        self.assertEqual(noeuds['/plateaux-aperitifs/plateau-apero/']['statut'], 'conditionnel')
        self.assertEqual(noeuds['/plateaux-aperitifs/']['parent'], noeuds['/']['id'])
        self.assertEqual(noeuds['/cgv/']['parent'], noeuds['/']['id'])  # une seule page pratique : pas de regroupement

    def test_regroupement_hors_silo(self):
        n = lambda i, genre, parent='p0', groupe=None: {'id': i, 'titre': i, 'parent': parent, 'groupe': groupe, 'genre': genre}
        noeuds = [n('p0', 'accueil', None), n('p1', 'mere', groupe='plateaux'), n('p2', 'page'), n('p3', 'page'), n('p4', 'article'), n('p5', 'article'), n('p6', 'page', 'p1')]
        v._regrouper_hors_silo(noeuds)
        par = {x['id']: x['parent'] for x in noeuds}
        self.assertEqual((par['p1'], par['p2'], par['p4'], par['p6']), ('p0', 'g-pratiques', 'g-guides', 'p1'))
        self.assertEqual({x['genre'] for x in noeuds if x['id'].startswith('g-')}, {'groupe'})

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
