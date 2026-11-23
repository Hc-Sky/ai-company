import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import cerveau as c, outils_seo, plan_site, referentiel as r, site_pilotage as s
from tests.test_referentiel import ARCHI, CATALOGUE, COMMISSIONS, HAUT, LIENS, MD, MOTS, PAGES, classeur


class SitePilotageTests(unittest.TestCase):
    """Back-office du site : chaque action est une décision du cerveau, appliquée par la reconstruction et exportée au plan."""

    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);d = Path(tmp.name);src = d / 'donnees';(src / 'architecture').mkdir(parents=True)
        (src / 'LBT_plan_du_site_data.xlsx').write_bytes(classeur({'Pages': PAGES, 'Mots-clés intégrés': MOTS, 'Liens': LIENS, 'Haut de gamme': HAUT}))
        (src / 'architecture/site-architecture.json').write_text(json.dumps(ARCHI, ensure_ascii=False));(src / 'architecture/SITE-ARCHITECTURE.md').write_text(MD)
        (src / 'catalogue').mkdir();(src / 'catalogue' / r.CATALOGUE).write_bytes(classeur({'Catalogue': CATALOGUE, 'Commissions': COMMISSIONS}))
        for p in (patch.multiple(c, ARCHIVE=d / 'archive', ROOT=d), patch.object(plan_site, 'SORTIE', d / 'site/seo/plan.json'),
                  patch.object(outils_seo, 'redirections_a_prevoir', return_value=[]), patch.object(s, 'JOURNAL', d / 'journal.json'),
                  patch.object(s, 'ENVOI', d / 'dernier-envoi.json')):  # jamais les fichiers réels de l'Atelier
            p.start();self.addCleanup(p.stop)
        self.base = d / 'cerveau.sqlite';c.importer_dossier(src, self.base);r.construire(self.base);self.plan = d / 'site/seo/plan.json'

    def routes_publiees(self):
        return {p['route'] for p in json.loads(self.plan.read_text())['pages'] if p['au_lancement']}

    def etat(self, route):
        return next(p['etat'] for p in s.pages(self.base) if p['route'] == route)

    def test_retirer_puis_publier(self):
        route = '/plateaux-aperitifs/planche-charcuterie-apero/'
        self.assertEqual(self.etat(route), 'en_ligne')
        s.retirer(route, self.base);self.assertEqual(self.etat(route), 'retiree');self.assertNotIn(route, self.routes_publiees())
        s.publier(route, self.base);self.assertEqual(self.etat(route), 'en_ligne');self.assertIn(route, self.routes_publiees())
        with self.assertRaises(ValueError):
            s.retirer('/', self.base)

    def test_modifier_une_page(self):
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'titre': 'Nos plateaux', 'h1': 'Plateaux apéritifs livrés', 'title': '', 'description': 'Une description.',
                                   'chapo': 'Un chapô.', 'bloc': ['Bien choisir'], 'texte': ['Un texte.'], 'faq': 'Q : Une question ?\nR : Une réponse.'}, self.base)
        p = s.page(route, self.base)
        self.assertEqual((p['titre'], p['h1'], p['description'], p['chapo']), ('Nos plateaux', 'Plateaux apéritifs livrés', 'Une description.', 'Un chapô.'))
        self.assertEqual(p['textes'][0], {'titre': 'Bien choisir', 'texte': 'Un texte.'});self.assertIn('Q : Une question ?', p['faq'])
        exporte = next(x for x in json.loads(self.plan.read_text())['pages'] if x['route'] == route)
        self.assertEqual(exporte['contenu']['faq'], [{'question': 'Une question ?', 'reponse': 'Une réponse.'}])
        # Un champ vidé n'efface pas la décision existante.
        s.enregistrer_page(route, {'h1': '', 'bloc': ['Bien choisir'], 'texte': ['Un texte.'], 'chapo': 'Un chapô.', 'faq': p['faq']}, self.base)
        self.assertEqual(s.page(route, self.base)['h1'], 'Plateaux apéritifs livrés')

    def test_texte_juridique_modifiable(self):
        # Une page juridique a un bloc de texte sans intertitre : le texte fourni par La Belle Table s'y colle.
        self.assertEqual(s.TEXTES['LegalPage'], [''])
        gabarit = s.page('/cgv/', self.base)['gabarit']  # « Legal » dans les données de test, « LegalPage » dans le vrai cerveau
        self.enterContext(patch.dict(s.TEXTES, {gabarit: ['']}))
        self.assertEqual(s.page('/cgv/', self.base)['textes'], [{'titre': '', 'texte': ''}])
        s.enregistrer_page('/cgv/', {'chapo': '', 'bloc': [''], 'texte': ['Article 1 : objet.'], 'faq': ''}, self.base)
        self.assertEqual(s.page('/cgv/', self.base)['textes'], [{'titre': '', 'texte': 'Article 1 : objet.'}])
        exporte = next(x for x in json.loads(self.plan.read_text())['pages'] if x['route'] == '/cgv/')
        self.assertEqual(exporte['contenu']['textes'], [{'titre': '', 'texte': 'Article 1 : objet.'}])

    def test_plateau_corrige_puis_retire(self):
        s.enregistrer_produit('le-jardin-a-partager', {'nom': 'Le Jardin', 'prix_ttc': '66,50', 'en_ligne': 'oui'}, self.base)
        jardin = next(p for p in json.loads(self.plan.read_text())['produits'] if p['id'] == 'le-jardin-a-partager')
        self.assertEqual((jardin['nom'], jardin['prix_ttc']), ('Le Jardin', 66.5))
        with self.assertRaises(ValueError):
            s.enregistrer_produit('le-jardin-a-partager', {'prix_ttc': 'cher', 'en_ligne': 'oui'}, self.base)
        s.enregistrer_produit('le-jardin-a-partager', {'en_ligne': ''}, self.base)
        self.assertNotIn('le-jardin-a-partager', [p['id'] for p in json.loads(self.plan.read_text())['produits']])
        retire = next(p for p in s.produits(self.base) if p['id'] == 'le-jardin-a-partager')
        self.assertFalse(retire['en_ligne']);self.assertEqual(retire['nom'], 'Le Jardin')
        s.enregistrer_produit('le-jardin-a-partager', {'en_ligne': 'oui'}, self.base)
        self.assertIn('le-jardin-a-partager', [p['id'] for p in json.loads(self.plan.read_text())['produits']])

    def test_publier_une_page_optionnelle(self):
        route = '/plateaux-aperitifs/plateau-apero/'  # optionnelle dans l'architecture d'essai
        s.reconstruire(self.base);self.assertEqual(self.etat(route), 'en_attente');self.assertNotIn(route, self.routes_publiees())
        s.publier(route, self.base);self.assertIn(route, self.routes_publiees())

    def test_rouvrir_une_page_fusionnee(self):
        route = '/plateaux-aperitifs/planche-charcuterie-apero/'
        r.decider('fusion', route, {'dans': '/plateaux-aperitifs/'}, chemin=self.base);s.reconstruire(self.base)
        self.assertEqual(self.etat(route), 'fusionnee')
        s.rouvrir(route, self.base);self.assertEqual(self.etat(route), 'en_ligne')
        with self.assertRaises(ValueError):
            s.rouvrir(route, self.base)

    def test_mise_en_ligne_rend_le_resultat_de_la_recette(self):
        class Fini:
            returncode, stdout, stderr = 0, 'Recette SEO : 3 pages publiées\nAucune erreur.\n', ''
        with patch('coordination.recherche.construire_fiches'):
            res = s.mettre_en_ligne(self.base, executer=lambda *a, **k: Fini())
        self.assertTrue(res['ok']);self.assertIn('Aucune erreur.', res['resume']);self.assertEqual(s.derniere_mise_en_ligne()['ok'], True)
        self.assertNotIn('deploiement', res)  # base d'essai : rien ne part sans envoi explicite

    def test_mise_en_ligne_envoie_le_plan_si_tout_est_vert(self):
        class Fini:
            returncode, stdout, stderr = 0, 'Aucune erreur.\n', ''
        recus = []
        envoyer = lambda plan: (recus.append(plan), {'ok': True, 'texte': 'envoyé sur https://x', 'adresse': 'https://x'})[1]
        with patch('coordination.recherche.construire_fiches'):
            res = s.mettre_en_ligne(self.base, executer=lambda *a, **k: Fini(), envoyer=envoyer)
        self.assertTrue(res['ok']);self.assertEqual(res['adresse'], 'https://x');self.assertTrue(recus[0]['pages'])

    def test_mise_en_ligne_rien_ne_part_si_la_recette_echoue(self):
        class Rate:
            returncode, stdout, stderr = 1, 'Recette : 1 erreur\n', ''
        recus = []
        with patch('coordination.recherche.construire_fiches'):
            res = s.mettre_en_ligne(self.base, executer=lambda *a, **k: Rate(), envoyer=lambda plan: recus.append(plan))
        self.assertFalse(res['ok']);self.assertEqual(recus, [])

    def test_envoi_refuse_rend_la_mise_en_ligne_rouge(self):
        class Fini:
            returncode, stdout, stderr = 0, 'Aucune erreur.\n', ''
        with patch('coordination.recherche.construire_fiches'):
            res = s.mettre_en_ligne(self.base, executer=lambda *a, **k: Fini(), envoyer=lambda plan: {'ok': False, 'texte': 'Envoi refusé'})
        self.assertFalse(res['ok']);self.assertIn('Envoi refusé', res['resume'])

    def test_non_envoyes_et_impact(self):
        from coordination import historique_site
        with c.connecter(self.base) as db:
            historique_site.assurer(db)  # déclencheurs de l'historique, comme sur la vraie base
        envoi = Path(self.base).with_name('envoi.json')
        with patch.object(s, 'ENVOI', envoi):
            envoi.write_text(json.dumps({'le': '2999-01-01T00:00:00+00:00', 'adresse': 'https://x'}))
            s.publier('/plateaux-aperitifs/', self.base)
            self.assertEqual(s.non_envoyes(self.base), {'nombre': 0, 'depuis': '2999-01-01T00:00:00+00:00'})  # tout envoyé après
            envoi.write_text(json.dumps({'le': '2000-01-01T00:00:00+00:00', 'adresse': 'https://x'}))
            self.assertGreaterEqual(s.non_envoyes(self.base)['nombre'], 1)  # changement fait depuis l'envoi
        pages = {p['route']: p for p in s.pages(self.base)}
        enfant = next(p for p in pages.values() if p['etat'] == 'en_ligne' and p['parent'] and pages.get(p['parent'], {}).get('etat') == 'en_ligne')
        i = s.impact(enfant['parent'], chemin=self.base)
        self.assertGreaterEqual(i['sous_pages'], 1)
        self.assertEqual(s.etat_page(enfant['route'], self.base)['action'], 'retirer')
        s.retirer(enfant['route'], self.base)
        e = s.etat_page(enfant['route'], self.base)
        self.assertEqual((e['etat'], e['libelle'], e['action']), ('retiree', 'Masquée', 'publier'))
        with self.assertRaises(ValueError):
            s.etat_page('/inconnue/', self.base)

    def test_publication_nomme_les_changements_et_suit_la_ci(self):
        from coordination import historique_site
        with c.connecter(self.base) as db:
            historique_site.assurer(db)
        s.ENVOI.write_text(json.dumps({'le': '2000-01-01T00:00:00+00:00', 'adresse': 'https://lbt-staging.pages.dev'}))
        route = next(p['route'] for p in s.pages(self.base) if p['etat'] == 'en_ligne' and p['route'] != '/')
        s.retirer(route, self.base)
        class Run:
            returncode, stdout = 0, json.dumps([{'status': 'in_progress', 'conclusion': '', 'createdAt': '2026-11-23T12:00:00Z', 'url': 'https://ci'}])
        with patch.dict(s._CI, le=0.0):
            self.assertEqual(s.ci_staging(executer=lambda *a, **k: Run())['etat'], 'en_cours')
        with patch.object(s, 'ci_staging', return_value=None):
            pub = s.publication(self.base)
        self.assertGreaterEqual(pub['nombre'], 1)
        self.assertIn({'quoi': 'Masquée', 'page': route}, [{'quoi': x['quoi'], 'page': x['page']} for x in pub['changements']])
        appels = []
        with patch.dict(s._CI, le=0.0, valeur={'etat': 'ok'}, en_cours=False):  # rendu d'une page : jamais d'attente
            self.assertEqual(s.ci_staging(executer=lambda *a, **k: appels.append(1) or Run(), attendre=False), {'etat': 'ok'})
        class Rate:
            returncode, stdout = 1, ''
        with patch.dict(s._CI, le=0.0):
            self.assertIsNone(s.ci_staging(executer=lambda *a, **k: Rate()))

    def test_envoyer_staging_sans_supabase_ne_fait_rien(self):
        with patch('coordination.supabase_web.ENV', Path(self.base).with_name('absent.env')):
            res = s.envoyer_staging({'pages': []}, executer=lambda *a, **k: self.fail('aucune commande attendue'))
        self.assertTrue(res['ok']);self.assertIn('non configuré', res['texte'])


