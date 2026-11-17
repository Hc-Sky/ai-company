import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import cerveau, evaluation_nina as e, nina, portal as p
from tests.test_front import CFG, SNAP

QUESTIONS = """# Questions

## A. Architecture et pages

| # | Question | Route | Justification |
|---|---|---|---|
| A1 | Quelle architecture pour l'accueil <b> ? | Mixte | Classeur › Pages (/) |

## G. Refus attendus

| # | Question | Route | Justification |
|---|---|---|---|
| G1 | Combien de clics ? | Refus | Search Console non branchée |
"""


def reponse(**champs):
    return {'reponse': 'Accueil **à construire**, données du 27 octobre 2026, 1 300 recherches.', 'sources': ['plan_page(route="/")'], 'manquantes': [],
            'appels': [{'outil': 'plan_page', 'parametres': {'route': '/'}}, {'outil': 'regles', 'parametres': {}}],
            'chiffres_non_retrouves': ['27', '2026', '4 500'], 'usage': {'input_tokens': 900, 'cached_input_tokens': 400, 'output_tokens': 100},
            'tokens': 1000, 'secondes': 12, 'verdict': 'juste', 'remarque': 'proposé par Claude', **champs}


class EvaluationNinaTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        racine = Path(tmp.name);(racine / 'q.md').write_text(QUESTIONS)
        self.dossier = racine / 'evaluation-nina';self.dossier.mkdir()
        serie = {'debut': '2026-11-06T10:00:00+00:00', 'reponses': {'A1': reponse(), 'G1': reponse(verdict=None, remarque='', refus_detecte=True, appels=[], chiffres_non_retrouves=[])},
                 'precedentes': {'A1': [reponse(verdict='partiel', remarque='bouton oublié', reponse='Première version')]}}
        (self.dossier / '2026-11-06.json').write_text(json.dumps(serie))
        for garde in [patch.object(e, 'DOSSIER', self.dossier), patch.object(e, 'QUESTIONS', racine / 'q.md'),
                      patch.object(nina, 'aiguiller', return_value=[('plan_page', {'route': '/'})])]:  # premier tour rejoué sans base
            garde.start();self.addCleanup(garde.stop)

    def test_questions_lues_avec_section_et_justification(self):
        q = e.questions()
        self.assertEqual(q['A1']['section'], 'A. Architecture et pages');self.assertEqual(q['A1']['justification'], 'Classeur › Pages (/)')
        self.assertEqual(q['G1']['route'], 'Refus')

    def test_vue_separe_les_tours_et_ecarte_les_dates_des_exports(self):
        v = e.vue()
        self.assertEqual((v['serie'], v['serie_fr']), ('2026-11-06', '6 novembre 2026'))
        a1 = v['sections'][0]['questions'][0]['reponse']
        self.assertEqual([x['outil'] for x in a1['premier_tour']], ['plan_page']);self.assertEqual([x['outil'] for x in a1['second_tour']], ['regles'])
        self.assertTrue(a1['tours_separes']);self.assertTrue(a1['attendu_present']);self.assertIn('Tout sur une page', a1['premier_tour'][0]['description'])
        self.assertEqual(a1['chiffres_non_retrouves'], ['4 500']);self.assertEqual(sorted(a1['chiffres_dates']), ['2026', '27'])
        self.assertEqual(a1['precedentes'][0]['verdict'], 'partiel')
        b = v['bilan']
        self.assertEqual((b['proposes']['juste'], b['a_noter'], b['validees'], b['refus_nets'], b['refus_total']), (1, 1, 0, 1, 1))
        self.assertEqual((b['chiffres_douteux'], b['dates_ecartees'], b['reprises']), (['A1'], ['A1'], ['A1']))
        with patch.object(nina, 'aiguiller', return_value=[('silos', {})]):  # aiguillage changé : on ne sépare plus
            a1 = e.vue()['sections'][0]['questions'][0]['reponse']
            self.assertFalse(a1['tours_separes']);self.assertEqual(len(a1['premier_tour']), 2)

    def test_serie_thematique_montre_seulement_ses_sections(self):
        (self.dossier / '2026-11-09.json').write_text(json.dumps({'debut': '2026-11-09T10:00:00+00:00', 'reponses': {'G1': reponse(appels=[], chiffres_non_retrouves=[], bonnes_pratiques='Rien à inventer.')}}))
        v = e.vue('2026-11-09')
        self.assertEqual([s['titre'] for s in v['sections']], ['G. Refus attendus']);self.assertEqual(v['bilan']['questions'], 1)
        self.assertEqual(len(e.vue('2026-11-06')['sections']), 2);self.assertEqual(e.vue()['serie'], '2026-11-09')  # la plus récente par défaut

    def test_validation_gardee_a_cote_de_la_proposition(self):
        e.valider('2026-11-06', 'A1', 'partiel', '  il manque le bouton  ')
        r = json.loads((self.dossier / '2026-11-06.json').read_text())['reponses']['A1']
        self.assertEqual((r['verdict'], r['validation']['verdict'], r['validation']['remarque']), ('juste', 'partiel', 'il manque le bouton'))
        self.assertIn("Verdict de l'utilisateur : partiel", (self.dossier / '2026-11-06.md').read_text())
        self.assertEqual(oct((self.dossier / '2026-11-06.json').stat().st_mode & 0o777), '0o600')
        self.assertEqual(e.vue()['bilan']['valides']['partiel'], 1)
        for args in [('2026-11-06', 'A1', 'excellent'), ('2026-11-06', 'Z9', 'juste'), ('../x', 'A1', 'juste')]:
            with self.assertRaises(ValueError):
                e.valider(*args)

    def test_onglet_et_formulaire(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(m, 'JOBS', Path(tmp.name) / 'jobs'), patch.object(m, 'maintenance', return_value=False), patch.object(m, 'config', return_value=CFG),
                      patch.object(p, 'snapshot', return_value=SNAP), patch.object(cerveau, 'BASE', Path(tmp.name) / 'cerveau.sqlite')]:
            garde.start();self.addCleanup(garde.stop)
        client = TestClient(m.app, base_url='http://127.0.0.1:8012', follow_redirects=False);client.get('/')
        page = client.get('/reglages/cerveau?vue=evaluation').text
        self.assertIn('Évaluation de Nina', page);self.assertIn('accueil &lt;b&gt;', page);self.assertIn('Second tour demandé par Nina', page)
        self.assertIn('Première version', page);self.assertIn('action="/cerveau/evaluation/2026-11-06/A1"', page);self.assertIn('Vous : à valider', page);self.assertIn('Proposé : à noter', page)
        envoi = {'verdict': 'faux', 'remarque': 'chiffre inventé'}
        self.assertEqual(client.post('/cerveau/evaluation/2026-11-06/A1', data=envoi).status_code, 403)  # sans origine : refusé
        r = client.post('/cerveau/evaluation/2026-11-06/a1', data=envoi, headers={'Origin': 'http://127.0.0.1:8012'})
        self.assertEqual((r.status_code, r.headers['location']), (303, '/reglages/cerveau?vue=evaluation&serie=2026-11-06#q-A1'))
        self.assertIn('Vous : faux', client.get('/reglages/cerveau?vue=evaluation&serie=2026-11-06').text)
        mauvais = client.post('/cerveau/evaluation/2026-11-06/A1', data={'verdict': 'bof'}, headers={'Origin': 'http://127.0.0.1:8012'})
        self.assertIn('erreur=', mauvais.headers['location'])


if __name__ == '__main__':
    unittest.main()
