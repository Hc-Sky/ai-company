import json
import shutil
import sqlite3
import unittest

from coordination import cerveau as c, historique_site as h, referentiel as r, site_pilotage as s
from tests import test_site_pilotage  # setUp seul ; importer la classe relancerait ses tests


class HistoriqueSiteTests(unittest.TestCase):
    """Historique du site : chaque décision consignée avec son avant et son après, retour à l'état d'avant, passé reconstitué."""

    setUp = test_site_pilotage.SitePilotageTests.setUp

    def lignes(self, **filtre):
        jours, total = h.liste(chemin=self.base, **filtre)
        return [x for _j, l in jours for x in l], total

    def texte_plan(self, route):
        page = next(p for p in json.loads(self.plan.read_text())['pages'] if p['route'] == route)
        return page

    def test_modification_consignee_lisible(self):
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'h1': 'Plateaux apéritifs livrés', 'bloc': ['Bien choisir'], 'texte': ['Vous pouvez demander un devis.']}, self.base)
        s.enregistrer_page(route, {'bloc': ['Bien choisir'], 'texte': ['Vous pouvez un devis.']}, self.base)
        lignes, total = self.lignes(route=route)
        self.assertEqual(total, 3)
        recent = lignes[0]
        self.assertEqual((recent['genre'], recent['action'], recent['page']), ('contenu', 'Modification', route))
        self.assertTrue(recent['heure'])
        self.assertIn('Modifié dans le back-office', recent['note'])
        detail = recent['details'][0]
        self.assertEqual(detail['champ'], 'Texte « Bien choisir »')
        self.assertIn('demander</del>', detail['gauche'])
        self.assertFalse(recent['suivants'])
        self.assertTrue(lignes[1]['suivants'] or lignes[1]['genre'] != 'contenu')
        # Filtres par famille.
        self.assertEqual({x['genre'] for x in self.lignes(famille='balises')[0]}, {'h1'})
        self.assertIn(route, dict(h.pages_concernees(self.base)))

    def test_retablir_remet_le_texte_et_le_consigne(self):
        route = '/plateaux-aperitifs/'
        s.enregistrer_page(route, {'bloc': ['Bien choisir'], 'texte': ['Vous pouvez demander un devis.']}, self.base)
        s.enregistrer_page(route, {'bloc': ['Bien choisir'], 'texte': ['Vous pouvez un devis.']}, self.base)
        perte = self.lignes(route=route)[0][0]
        h.retablir(perte['id'], self.base)
        textes = self.texte_plan(route)['contenu']['textes']
        self.assertEqual(textes[0]['texte'], 'Vous pouvez demander un devis.')
        lignes, total = self.lignes(route=route)
        self.assertEqual(total, 3)
        self.assertIn('Rétabli depuis l', lignes[0]['note'])
        self.assertIn('demander</ins>', lignes[0]['details'][0]['droite'])

    def test_retablir_une_creation_retire_la_decision(self):
        route = '/plateaux-aperitifs/planche-charcuterie-apero/'
        s.retirer(route, self.base)
        self.assertNotIn(route, {p['route'] for p in json.loads(self.plan.read_text())['pages'] if p['au_lancement']})
        creation = next(x for x in self.lignes(route=route)[0] if x['genre'] == 'publication')
        self.assertEqual(creation['action'], 'Création')
        self.assertEqual(creation['details'][0]['droite'], 'Masquée')
        h.retablir(creation['id'], self.base)
        self.assertIn(route, {p['route'] for p in json.loads(self.plan.read_text())['pages'] if p['au_lancement']})
        retrait = self.lignes(route=route)[0][0]
        self.assertEqual(retrait['action'], 'Retrait')
        self.assertIn('Rétabli depuis l', retrait['note'])
        with self.assertRaises(ValueError):
            h.retablir(999999, self.base)

    def test_aucun_chemin_n_echappe(self):
        """Une écriture SQL directe dans la table decision est consignée elle aussi (déclencheurs)."""
        r.decider('consigne', 'essai', 'avant', 'note', self.base)
        with c.connecter(self.base) as db:
            db.execute("UPDATE decision SET valeur=? WHERE genre='consigne' AND cle='essai'", (json.dumps('après'),))
            db.execute("UPDATE decision SET note='même valeur' WHERE genre='consigne' AND cle='essai'")
        lignes = [x for x in self.lignes()[0] if x['cle'] == 'essai']
        self.assertEqual([x['action'] for x in lignes], ['Modification', 'Création'])

    def test_reconstituer_depuis_les_sauvegardes(self):
        route = '/plateaux-aperitifs/'
        dossier = self.base.parent
        with c.connecter(self.base) as db:
            h.assurer(db)
            db.execute("DROP TRIGGER decision_historique_ajout");db.execute("DROP TRIGGER decision_historique_modif")
        r.decider('h1', route, 'Premier titre', 'Validé le 10.', self.base)
        shutil.copy(self.base, dossier / 'lbt.avant-a.sqlite')
        r.decider('h1', route, 'Deuxième titre', 'Modifié le 16.', self.base)
        shutil.copy(self.base, dossier / 'lbt.avant-b.sqlite')
        r.decider('h1', route, 'Titre sans demander', 'Modifié le 17.', self.base)
        with c.connecter(self.base) as db:
            db.execute('DELETE FROM decision_historique')
        n = h.reconstituer(self.base, h.sauvegardes(dossier))
        self.assertGreaterEqual(n, 3)
        lignes = [x for x in self.lignes(route=route)[0] if x['genre'] == 'h1']
        self.assertEqual([(x['action'], x['origine']) for x in lignes], [('Modification', 'reconstitution')] * 2 + [('Création', 'reconstitution')])
        self.assertEqual(json.loads(lignes[0]['avant']), 'Deuxième titre')
        self.assertEqual(lignes[0]['heure'], '')
        self.assertEqual(h.reconstituer(self.base, h.sauvegardes(dossier)), 0)  # une seule fois
        # Les déclencheurs reprennent la suite.
        r.decider('h1', route, 'Titre final', 'Modifié.', self.base)
        self.assertEqual(self.lignes(route=route)[0][0]['origine'], 'direct')

    def test_jour_lisible(self):
        self.assertEqual(h.jour_lisible('2026-11-17'), 'mardi 17 novembre 2026')


if __name__ == '__main__':
    unittest.main()
