import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau, etat, mcp_cerveau as mc, plan_site, referentiel
from tests.test_referentiel import ConstructionTests


class McpCerveauTests(unittest.TestCase):
    def setUp(self):
        ConstructionTests.setUp(self)  # le jeu d'essai partagé, sans rejouer ses propres tests
        for garde in [patch.object(cerveau, 'BASE', self.base), patch.object(cerveau, 'connecter', cerveau.connecter)]:  # servir() remplace connecter : rétabli après
            garde.start();self.addCleanup(garde.stop)

    def echanger(self, *messages):
        sortie = io.StringIO()
        mc.servir(io.StringIO(''.join(json.dumps(m) + '\n' for m in messages) + 'pas du json\n'), sortie)
        return [json.loads(l) for l in sortie.getvalue().splitlines()]

    def test_protocole_et_outils(self):
        r = self.echanger({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-03-26'}},
                          {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                          {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                          {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'plan_page', 'arguments': {'route': '/plateaux-aperitifs/'}}},
                          {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': 'inconnu', 'arguments': {}}},
                          {'jsonrpc': '2.0', 'id': 5, 'method': 'resources/list'})
        self.assertEqual([m['id'] for m in r], [1, 2, 3, 4, 5, None])  # la notification n'a pas de réponse ; la ligne illisible, une erreur
        self.assertEqual(r[0]['result']['protocolVersion'], '2025-03-26')
        outils = {t['name']: t for t in r[1]['result']['tools']}
        self.assertTrue({'plan_page', 'rechercher', 'etat', 'decisions_utilisateur', 'redaction'} <= set(outils))
        self.assertEqual(outils['plan_page']['inputSchema']['required'], ['route'])
        self.assertEqual(outils['mots_cles']['inputSchema']['properties']['limite'], {'type': 'integer', 'default': 25})
        self.assertNotIn('chemin', json.dumps(outils))
        page = json.loads(r[2]['result']['content'][0]['text'])
        self.assertEqual((r[2]['result']['isError'], page['page']['mot_cle']), (False, 'plateau apéritif'))
        self.assertTrue(r[3]['result']['isError']);self.assertIn('outil inconnu', r[3]['result']['content'][0]['text'])
        self.assertEqual(r[4]['error']['code'], -32601);self.assertEqual(r[5]['error']['code'], -32700)

    def test_lecture_seule_et_decisions(self):
        referentiel.decider('consigne', 'hote_www', {'texte': 'www'}, 'test', self.base)
        self.echanger()  # servir() bascule toutes les connexions en lecture seule
        self.assertEqual(mc.decisions_utilisateur('consigne'), [{'genre': 'consigne', 'cle': 'hote_www', 'valeur': {'texte': 'www'}, 'decide_le': mc.decisions_utilisateur()[0]['decide_le'], 'note': 'test'}])
        self.assertEqual(mc.redaction(), [])
        with self.assertRaises(Exception):
            with cerveau.connecter() as db:
                db.execute("INSERT INTO decision(genre, cle, valeur, decide_le) VALUES('x', 'x', '1', 'x')")

    def test_texte_tronque(self):
        with patch.object(mc, 'MAX_TEXTE', 50):
            self.assertIn('[tronqué à 50 caractères', mc.appeler('pages', {}))


class EtatTests(unittest.TestCase):
    def setUp(self):
        ConstructionTests.setUp(self)
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.plan = Path(tmp.name) / 'plan.json'

    def test_cerveau_et_plan_exporte(self):
        c = etat.cerveau_seo(self.base, self.plan)
        self.assertEqual((c['pages_au_lancement'], c['avec_title'], c['plan_exporte']), (4, 0, None))
        plan_site.ecrire(self.plan, self.base)
        self.assertTrue(etat.cerveau_seo(self.base, self.plan)['plan_exporte']['a_jour'])
        referentiel.decider('title', '/cgv/', 'Conditions générales de vente | La Belle Table', 'test', self.base);referentiel.construire(self.base)
        c = etat.cerveau_seo(self.base, self.plan)
        self.assertEqual((c['avec_title'], c['plan_exporte']['a_jour'], c['decisions']['title']), (1, False, 1))
        texte = etat.texte({'depots': [], 'services': {'Portail': True}, 'cerveau': c, 'suite': 'GA4'})
        self.assertIn('title 1/4', texte);self.assertIn('en retard sur le cerveau : réexporter', texte);self.assertIn('Suite : GA4', texte)
        self.assertIn('cerveau absent', etat.cerveau_seo(Path(self.plan.parent) / 'absent.sqlite')['erreur'])


if __name__ == '__main__':
    unittest.main()
