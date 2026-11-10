import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import cerveau, plan_site, redaction_seo as rs, referentiel
from tests.test_referentiel import ConstructionTests

PROMESSES = 'Promesses autorisées : traiteur haut de gamme ; commande 24 h/24, 7 j/7.'
PILIER, SOUS_PAGE = '/plateaux-aperitifs/', '/plateaux-aperitifs/planche-charcuterie-apero/'


def proposition(route, h1='', title='Plateau apéritif livré sur la Côte d’Azur | La Belle Table',
                description='Plateaux apéritifs composés pièce par pièce, livrés fermés et prêts à poser, de Monaco à Saint-Tropez. Commandez en ligne 24 h/24.'):
    return {'route': route, 'h1': h1, 'title': title, 'description': description, 'pourquoi': 'mot-clé principal en tête'}


class RedactionTests(unittest.TestCase):
    def setUp(self):
        ConstructionTests.setUp(self)  # le jeu d'essai partagé, sans rejouer ses propres tests
        patcher = patch.object(cerveau, 'BASE', self.base);patcher.start();self.addCleanup(patcher.stop)
        referentiel.decider('consigne', 'promesses_autorisees', {'texte': PROMESSES}, 'test', self.base);referentiel.construire(self.base)
        self.consignes = []

    def faux(self, pages):
        def appeler(texte):
            self.consignes.append(texte)
            return {'pages': pages}, {'input_tokens': 100, 'output_tokens': 20}
        return appeler

    def test_ordre_et_fiche(self):
        routes = [p['route'] for p in rs.prochaines()]
        self.assertEqual(routes, ['/', PILIER, SOUS_PAGE, '/cgv/'])  # accueil, piliers et catégories d'abord ; ni l'optionnelle ni la vision
        self.assertEqual([p['route'] for p in rs.prochaines(1)], ['/', PILIER])  # les dernières pages principales ne font pas un lot à part
        f = rs.fiche(SOUS_PAGE)
        self.assertEqual((f['h1'], f['langue'], f['parent']['titre']), ('à rédiger', 'fr', 'Plateaux et apéritifs'))
        self.assertEqual(f['mot_cle_principal']['texte'], 'planche charcuterie apero')
        pilier = rs.fiche(PILIER)
        self.assertEqual(pilier['h1'], 'Plateaux');self.assertIn('Planche charcuterie apero', pilier['enfants'])
        self.assertIn('Plateau Apéro', [v['texte'] for v in pilier['variantes_placees']])

    def test_redaction_controles_et_validation(self):
        trop_long = 'Plateau apéritif : planches, fromages et charcuteries livrés partout | La Belle Table'
        rs.lancer(3, self.faux([proposition(PILIER, h1='Ne doit pas remplacer le H1', title=trop_long),
                                proposition(SOUS_PAGE, h1='Planche charcuterie apero pour 48 personnes', title='Planche charcuterie apéro à partager | La Belle Table')]), attendre=True)
        consigne = self.consignes[0]
        self.assertIn(PROMESSES, consigne);self.assertIn('50 à 60 caractères', consigne);self.assertIn('"h1": "à rédiger"', consigne)
        v = rs.vue();self.assertEqual((v['bilan']['propose'], v['bilan']['tokens'], v['lots'][0]['statut']), (2, 120, 'fait'))
        props = {s['route']: s for s in v['propositions']}
        self.assertIn(f'title : {len(trop_long)} caractères (cahier : 50 à 60)', props[PILIER]['controles'])
        alertes = ' | '.join(props[SOUS_PAGE]['controles'])
        self.assertIn('orthographe à vérifier (apero)', alertes);self.assertIn('chiffre absent des données et des promesses : 48', alertes)
        self.assertIn('description : déjà utilisée par une autre page', alertes)
        self.assertEqual(props[PILIER]['h1_existant'], 'Plateaux')
        with self.assertRaises(ValueError):
            rs.valider(SOUS_PAGE, '', 'Planche charcuterie apéro | La Belle Table', 'Une description.')  # page sans H1 : il en faut un
        rs.valider(PILIER, 'ignoré : le H1 existant est gardé', 'Plateau apéritif livré | La Belle Table', 'Plateaux apéritifs livrés.')
        with cerveau.connecter(self.base) as db:
            self.assertEqual(db.execute("SELECT h1, title FROM ref_page WHERE route=?", (PILIER,)).fetchone()[:], ('Plateaux', 'Plateau apéritif livré | La Belle Table'))
            self.assertEqual({r[0] for r in db.execute("SELECT genre FROM decision WHERE cle=?", (PILIER,))}, {'title', 'description'})
        referentiel.construire(self.base)  # la décision survit à la reconstruction
        page = {p['route']: p for p in plan_site.export(self.base)['pages']}[PILIER]
        self.assertEqual((page['h1'], page['title'], page['description']), ('Plateaux', 'Plateau apéritif livré | La Belle Table', 'Plateaux apéritifs livrés.'))
        self.assertNotIn(PILIER, [p['route'] for p in rs.prochaines()])

    def test_refus_reprise_et_limite(self):
        rs.lancer(1, self.faux([proposition(PILIER)]), attendre=True)
        with self.assertRaises(ValueError):
            rs.refuser(PILIER, 'non')
        for n in range(2):
            rs.refuser(PILIER, f'trop générique {n}')
            self.assertEqual(rs.prochaines()[0]['route'], PILIER)  # une page refusée passe avant les autres, même l'accueil
            rs.lancer(1, self.faux([proposition(PILIER, title=f'Plateau apéritif, version {n + 2} | La Belle Table')]), attendre=True)
            self.assertIn(f'trop générique {n}', self.consignes[-1]);self.assertIn('"refus"', self.consignes[-1])
        s = {x['route']: x for x in rs.vue()['propositions']}[PILIER]
        self.assertEqual((s['statut'], len(s['precedentes']), s['precedentes'][0]['remarque']), ('propose', 2, 'trop générique 0'))
        rs.refuser(PILIER, 'toujours pas')  # troisième refus : Nina ne la reprend plus, vous pouvez la rédiger vous-même
        self.assertNotIn(PILIER, [p['route'] for p in rs.prochaines()])
        rs.valider(PILIER, '', 'Plateau apéritif haut de gamme | La Belle Table', 'Ma version.')
        with self.assertRaises(ValueError):
            rs.refuser(PILIER, 'trop tard maintenant')

    def test_page_oubliee_et_echec(self):
        rs.lancer(2, self.faux([proposition(PILIER)]), attendre=True)  # Nina oublie l'accueil : il reste à rédiger
        self.assertEqual(rs.prochaines()[0]['route'], '/')

        def panne(texte):
            raise ValueError('réponse Codex interrompue')
        rs.lancer(1, panne, attendre=True)
        lot = rs.vue()['lots'][0];self.assertEqual((lot['statut'], lot['erreur']), ('echec', 'ValueError : réponse Codex interrompue'))
        self.assertEqual(rs.prochaines()[0]['route'], '/')

    def test_onglet_et_formulaires(self):
        from fastapi.testclient import TestClient
        from coordination import portal as p
        from tests.test_front import CFG, SNAP
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(m, 'config', return_value=CFG), patch.object(m, 'maintenance', return_value=False), patch.object(p, 'snapshot', return_value=SNAP),
                      patch.object(plan_site, 'SORTIE', Path(tmp.name) / 'seo/plan.json')]:
            garde.start();self.addCleanup(garde.stop)
        rs.lancer(3, self.faux([proposition(PILIER), proposition(SOUS_PAGE, h1='Planche charcuterie apéro', title='Planche charcuterie apéro | La Belle Table')]), attendre=True)
        client = TestClient(m.app, base_url='http://127.0.0.1:8012', follow_redirects=False);client.get('/')
        page = client.get('/cerveau?vue=redaction').text
        self.assertIn('Balises des pages, rédigées par Nina', page);self.assertIn('H1 existant, gardé :', page);self.assertIn('name="h1"', page)
        self.assertIn('Faire rédiger les 2 pages suivantes', page)  # l'accueil et la page Support
        origine = {'Origin': 'http://127.0.0.1:8012'}
        envoi = {'route': SOUS_PAGE, 'action': 'valider', 'h1': 'Planche charcuterie apéro', 'title': 'Planche charcuterie apéro | La Belle Table', 'description': 'Description.'}
        self.assertEqual(client.post('/cerveau/redaction/page', data=envoi).status_code, 403)  # sans origine : refusé
        r = client.post('/cerveau/redaction/page', data=envoi, headers=origine)
        self.assertEqual((r.status_code, r.headers['location']), (303, '/cerveau?vue=redaction#p-plateaux-aperitifs-planche-charcuterie-apero'))
        self.assertIn('erreur=', client.post('/cerveau/redaction/page', data={'route': PILIER, 'action': 'refuser', 'remarque': ''}, headers=origine).headers['location'])
        r = client.post('/cerveau/redaction/exporter', headers=origine)
        self.assertIn('info=', r.headers['location'])
        plan = json.loads((Path(tmp.name) / 'seo/plan.json').read_text())
        self.assertEqual({p['route']: p['title'] for p in plan['pages']}[SOUS_PAGE], 'Planche charcuterie apéro | La Belle Table')


if __name__ == '__main__':
    unittest.main()
