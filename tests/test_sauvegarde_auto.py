import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

spec = importlib.util.spec_from_file_location('sauvegarde_auto', Path(__file__).resolve().parents[1] / 'ops/sauvegarde-auto.py')
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)


def paquet(base, horodatage, complet=True):
    d = base / f'lab-{horodatage}-restore-abc'
    d.mkdir()
    if complet:
        (d / 'snapshot.tar.enc').write_bytes(b'x')
    return d


class RotationTests(unittest.TestCase):
    def test_trois_derniers_et_un_par_mois(self):
        with TemporaryDirectory() as t:
            base = Path(t)
            noms = ['20260801T010000Z', '20260915T010000Z', '20260920T010000Z', '20261001T010000Z', '20261020T010000Z',
                    '20261101T010000Z', '20261103T010000Z', '20261105T010000Z', '20261107T010000Z']
            for n in noms:
                paquet(base, n)
            autre = base / 'rag-20261021-115046';autre.mkdir()  # pas un paquet complet : jamais touché
            sa.tourner(base, essai=False)
            restants = sorted(d.name[4:20] for d in base.iterdir() if d.name.startswith('lab-'))
            # 3 derniers (nov.), plus le dernier d'octobre et de septembre ; août (4e mois) et le reste partent.
            self.assertEqual(restants, ['20260920T010000Z', '20261020T010000Z', '20261103T010000Z', '20261105T010000Z', '20261107T010000Z'])
            self.assertTrue(autre.is_dir())

    def test_essai_ne_retire_rien_et_paquet_incomplet_ignore(self):
        with TemporaryDirectory() as t:
            base = Path(t)
            for n in ['20261101T010000Z', '20261102T010000Z', '20261103T010000Z', '20261104T010000Z']:
                paquet(base, n)
            incomplet = paquet(base, '20261105T010000Z', complet=False)  # copie interrompue : pas compté, pas retiré
            sa.tourner(base, essai=True)
            self.assertEqual(len(list(base.iterdir())), 5)
            self.assertEqual(sa.paquets(base)[0][0].name[4:20], '20261104T010000Z')
            sa.tourner(base, essai=False)
            self.assertEqual(len(sa.paquets(base)), 3)
            self.assertTrue(incomplet.is_dir())


if __name__ == '__main__':
    unittest.main()
