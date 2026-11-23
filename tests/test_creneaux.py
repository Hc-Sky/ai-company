"""« Travailler maintenant » : l'agence fait le travail de nuit en journée jusqu'à une heure donnée (Mac éteint la nuit)."""
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from coordination import creneaux as c


class TravaillerMaintenant(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        p = patch.object(c, 'FORCE', Path(d.name) / 'force.json');p.start();self.addCleanup(p.stop)
        self.midi = datetime(2026, 11, 24, 12, 0, tzinfo=c.PARIS)

    def test_journee_normale(self):
        self.assertEqual(c.autorises(self.midi), ('jour',))

    def test_travail_force_jusqu_a_l_heure_donnee(self):
        c.travailler_maintenant(self.midi + timedelta(hours=2))
        self.assertEqual(c.autorises(self.midi), c.CRENEAUX)
        self.assertEqual(c.autorises(self.midi + timedelta(hours=1, minutes=55)), ('jour',))  # trop près de la fin
        self.assertEqual(c.autorises(self.midi + timedelta(hours=3)), ('jour',))  # passé : retour à la normale
        c.travailler_maintenant(None)
        self.assertEqual(c.autorises(self.midi), ('jour',))


if __name__ == '__main__':
    unittest.main()
