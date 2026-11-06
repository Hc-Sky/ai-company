import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from coordination import quota_codex as q

# Faux serveur d'application : répond au protocole JSON-RPC ligne par ligne, comme `codex app-server`.
FAUX = r'''
import json, sys
for ligne in sys.stdin:
    m = json.loads(ligne)
    if m.get('method') == 'initialize':
        print(json.dumps({'id': m['id'], 'result': {'userAgent': 'faux'}}), flush=True)
    elif m.get('method') == 'account/rateLimits/read':
        print(json.dumps({'method': 'account/rateLimits/updated', 'params': {}}), flush=True)  # notification à ignorer
        print(json.dumps({'id': m['id'], 'result': {'rateLimits': {'planType': 'plus', 'rateLimitReachedType': None,
            'primary': {'usedPercent': 96.4, 'windowDurationMins': 300, 'resetsAt': 2000},
            'secondary': {'usedPercent': 89, 'windowDurationMins': 10080, 'resetsAt': 9000}},
            'rateLimitResetCredits': {'availableCount': 2, 'credits': [{'id': 'secret'}]}}}), flush=True)
'''
MUET = 'import sys\nfor l in sys.stdin: pass\n'


class QuotaCodexTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.cache = Path(tmp.name) / 'quota.json'

    def test_protocole_et_fenetres_par_duree(self):
        mesure = q.mesurer([sys.executable, '-c', FAUX], delai=10)
        self.assertEqual(mesure['fenetres'], {'cinq_heures': {'pct': 96, 'reprise': 2000}, 'semaine': {'pct': 89, 'reprise': 9000}})
        self.assertEqual((mesure['formule'], mesure['remises_disponibles']), ('plus', 2))
        self.assertNotIn('secret', json.dumps(mesure))  # les identifiants des crédits ne sont pas gardés

    def test_serveur_muet_ne_bloque_pas(self):
        with self.assertRaises(TimeoutError):
            q.mesurer([sys.executable, '-c', MUET], delai=1)

    def test_echec_garde_la_mesure_precedente(self):
        q.actualiser(self.cache, lambda: q.interpreter({'rateLimits': {'primary': {'usedPercent': 40, 'windowDurationMins': 300, 'resetsAt': 5000}}}))
        def panne():raise TimeoutError('Codex n’a pas répondu à temps')
        etat = q.actualiser(self.cache, panne)
        self.assertEqual(etat['fenetres']['cinq_heures']['pct'], 40);self.assertIn('pas répondu', etat['erreur'])

    def test_fenetre_echue_repart_a_zero(self):
        self.cache.write_text(json.dumps({'fenetres': {'cinq_heures': {'pct': 96, 'reprise': 2000}, 'semaine': {'pct': 89, 'reprise': 9000}}, 'mesure_le': '2026-11-04T16:00:00+00:00'}))
        a = q.actuel(self.cache, maintenant=3000)
        self.assertEqual(a['fenetres']['cinq_heures'], {'pct': 0, 'reprise': None});self.assertEqual(a['fenetres']['semaine']['pct'], 89)
        self.assertEqual(q.actuel(Path(self.cache.parent / 'absent.json'))['fenetres'], {})

    def test_planifier_toutes_les_cinq_minutes(self):
        lances = []
        self.assertTrue(q.planifier(self.cache, 0, lambda: lances.append(1)))  # aucune mesure : on mesure
        self.cache.write_text(json.dumps({'mesure_le': '2026-11-04T16:00:00+00:00'}))
        depart = 1793808000  # 2026-11-04T16:00:00Z
        self.assertFalse(q.planifier(self.cache, depart + 120, lambda: lances.append(1)))
        self.assertTrue(q.planifier(self.cache, depart + 400, lambda: lances.append(1)));self.assertEqual(len(lances), 2)


if __name__ == '__main__':
    unittest.main()