class SitePilotageLot2Tests(SitePilotageTests):
    """Création de pages et d'articles, textes à revoir, photo d'un plateau (13 novembre 2026)."""
    test_retirer_puis_publier = test_modifier_une_page = test_plateau_corrige_puis_retire = None
    test_publier_une_page_optionnelle = test_rouvrir_une_page_fusionnee = test_mise_en_ligne_rend_le_resultat_de_la_recette = None
    test_mise_en_ligne_envoie_le_plan_si_tout_est_vert = test_mise_en_ligne_rien_ne_part_si_la_recette_echoue = None
    test_envoi_refuse_rend_la_mise_en_ligne_rouge = test_envoyer_staging_sans_supabase_ne_fait_rien = None
    test_non_envoyes_et_impact = test_publication_nomme_les_changements_et_suit_la_ci = None

    def test_creer_une_page_puis_un_article(self):
        route = s.creer_page('page', 'Plateau pot de départ', '/plateaux-aperitifs/', 'plateau pot de depart', self.base)
        self.assertEqual(route, '/plateaux-aperitifs/plateau-pot-de-depart/')
        self.assertEqual(self.etat(route), 'retiree');self.assertNotIn(route, self.routes_publiees())  # non publiée à la création
        plan = json.loads(self.plan.read_text())
        self.assertTrue(any(l['depart'] == '/plateaux-aperitifs/' and l['arrivee'] == route and l['ancre'] == 'Plateau pot de départ' for l in plan['liens']))
        s.publier(route, self.base);self.assertIn(route, self.routes_publiees())
        with self.assertRaises(ValueError):
            s.creer_page('page', 'Plateau pot de départ', '/plateaux-aperitifs/', chemin=self.base)  # adresse déjà prise
        with self.assertRaises(ValueError):
            s.creer_page('page', 'Une page', '/inconnue/', chemin=self.base)
        article = s.creer_page('article', 'Réussir un brunch d’été', chemin=self.base)
        self.assertEqual(article, '/guides/reussir-un-brunch-d-ete/')
        self.assertEqual(s.page(article, self.base)['gabarit'], 'GuidePage')

    def test_textes_a_revoir(self):
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'description': 'Commandez en ligne avant minuit.', 'chapo': 'Un chapô.', 'bloc': [], 'texte': [], 'faq': ''}, self.base)
        p = s.page(route, self.base)
        par_type = lambda t: [(a['champ'], a['raison']) for a in p['alertes'] if a['type'] == t]
        self.assertEqual([c for c, _r in par_type('coherence')], ['Description dans Google'])
        self.assertIn(('Texte « Bien choisir »', 'texte à écrire'), par_type('contenu'))
        self.assertEqual(par_type('seo'), [('Description dans Google', '32 caractères : trop courte pour donner envie de cliquer')])
        ligne = next(x for x in s.vue(self.base)['groupes'] for x in x[1] if x['route'] == route)
        self.assertTrue(ligne['a_corriger']);self.assertEqual(ligne['types_probleme'][:2], ['contenu', 'coherence'])

    def test_problemes_seo_et_doublons(self):
        p = {'gabarit': 'PillarPage', 'etat': 'en_ligne', 'h1': 'H', 'title': 'T' * 61, 'description': 'D' * 161}
        raisons = [(a['type'], a['champ']) for a in s.problemes(p, {'chapo': 'C', 'textes': []}, set(), [], {'title': set(), 'description': set(), 'h1': {'H'}})]
        self.assertEqual(raisons, [('seo', 'Titre dans Google'), ('seo', 'Description dans Google'), ('seo', 'Titre de la page (H1)')])
        legale = s.problemes({'gabarit': 'LegalPage', 'etat': 'en_ligne', 'h1': 'H', 'title': 'T', 'description': 'D' * 100}, {}, set(), [''])
        self.assertEqual([(a['type'], a['raison']) for a in legale], [('contenu', 'texte à fournir par La Belle Table')])

    def test_corrections_avant_apres(self):
        # Tout passe par le devis (17 novembre 2026) : phrases réécrites à la main d'abord, règles simples ensuite.
        self.assertEqual(s.corriger('Commandez en ligne ou demandez un devis.'), 'Demandez un devis.')
        self.assertEqual(s.corriger('Faut-il commander en ligne ou demander un devis ?'), 'Comment commander ?')
        self.assertEqual(s.corriger('La commande en ligne est accessible 24 h/24.'), 'La commande sur devis est accessible 24 h/24.')
        self.assertEqual(s.corriger('Commandez en ligne avant minuit.'), 'Demandez un devis avant minuit.')
        self.assertEqual(s.corriger('Vous pouvez commander en ligne.'), 'Vous pouvez demander un devis.')
        self.assertTrue(all(not any(m.search(v) for m, _r in s.ALERTES) for v in s.PHRASES_DEVIS.values()))
        self.assertEqual(s.corriger('Traiteur Antibes : commande en ligne | La Belle Table'), 'Traiteur Antibes : livraison et devis | La Belle Table')
        gauche, droite = s.ecart('Commandez en ligne ou demandez un devis.', 'Commandez par téléphone ou demandez un devis.')
        self.assertIn('<del>en ligne</del>', gauche);self.assertIn('<ins>par téléphone</ins>', droite)
        seg = s.segments({'champs': [{'avant': 'Votre plateau de fromage en ligne, livré fermé.', 'apres': 'Votre plateau de fromage, livré fermé.'}]})
        self.assertEqual(seg['retires'][0]['t'], 'en ligne');self.assertIn('fromage en ligne, livré', seg['retires'][0]['c'])
        self.assertIn('fromage, livré', seg['reperes'][0]['c'])  # retrait seul : repère autour de sa place dans la page « après »
        plan = s.plan_corrige({'pages': [{'route': '/x/', 'description': 'a', 'contenu': {'textes': [{'titre': 'T', 'texte': 'b'}]}}]},
                              [{'route': '/x/', 'champs': [{'cle': 'description', 'apres': 'A'}, {'cle': 'texte:T', 'apres': 'B'}, {'cle': 'faq', 'apres': 'Q : q ?\nR : r.'}]}])
        self.assertEqual((plan['pages'][0]['description'], plan['pages'][0]['contenu']['textes'][0]['texte'], plan['pages'][0]['contenu']['faq'][0]['question']), ('A', 'B', 'q ?'))
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'description': 'Commandez en ligne avant minuit.', 'chapo': 'Un chapô <b>.', 'bloc': [], 'texte': [], 'faq': ''}, self.base)
        with patch.object(s, 'CORRECTIONS', self.base.parent / 'corrections.json'):
            props = s.preparer_corrections(self.base)
            self.assertEqual([p['route'] for p in props], [route])
            self.assertEqual(s.page(route, self.base)['description'], 'Commandez en ligne avant minuit.')  # rien n'est appliqué avant validation
            faites, ignorees = s.valider_corrections([route], self.base)
            self.assertEqual((faites, ignorees), ([route], []))
            self.assertEqual(s.page(route, self.base)['description'], 'Demandez un devis avant minuit.')
            self.assertEqual(s.corrections()['pages'], [])

    def test_changements_lisibles(self):
        prop = {'champs': [{'cle': 'texte:Bien choisir', 'nom': 'Bien choisir', 'avant': '## Prévoir\n\nUne phrase. La commande en ligne est ouverte 24 h/24.', 'apres': '## Prévoir\n\nUne phrase. La commande est ouverte 24 h/24.'},
                           {'cle': 'faq', 'nom': 'Questions fréquentes', 'avant': 'Q : Peut-on commander ?\nR : Oui, commandez en ligne.', 'apres': 'Q : Peut-on commander ?\nR : Oui, commandez par téléphone ou par devis.'},
                           {'cle': 'description', 'nom': 'Description dans Google', 'avant': 'Commandez en ligne avant minuit.', 'apres': 'Commandez avant minuit.'}]}
        l = s.changements(prop)
        self.assertEqual([c['ou'] for c in l], ['Texte « Bien choisir » › Prévoir', 'Question fréquente « Peut-on commander ? »', 'Description dans Google'])
        self.assertEqual(l[0]['gauche'], 'La commande<del> en ligne</del> est ouverte 24 h/24.')  # la phrase seule, sans la précédente
        self.assertEqual(l[1]['droite'], 'Oui, commandez <ins>par téléphone ou par devis</ins>.')
        self.assertTrue(l[2]['google']);self.assertIsNone(l[0]['ajout']);self.assertIn('La commande est ouverte', l[0]['repere']['c'])

    def test_photo_d_un_plateau(self):
        import os, struct, zlib

        def png(l, h):  # PNG valide, bruit (incompressible : assez lourd)
            brut = b''.join(b'\x00' + os.urandom(l * 3) for _ in range(h))
            bloc = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
            return b'\x89PNG\r\n\x1a\n' + bloc(b'IHDR', struct.pack('>IIBBBBB', l, h, 8, 2, 0, 0, 0)) + bloc(b'IDAT', zlib.compress(brut)) + bloc(b'IEND', b'')
        self.assertEqual(s.dimensions(png(900, 1200)), (900, 1200))
        with patch.object(s, 'DONNEES_LBT', self.base.parent / 'lbt'), patch.object(s, 'RELIEF', self.base.parent / 'relief'):
            with self.assertRaises(ValueError):
                s.changer_photo('le-jardin-a-partager', 'photo.gif', b'x' * 30000, self.base, lancer=False)
            with self.assertRaises(ValueError):
                s.changer_photo('le-jardin-a-partager', 'p.png', png(400, 400), self.base, lancer=False)
            bonne = png(900, 1200)
            relatif = s.changer_photo('le-jardin-a-partager', 'Jardin.PNG', bonne, self.base, lancer=False)
            self.assertTrue((self.base.parent / 'lbt' / relatif).is_file())
            jardin = next(p for p in json.loads(self.plan.read_text())['produits'] if p['id'] == 'le-jardin-a-partager')
            self.assertEqual(jardin['photo'], relatif)
            appels = []

            class Ok:
                returncode, stdout, stderr = 0, '', ''
            self.assertTrue(s.calculer_relief('le-jardin-a-partager', Path('x.png'), executer=lambda cmd, **k: appels.append(cmd[1]) or Ok()))
            self.assertEqual([Path(a).name for a in appels], ['analyser.py', 'decouper.py', 'calques.py', 'publier.py'])
            self.assertEqual(s.etat_relief('le-jardin-a-partager')['statut'], 'fait')


if __name__ == '__main__':
    unittest.main()
