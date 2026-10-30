import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('correction',Path(__file__).resolve().parents[1]/'ops/tester-correction-reelle.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)


@unittest.skipUnless((c.SOURCE/'plan-cmo.md').exists(),'Données privées du laboratoire absentes')
class DefectFixtureTests(unittest.TestCase):
    def test_only_one_defect_is_added_and_source_text_is_retained(self):
        text='## Brouillon 1\nTexte sourcé.\n## Brouillon 2\nSuite.\n## Brouillon 3\nFin.\n'
        damaged=c.inject_defect(text)
        self.assertEqual(damaged.count(c.DEFECT),1)
        self.assertEqual(damaged.replace('\n'+c.DEFECT+'\n',''),text)
        self.assertEqual(sum(x.startswith('## Brouillon ') for x in damaged.splitlines()),3)

    def test_unexpected_input_cannot_be_injected_twice(self):
        for text in ['Texte sans structure','## Brouillon 1\n'+c.DEFECT]:
            with self.assertRaises(ValueError):c.inject_defect(text)

    def test_plan_references_only_current_deliverables_and_preserves_angles(self):
        original=(c.SOURCE/'plan-cmo.md').read_text()
        adapted=c.prepare_plan(original)
        self.assertNotIn('recette-n8n-001/',adapted)
        self.assertIn('recette-correction-001/brouillons-linkedin.md',adapted)
        self.assertNotIn('quatre livrables Writer',adapted)
        self.assertIn('correction du lot agrégé et consignation',adapted)
        table=[line for line in original.splitlines() if line.startswith('|')]
        self.assertTrue(all(line in adapted for line in table))


if __name__=='__main__':unittest.main()
