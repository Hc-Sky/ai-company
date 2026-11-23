import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import cerveau, contenus_seo as cs, plan_site, referentiel
from tests.test_referentiel import ConstructionTests

PROMESSES = 'Promesses autorisées : commande 24 h/24, 7 j/7 ; livraison de Monaco à Saint-Tropez.'
PILIER, SOUS_PAGE = '/plateaux-aperitifs/', '/plateaux-aperitifs/planche-charcuterie-apero/'


def phrase(n, debut=''):
    """Un texte de n mots, tous différents d'une page à l'autre grâce au préfixe."""
    racine = ''.join(c for c in debut if c.isalpha())[:4] or 'x'
    return (debut + ' ' + ' '.join(f'mot{racine}x' + 'abcdefghij'[i % 10] + 'abcdefghij'[i // 10 % 10] + 'abcdefghij'[i // 100] for i in range(n - len(debut.split())))).strip()


def bonne_sous_page():
    return {'route': SOUS_PAGE, 'chapo': phrase(45, 'La planche charcuterie apéro se partage'), 'pourquoi': 'mot-clé en tête',
            'textes': [{'titre': 'En détail', 'texte': phrase(360, 'Une planche charcuterie apéro') + ' [Plateaux et apéritifs](/plateaux-aperitifs/)'}],
            'faq': [{'question': f'Question {i} ?', 'reponse': phrase(40, f'Réponse{i} claire')} for i in range(3)]}


class ContenusTests(unittest.TestCase):
    def setUp(self):
        ConstructionTests.setUp(self)  # le jeu d'essai partagé, sans rejouer ses propres tests
        patcher = patch.object(cerveau, 'BASE', self.base);patcher.start();self.addCleanup(patcher.stop)
        referentiel.decider('consigne', 'promesses_autorisees', {'texte': PROMESSES}, 'test', self.base);referentiel.construire(self.base)
        self.consignes = []

    def faux(self, pages):
        def appeler(texte):
            self.consignes.append(texte)
            return {'pages': pages}, {'input_tokens': 1000, 'output_tokens': 300}
        return appeler

    def test_ordre_brief_et_liens_permis(self):
        self.assertEqual([p['route'] for p in cs.prochaines()], ['/', PILIER])  # pages principales d'abord, deux par appel
        b = cs.brief(SOUS_PAGE)
        self.assertEqual((b['gabarit'], b['a_ecrire']['chapo'], b['a_ecrire']['textes']), ('ContentPage', '35 à 60 mots', {'En détail': '300 à 450 mots'}))
        self.assertIn(PILIER, b['liens_permis']);self.assertNotIn('/cgv/', cs.brief('/')['liens_permis'])  # jamais vers une page légale
        self.assertNotIn('/cgv/', [p['route'] for p in cs.pages_a_ecrire()])  # textes juridiques : fournis par La Belle Table

    def test_controles_validation_et_export(self):
        mauvaise = {'route': PILIER, 'chapo': 'Trop court.', 'pourquoi': '',
                    'textes': [{'titre': 'Bien choisir', 'texte': phrase(520, 'Nos plateaux bio à 25 €') + ' [CGV](/cgv/)'}], 'faq': []}
        accueil = {'route': '/', 'chapo': 'ignoré', 'pourquoi': '', 'textes': [{'titre': 'La Belle Table', 'texte': phrase(200, 'La maison')}],
                   'faq': [{'question': 'Livrez-vous ?', 'reponse': phrase(40, 'De Monaco à Saint-Tropez')} for _ in range(3)]}
        cs.lancer(None, self.faux([mauvaise, accueil]), attendre=True)
        self.assertIn(PROMESSES, self.consignes[0]);self.assertIn('Questions et réponses : uniquement des faits validés', self.consignes[0])
        v = cs.vue();props = {s['route']: s for s in v['propositions']}
        self.assertEqual(props['/']['contenu']['chapo'], '')  # l'accueil n'a pas de chapô à écrire
        alertes = ' | '.join(props[PILIER]['controles'])
        for attendu in ('chapô : 2 mots', 'questions : 0', 'mot-clé « plateau apéritif » absent', 'lien non permis : /cgv/', 'chiffre absent des données : 25', 'promesse à vérifier : bio, €'):
            self.assertIn(attendu, alertes)
        self.assertEqual(v['groupables'], [])  # pages principales : jamais validées en groupe
        cs.valider('/')
        referentiel.construire(self.base)  # la décision survit à la reconstruction
        page = {p['route']: p for p in plan_site.export(self.base)['pages']}['/']
        self.assertEqual(page['contenu']['textes'][0]['titre'], 'La Belle Table');self.assertEqual(len(page['contenu']['faq']), 3)
        with self.assertRaises(ValueError):
            cs.refuser('/', 'trop tard')

    def test_groupe_echantillon_et_refus(self):
        cs.enregistrer('l1', {SOUS_PAGE: bonne_sous_page()}, tirage=random.Random(0))
        v = cs.vue();s = {x['route']: x for x in v['propositions']}[SOUS_PAGE]
        self.assertEqual((s['controles'], s['echantillon'], v['groupables']), ([], 1, []))  # seule du lot : tirée comme échantillon, à relire
        with cerveau.connecter(self.base) as db:
            db.execute('UPDATE contenu_page SET echantillon=0')
        self.assertEqual(cs.vue()['groupables'], [SOUS_PAGE]);self.assertEqual(cs.valider_groupe([SOUS_PAGE, PILIER]), 1)
        self.assertEqual({x['route']: x['statut'] for x in cs.vue()['propositions']}[SOUS_PAGE], 'valide')

    def test_texte_trop_proche_et_reprise(self):
        meme = bonne_sous_page()
        cs.enregistrer('l1', {SOUS_PAGE: meme, PILIER: {**meme, 'route': PILIER, 'textes': [{'titre': 'Bien choisir', 'texte': meme['textes'][0]['texte']}]}})
        alertes = {x['route']: x['controles'] for x in cs.vue()['propositions']}
        self.assertTrue(any('texte trop proche de' in a for a in alertes[PILIER]))
        cs.refuser(PILIER, 'reprendre sans copier la sous-page')
        self.assertEqual(cs.prochaines()[0]['route'], PILIER)
        cs.lancer(1, self.faux([]), attendre=True)  # Nina ne rend rien : la page reste à reprendre
        self.assertIn('reprendre sans copier la sous-page', self.consignes[-1])
        self.assertEqual(cs.prochaines()[0]['route'], PILIER)

    def test_enrichir_une_page_validee_des_variantes_absorbees(self):
        # Le pilier validé ; puis sa sous-page lui est fusionnée : sa recherche devient une variante absente du texte en ligne.
        pilier = {'route': PILIER, 'chapo': phrase(45, 'Le plateau apéritif se partage'), 'pourquoi': '',
                  'textes': [{'titre': 'Bien choisir', 'texte': phrase(520, 'Un plateau apéritif') + ' [Plateaux](/plateaux-aperitifs/)'}], 'faq': []}
        cs.enregistrer('l1', {PILIER: pilier});cs.valider(PILIER)
        self.assertEqual(cs.a_enrichir(), [])
        referentiel.decider('fusion', SOUS_PAGE, {'dans': PILIER}, 'test', self.base);referentiel.construire(self.base)
        with cerveau.connecter(self.base) as db:  # le jeu d'essai n'a pas de placement pour la sous-page : celui que la fusion lui donnerait
            if not db.execute("SELECT 1 FROM ref_mot_cle WHERE cle='planche charcuterie apero'").fetchone():
                db.execute("INSERT INTO ref_mot_cle SELECT 'planche charcuterie apero', 'planche charcuterie apero', 720, kd, cpc, intention, source_retenue, nb_sources, pertinence, motif FROM ref_mot_cle LIMIT 1")
            db.execute("INSERT INTO ref_placement(cle, route, emplacement, source, provenance, statut) VALUES('planche charcuterie apero', ?, ?, 'test', '[]', 'actif')",
                       (PILIER, cs.VARIANTE_FUSIONNEE))
        [x] = cs.a_enrichir();self.assertEqual(x['route'], PILIER)
        self.assertIn('planche charcuterie apero', [v['texte'] for v in x['variantes']])
        self.assertEqual(cs.preparer_enrichissement(), [PILIER]);self.assertEqual(cs.a_enrichir(), [])  # déjà dans la file
        self.assertEqual(cs.prochaines()[0]['route'], PILIER)
        enrichi = {**pilier, 'textes': [{'titre': 'Bien choisir', 'texte': pilier['textes'][0]['texte'] + '\n\n## La planche charcuterie apéro\n\nUne partie.'}]}
        cs.lancer(1, self.faux([enrichi]), attendre=True)
        self.assertIn('texte_en_ligne', self.consignes[-1]);self.assertIn('planche charcuterie apero', self.consignes[-1])
        self.assertEqual({x['route']: x['statut'] for x in cs.vue()['propositions']}[PILIER], 'propose')
        cs.valider(PILIER);self.assertEqual(cs.a_enrichir(), [])  # la nouvelle version en ligne emploie la variante
        with cerveau.connecter(self.base) as db:  # une autre variante, que le texte validé n'emploie pas : traitée quand même
            db.execute("INSERT INTO ref_mot_cle SELECT 'planche apero bois', 'planche apero bois', 880, kd, cpc, intention, source_retenue, nb_sources, pertinence, motif FROM ref_mot_cle LIMIT 1")
            db.execute("INSERT INTO ref_placement(cle, route, emplacement, source, provenance, statut) VALUES('planche apero bois', ?, ?, 'test', '[]', 'actif')", (PILIER, cs.VARIANTE_FUSIONNEE))
        self.assertEqual([x['route'] for x in cs.a_enrichir()], [PILIER])  # arrivée après la validation : à enrichir
        cs.valider(PILIER);self.assertEqual(cs.a_enrichir(), [])  # validée depuis : ne revient plus

    def test_mot_cle_et_promesses(self):
        self.assertTrue(cs.present('traiteur cannes', 'Votre traiteur à Cannes livre en villa.'))
        self.assertFalse(cs.present('traiteur cannes', 'Un traiteur haut de gamme livré dans toute la ville de Cannes.'))
        self.assertTrue(cs.present('livraison repas pour entreprise', 'La livraison de repas pour les entreprises du centre.'))  # pluriel, petits mots
        self.assertTrue(cs.present('plateaux repas', 'Un plateau repas livré.'))
        self.assertTrue(cs.present('traiteur apéritif dinatoire 20 personnes', 'Un traiteur pour un apéritif dînatoire de 20 personnes.'))
        self.assertIsNone(cs.A_VERIFIER.search('Livré dans vos locaux, au bureau.'))
        self.assertIsNotNone(cs.A_VERIFIER.search('Des produits locaux de saison.'))

    def test_editeur_blocs_vides_seulement(self):
        actuel = {'chapo': 'Mon introduction déjà écrite.', 'textes': [{'titre': 'En détail', 'texte': ''}], 'faq': []}
        r = cs.proposer_page(SOUS_PAGE, 'Un ton plus chaleureux', 'vides', actuel, self.faux([bonne_sous_page()]))
        self.assertEqual(r['chapo'], 'Mon introduction déjà écrite.')  # déjà écrit : jamais remplacé
        self.assertEqual(r['remplis'], ['En détail', 'faq'])
        self.assertTrue(r['textes'][0]['texte'].startswith('Une planche charcuterie apéro'))
        self.assertIn('Un ton plus chaleureux', self.consignes[0]);self.assertIn('"portee": "vides"', self.consignes[0])
        self.assertIn('Questions et réponses : uniquement des faits validés', self.consignes[0])  # mêmes règles de vérité
        with cs.connecter() as db:
            lot = db.execute("SELECT * FROM contenu_lot WHERE id LIKE 'editeur-%'").fetchone()
        self.assertEqual((lot['statut'], json.loads(lot['routes'])), ('fait', [SOUS_PAGE]))  # compté dans l'usage
        with cs.connecter() as db:
            self.assertIsNone(db.execute('SELECT 1 FROM contenu_page WHERE route=?', (SOUS_PAGE,)).fetchone())  # rien d'écrit

    def test_editeur_toute_la_page_et_controles(self):
        mauvaise = {**bonne_sous_page(), 'chapo': 'Plateaux bio à 25 €.'}
        r = cs.proposer_page(SOUS_PAGE, '', 'tout', {'chapo': 'Ancienne.', 'textes': [], 'faq': []}, self.faux([mauvaise]))
        self.assertEqual(r['chapo'], 'Plateaux bio à 25 €.');self.assertIn('chapo', r['remplis'])
        self.assertTrue(any('promesse à vérifier' in c for c in r['controles']))

    def test_editeur_refus_lisibles(self):
        plein = {'chapo': 'Écrit.', 'textes': [{'titre': 'En détail', 'texte': 'Écrit.'}], 'faq': [{'question': 'Q ?', 'reponse': 'R.'}]}
        with self.assertRaisesRegex(ValueError, 'déjà écrits'):
            cs.proposer_page(SOUS_PAGE, '', 'vides', plein, self.faux([]))
        with self.assertRaisesRegex(ValueError, 'ne rédige pas'):
            cs.proposer_page('/cgv/', '', 'vides', None, self.faux([]))
        with self.assertRaises(ValueError):
            cs.proposer_page(SOUS_PAGE, '', 'vides', None, self.faux([]))  # aucune proposition rendue
        with cs.connecter() as db:
            self.assertEqual(db.execute("SELECT statut FROM contenu_lot WHERE id LIKE 'editeur-%'").fetchone()[0], 'echec')

    def test_lire_faq(self):
        self.assertEqual(cs.lire_faq('Q : Livrez-vous ?\nR : Oui, de Monaco à Saint-Tropez.\n\nQ: Et la nuit ?\nR: 24 h/24.\nQ : orpheline'),
                         [{'question': 'Livrez-vous ?', 'reponse': 'Oui, de Monaco à Saint-Tropez.'}, {'question': 'Et la nuit ?', 'reponse': '24 h/24.'}])

    def test_onglet_et_formulaires(self):
        from fastapi.testclient import TestClient
        from coordination import portal as p
        from tests.test_front import CFG, SNAP
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(m, 'config', return_value=CFG), patch.object(m, 'maintenance', return_value=False), patch.object(p, 'snapshot', return_value=SNAP),
                      patch.object(plan_site, 'SORTIE', Path(tmp.name) / 'seo/plan.json')]:
            garde.start();self.addCleanup(garde.stop)
        cs.enregistrer('l1', {SOUS_PAGE: bonne_sous_page()})
        client = TestClient(m.app, base_url='http://127.0.0.1:8012', follow_redirects=False);client.get('/')
        page = client.get('/agence/contenus').text
        self.assertIn('Textes des pages, écrits par Nina', page);self.assertIn('Faire écrire 2 pages', page);self.assertIn('name="faq"', page)
        origine = {'Origin': 'http://127.0.0.1:8012'}
        envoi = {'route': SOUS_PAGE, 'action': 'valider', 'chapo': 'Mon chapô.', 'titre': 'En détail', 'texte': 'Mon texte.', 'faq': 'Q : Une question ?\nR : Une réponse.'}
        self.assertEqual(client.post('/cerveau/contenus/page', data=envoi).status_code, 403)  # sans origine : refusé
        r = client.post('/cerveau/contenus/page', data=envoi, headers=origine)
        self.assertEqual(r.headers['location'], '/agence/contenus#p-plateaux-aperitifs-planche-charcuterie-apero')
        self.assertIn('info=', client.post('/cerveau/contenus/exporter', headers=origine).headers['location'])
        plan = json.loads((Path(tmp.name) / 'seo/plan.json').read_text())
        c = {x['route']: x for x in plan['pages']}[SOUS_PAGE]['contenu']
        self.assertEqual((c['chapo'], c['textes'], c['faq']), ('Mon chapô.', [{'titre': 'En détail', 'texte': 'Mon texte.'}], [{'question': 'Une question ?', 'reponse': 'Une réponse.'}]))


if __name__ == '__main__':
    unittest.main()
