import json
import unittest

from coordination import outils_seo as o, referentiel as r
from tests.test_referentiel import ConstructionTests


class PertinenceTests(unittest.TestCase):
    def test_trois_niveaux(self):
        self.assertEqual(r.pertinence('nimporte quoi', True)[0], 'place')
        self.assertEqual(r.pertinence('plateau apero', False), ('pertinent', 'vocabulaire du métier'))
        self.assertEqual(r.pertinence('livraison monaco', False), ('pertinent', 'zone livrée'))
        self.assertEqual(r.pertinence('apero dinatoire en tete a tete', False)[0], 'pertinent')  # vraie expression, pas du bruit
        for mot, motif in [('restaurant gastronomique', 'restaurant'), ('traiteur paris', 'ville hors zone'), ('livraison leclerc', 'enseigne'),
                           ('tout bon traiteur', 'marque concurrente'), ('plat prepare', 'vocabulaire trop général'), ('pre catelan', 'aucun mot du métier'),
                           ('aperitif aperitif', 'mot répété (bruit d’export)'), ('catering and catering', 'mot répété (bruit d’export)'),
                           ('super u catalogue traiteur', 'enseigne'), ('catalogue u traiteur', 'enseigne')]:
            self.assertEqual(r.pertinence(mot, False), ('hors_sujet', motif), mot)


class OutilsTests(ConstructionTests):
    """Mêmes données miniatures que le référentiel ; chaque outil reçoit la base de test."""

    def test_plan_page_et_recherche(self):
        plan = o.plan_page('/plateaux-aperitifs/', chemin=self.base)
        self.assertEqual(plan['page']['mot_cle'], 'plateau apéritif')
        self.assertIn(('H2', 'Plateau Apéro'), [(m['emplacement'], m['texte']) for m in plan['mots_cles']])
        self.assertEqual([e['route'] for e in plan['enfants']][:1], ['/plateaux-aperitifs/plateau-apero/'])
        self.assertIn('/', [l['depart'] for l in plan['liens_entrants']]);self.assertEqual(plan['nombre_liens_entrants'], len(plan['liens_entrants']) + sum(l['nombre'] for l in plan['liens_entrants_globaux']))
        self.assertEqual(list(plan)[:3], ['page', 'mots_cles', 'enfants'])  # l'essentiel d'abord, avant d'éventuelles coupes
        self.assertEqual(o.plan_page('/inconnue/', chemin=self.base)['erreur'], 'page inconnue')
        self.assertEqual(o.trouver_page('planche charcuterie apéro', chemin=self.base)[0]['route'], '/plateaux-aperitifs/planche-charcuterie-apero/')

    def test_filtres_et_mots_cles(self):
        self.assertEqual([p['route'] for p in o.pages(statut='vision', chemin=self.base)], ['/buffets/'])
        self.assertEqual(o.pages(statut='Vision', chemin=self.base), o.pages(statut='vision', chemin=self.base))  # filtres tolérants
        self.assertTrue(o._meme('À terre', 'terre'));self.assertTrue(o._meme('Pilier', 'pilier'));self.assertFalse(o._meme('À bord', 'terre'))
        fiche = o.mot_cle('plateau aperitif', chemin=self.base)
        self.assertEqual(fiche['fiche']['volume'], 2400);self.assertEqual(len(fiche['mesures']), 2);self.assertTrue(fiche['ecarts'])
        self.assertIn('proches', o.mot_cle('zzz', chemin=self.base))
        silo = o.silos(chemin=self.base)[0]
        self.assertEqual(silo['pages'], (silo['phase_1'] or 0) + (silo['phase_2'] or 0) + (silo['sans_phase'] or 0))
        self.assertIsInstance(o.decisions_mots_cles(chemin=self.base), list)
        self.assertEqual(o._forme('plateaux repas'), o._forme('plateau repas'))
        tous = o.mots_cles(chemin=self.base)
        self.assertTrue(any(m['a_une_page'] for m in tous))
        self.assertFalse(any(m['a_une_page'] for m in o.mots_cles(sans_page=True, chemin=self.base)))

    def test_graphe(self):
        p = o.profondeur(chemin=self.base)
        self.assertEqual(p['profondeur']['/'], 0);self.assertEqual(p['profondeur']['/plateaux-aperitifs/'], 1)
        # Aucune page du jeu miniature ne lie ces deux pages : elles sont bien signalées inatteignables.
        self.assertEqual(p['inatteignables'], ['/plateaux-aperitifs/planche-charcuterie-apero/', '/plateaux-aperitifs/plateau-apero/'])
        orph = {x['route']: x for x in o.orphelines(chemin=self.base)}
        self.assertTrue(orph['/cgv/']['liee_par_menu_ou_pied'])  # liée seulement depuis le pied de page
        self.assertEqual(round(sum(x['score'] for x in o.pagerank(limite=100, chemin=self.base))), 100)
        self.assertEqual(o.liens_hors_silo(chemin=self.base)['contraires_a_la_regle'], [])

    def test_appel_unique_pour_l_agent(self):
        self.assertIn('outils', json.loads(o.appeler('inexistant')))
        self.assertIn('erreur', json.loads(o.appeler('pages', parametre_inconnu=1)))
        self.assertEqual(sorted(o.OUTILS), sorted(set(o.OUTILS)))


if __name__ == '__main__':
    unittest.main()
