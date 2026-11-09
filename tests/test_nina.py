import json
import time
import unittest
from unittest.mock import patch

from coordination import cerveau, nina
from tests.test_referentiel import ConstructionTests


class ChiffresTests(unittest.TestCase):
    def test_nombres_absents_signales(self):
        dossier = '{"volume": 9900, "kd": 33.0, "prix": "1 300"}'
        self.assertEqual(nina.chiffres_non_retrouves('Volume 9 900, KD 33, 1300 recherches, 3 pages, 12 000 visites', dossier), ['12 000'])
        self.assertEqual(nina.chiffres_non_retrouves('Rien de chiffré.', dossier), [])


class NinaTests(ConstructionTests):
    def setUp(self):
        super().setUp()
        patcher = patch.object(cerveau, 'BASE', self.base);patcher.start();self.addCleanup(patcher.stop)

    def test_aiguillage(self):
        self.assertIn(('plan_page', {'route': '/plateaux-aperitifs/'}), nina.aiguiller('Que mettre sur /plateaux-aperitifs/ ?', self.base))
        appels = nina.aiguiller('Quels mots-clés pour la page plateaux et apéritifs ?', self.base)
        self.assertIn(('plan_page', {'route': '/plateaux-aperitifs/'}), appels)
        self.assertIn(('orphelines', {}), nina.aiguiller('Y a-t-il des pages orphelines ?', self.base))
        self.assertIn(('concurrent_sans_page', {'domaine': 'firmin-traiteur.com', 'limite': 25}), nina.aiguiller('Que fait Firmin que nous ne faisons pas ?', self.base))
        self.assertTrue(nina.aiguiller('Bonjour, une idée ?', self.base))  # jamais vide
        self.assertIn(('orphelines', {}), nina.aiguiller('Des pages sans aucun lien entrant ?', self.base))
        self.assertIn(('ancres_vers', {'route': '/plateaux-aperitifs/'}), nina.aiguiller('Quelles ancres vers /plateaux-aperitifs/ ?', self.base))
        self.assertIn(('liens_hors_silo', {}), nina.aiguiller('Des liens relient-ils deux silos ?', self.base))
        self.assertIn(('audit_site', {}), nina.aiguiller('Quelles pages ont un title dupliqué ?', self.base))
        placement = nina.aiguiller('Mon mot clé principal, je le mets combien de fois sur la page ?', self.base)  # question générale : règles + une vraie page en exemple
        self.assertIn(('regles', {}), placement);self.assertIn(('plan_page', {'route': nina.page_exemple(self.base)}), placement);self.assertIsNotNone(nina.page_exemple(self.base))
        piliers = nina.aiguiller('Quels sont les piliers ?', self.base)  # vision comprise, avec le statut des silos
        self.assertIn(('pages', {'niveau': 'Pilier'}), piliers);self.assertIn(('silos', {}), piliers)

    def test_consigne_donne_les_decisions_et_le_classement_par_phase(self):
        from coordination import referentiel
        self.assertIn("- aucune", nina.consigne('Les piliers ?', 'dossier'))
        referentiel.decider('consigne', 'maillage', {'texte': 'Lier la FAQ depuis le contenu.'}, chemin=self.base);referentiel.construire(self.base)
        texte = nina.consigne('Les piliers ?', 'dossier')
        self.assertIn('- Lier la FAQ depuis le contenu.', texte);self.assertIn('Phase 1 d', texte)

    def test_filtres_chiffres(self):
        q = 'quels mots cles a intention transactionnelle et faible kd moins de 20 ont plus de 500 recherches par mois'
        self.assertEqual(nina.filtres_mots_cles(q), {'intention': 'Transactional', 'kd_max': 19, 'volume_min': 500})
        self.assertEqual(nina.filtres_mots_cles('kd au plus 30 et au moins 1 300 recherches'), {'kd_max': 30, 'volume_min': 1300})
        self.assertEqual(nina.filtres_mots_cles('quelles pages pour le brunch'), {})
        self.assertEqual(nina.chiffres_non_retrouves('Audit des 27 et 28 octobre 2026.', 'rien' + nina.DATES), [])

    def test_dossier_partage(self):
        resultats = [{'outil': 'gros', 'parametres': {}, 'resultat': 'x' * 40000}, {'outil': 'rechercher', 'parametres': {}, 'resultat': 'utile ' * 200}]
        texte = nina.dossier(resultats)
        self.assertLessEqual(len(texte), nina.MAX_DOSSIER);self.assertIn('utile ' * 200, texte);self.assertIn('[tronqué]', texte)

    def test_reponse_et_second_tour(self):
        appels = []

        def faux(texte):
            appels.append(texte)
            if len(appels) == 1:
                return {'reponse': 'Le pilier vise « plateau apéritif » (2400 recherches).', 'sources': ['plan_page /plateaux-aperitifs/'], 'donnees_manquantes': [],
                        'outils_supplementaires': [{'outil': 'orphelines', 'parametres_json': '{}'}, {'outil': 'inconnu', 'parametres_json': '{}'}]}, {'input_tokens': 10, 'output_tokens': 2}
            return {'reponse': 'Réponse finale : 2400 recherches, 99999 inventées.', 'sources': [], 'donnees_manquantes': ['Search Console'], 'outils_supplementaires': []}, {'input_tokens': 5, 'output_tokens': 1}
        r = nina.repondre('Que mettre sur /plateaux-aperitifs/ ?', faux, self.base)
        self.assertEqual(len(appels), 2);self.assertIn('Deuxième tour', appels[1]);self.assertIn('Search Console', appels[0])
        self.assertIn({'outil': 'orphelines', 'parametres': {}}, r['appels']);self.assertNotIn('inconnu', json.dumps(r['appels']))
        self.assertIn('mots_cles(volume_min=0', appels[0]);self.assertIn('plan_page(route)', appels[0])  # noms de paramètres exacts
        self.assertEqual(r['chiffres_non_retrouves'], ['99999']);self.assertEqual(r['usage'], {'input_tokens': 15, 'output_tokens': 3})

    def test_echange_enregistre_et_une_question_a_la_fois(self):
        faux = lambda texte: ({'reponse': 'Ok.', 'sources': [], 'donnees_manquantes': [], 'outils_supplementaires': []}, {'input_tokens': 1, 'output_tokens': 1})
        nina.demander('Quelles pages sont orphelines ?', faux)
        for _ in range(50):
            if nina.echanges()[0]['statut'] != 'en_cours':
                break
            time.sleep(0.05)
        e = nina.echanges()[0];self.assertEqual((e['statut'], e['reponse'], e['tokens']), ('fait', 'Ok.', 2))
        with self.assertRaises(ValueError):
            nina.demander('court')

    def attendre(self, ident):
        for _ in range(100):
            e = nina.echange(ident)
            if e['statut'] != 'en_cours':
                return e
            time.sleep(0.05)
        self.fail('réponse jamais terminée')

    def test_suivi_en_direct_garder_et_avis(self):
        def faux(texte):
            if 'Deuxième tour' in texte:
                return {'reponse': 'Finale : 2400.', 'bonnes_pratiques': 'Title et H1, puis 2 à 4 fois dans le texte.', 'sources': ['plan_page /plateaux-aperitifs/'], 'donnees_manquantes': [], 'outils_supplementaires': []}, {'input_tokens': 3, 'output_tokens': 1}
            return {'reponse': 'Brouillon.', 'sources': [], 'donnees_manquantes': [], 'outils_supplementaires': [{'outil': 'orphelines', 'parametres_json': '{}'}]}, {'input_tokens': 1, 'output_tokens': 1}
        e = self.attendre(nina.demander('Que mettre sur /plateaux-aperitifs/ ?', faux))
        etapes = [x['etape'] for x in e['journal']]
        self.assertEqual(etapes[:2], ['recue', 'aiguillage']);self.assertIn('outil', etapes);self.assertEqual(etapes[-2:], ['verification', 'fait'])
        self.assertEqual([x.get('tour') for x in e['journal'] if x['etape'] == 'redaction'], [1, 2]);self.assertIn('complement', etapes)
        self.assertEqual([p['nom'] for p in nina.parcours(e)], ['Question reçue', 'Aiguillage', 'Outils consultés', 'Rédaction Codex', 'Second tour', 'Vérification', 'Réponse prête'])
        self.assertTrue(all(p['etat'] == 'fait' for p in nina.parcours(e)))
        direct = nina.en_direct(e);phases = {p['etape']: p for p in direct['phases']}
        self.assertEqual([p['titre'] for p in direct['phases'] if p['etape'] == 'redaction'], ['Rédaction par Codex', 'Second tour de rédaction'])
        self.assertEqual([o['outil'] for o in phases['complement']['outils']], ['orphelines']);self.assertEqual(phases['complement']['outils'][0]['libelle'], 'Pages orphelines')
        self.assertTrue(all(p['etat'] == 'fait' for p in direct['phases']))
        self.assertEqual([o['libelle'] for o in nina.outils_utilises(e)][-1], 'Pages orphelines')
        self.assertEqual(nina.precision({'porte': 'terre', 'volume_min': 210, 'limite': 25, 'pertinence': 'pertinent'}), 'porte « terre » · volume ≥ 210 · pertinents')
        self.assertEqual((nina.resultats('0 élément(s)'), nina.resultats('1 résultats'), nina.resultats('14 élément(s)')), ('aucun résultat', '1 résultat', '14 résultats'))
        # En cours : l'étape ouverte par le dernier événement est « en cours », la suite à venir.
        partiel = {**e, 'statut': 'en_cours', 'journal': e['journal'][:etapes.index('redaction') + 1]}
        self.assertEqual([p['etat'] for p in nina.parcours(partiel)][:5], ['fait', 'fait', 'fait', 'en_cours', 'futur'])
        vivant = nina.en_direct(partiel);self.assertEqual(vivant['titre'], 'Nina rédige sa réponse');self.assertEqual(vivant['phases'][-1]['etat'], 'en_cours')
        nina.garder(e['id']);nina.donner_avis(e['id'], 'utile', '  très   clair ')
        e = nina.echange(e['id']);self.assertTrue(e['gardee']);self.assertEqual((e['avis'], e['remarque']), ('utile', 'très clair'))
        self.assertEqual(nina.echanges()[0]['id'], e['id'])  # gardée : en tête
        md = nina.markdown(e);self.assertIn('# Que mettre sur /plateaux-aperitifs/ ?', md);self.assertIn('Finale : 2400.', md);self.assertIn('Avis : Utile (très clair)', md);self.assertIn('## Outils consultés', md);self.assertIn('Bonne pratique SEO générale', md);self.assertEqual(e['bonnes_pratiques'], 'Title et H1, puis 2 à 4 fois dans le texte.')
        self.assertEqual(e['chiffres_non_retrouves'], [])  # la bonne pratique n'est pas vérifiée contre les données;self.assertIn('- Pages orphelines', md)
        with self.assertRaises(ValueError):
            nina.donner_avis(e['id'], 'genial')
        with self.assertRaises(ValueError):
            nina.garder('inconnue')

    def test_ancienne_base_completee(self):
        with cerveau.connecter(self.base) as db:
            db.execute('DROP TABLE IF EXISTS nina_echange');db.execute(nina.TABLE)
            db.execute("INSERT INTO nina_echange(id, question, statut, reponse, debut, fin) VALUES('ancienne', 'Question d avant ?', 'fait', 'Ok.', '2026-11-01T10:00:00+00:00', '2026-11-01T10:01:00+00:00')")
        e = nina.echange('ancienne');self.assertEqual((e['journal'], e['gardee'], e['duree_s']), ([], False, 60))
        self.assertTrue(all(p['etat'] == 'fait' for p in nina.parcours(e)))


if __name__ == '__main__':
    unittest.main()
