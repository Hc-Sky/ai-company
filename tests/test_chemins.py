"""Dossiers de La Belle Table hors du projet : emplacement par défaut, déplacement par ATELIER_LBT, format des sauvegardes."""
import importlib
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from coordination import chemins


class Chemins(unittest.TestCase):
    def tearDown(self):
        importlib.reload(chemins)  # les autres tests retrouvent le réglage de la machine

    def test_defaut_sous_travail(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('ATELIER_LBT', None);importlib.reload(chemins)
            self.assertEqual(chemins.LBT, Path.home() / 'Documents/Travail/La Belle Table')
            self.assertEqual(chemins.SITE.name, 'la-belle-table-site');self.assertEqual(chemins.DONNEES.parent, chemins.LBT)
            self.assertEqual(chemins.relatif_maison(chemins.OBSIDIAN), 'Documents/Travail/La Belle Table/LBT-cerveau-obsidian')

    def test_deplacement_par_variable(self):
        with patch.dict(os.environ, {'ATELIER_LBT': '/srv/lbt'}):
            importlib.reload(chemins)
            self.assertEqual(chemins.SITE, Path('/srv/lbt/la-belle-table-site'))
            self.assertEqual(chemins.relatif_maison(chemins.DONNEES), 'srv/lbt/LBT-donnees')  # hors du dossier personnel


if __name__ == '__main__':
    unittest.main()
