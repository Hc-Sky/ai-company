from datetime import date
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from coordination import couts


class CoutsTests(unittest.TestCase):
    """Estimation de ce que coûterait le travail des agents via l'API, depuis l'usage mesuré de chaque passage."""

    def test_cout_d_un_passage(self):
        self.assertAlmostEqual(couts.cout({'input_tokens': 250_000, 'output_tokens': 0}), 0.5)
        self.assertAlmostEqual(couts.cout({'inputTokens': 200_000, 'cachedInputTokens': 200_000, 'outputTokens': 100_000}), 0.02 + 1.0)
        self.assertAlmostEqual(couts.cout({'input_tokens': 300_000, 'cached_input_tokens': 100_000, 'output_tokens': 0}), (200_000 * 4 + 100_000 * 0.2) / 1e6)  # au-delà de 272k
        self.assertEqual(couts.cout(None), 0)

    def test_resume_et_projections(self):
        with TemporaryDirectory() as d:
            d = Path(d);base = d / 'cerveau.sqlite';prive = d / 'etapes'
            with sqlite3.connect(base) as db:
                db.executescript('''CREATE TABLE agence_etape(id TEXT, semaine TEXT, debut TEXT); CREATE TABLE agence_cycle(semaine TEXT, statut TEXT);
                    CREATE TABLE nina_echange(usage TEXT, debut TEXT); CREATE TABLE redaction_lot(usage TEXT, debut TEXT); CREATE TABLE contenu_lot(usage TEXT, debut TEXT);''')
                db.execute("INSERT INTO agence_etape VALUES('e1','2026-11-16','2026-11-10T15:00:00+00:00')")
                db.execute("INSERT INTO agence_cycle VALUES('2026-11-16','planifie')")
                db.execute("INSERT INTO nina_echange VALUES(?, '2026-11-12T10:00:00+00:00')", (json.dumps({'input_tokens': 250_000, 'output_tokens': 0}),))
            (prive / 'e1').mkdir(parents=True)
            (prive / 'e1' / 'etat.json').write_text(json.dumps({'steps': {'AGENCE_ANALYSE': {'usage': {'inputTokens': 250_000, 'cachedInputTokens': 0, 'outputTokens': 100_000}}}}))
            r = couts.resume(base, date(2026, 11, 17), prive=prive)
            self.assertAlmostEqual(r['total']['cout'], 2.0);self.assertEqual(r['total']['appels'], 2)
            self.assertAlmostEqual(r['par_semaine'][-2]['cout'], 2.0)  # semaine du 9 novembre
            self.assertAlmostEqual(r['projection']['semaine'], 0.5)  # 4 semaines complètes : 2 $ / 4
            self.assertEqual([s['source'] for s in r['par_source']], ['Agence SEO (cycle de la semaine)', 'Questions à Nina'])
            self.assertAlmostEqual(r['cycle']['cout'], 1.5);self.assertAlmostEqual(r['cycle']['annee'], 78.0)

    def test_tarif_source_et_date(self):
        self.assertEqual(couts.TARIFS['modele'], 'gpt-6.1-sol')
        self.assertTrue(couts.TARIFS['source'] and couts.TARIFS['releve_le'])


if __name__ == '__main__':
    unittest.main()
