from datetime import date, timedelta
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import google_seo as g

AUJOURD_HUI = date(2026, 11, 4)


class JourFige(date):
    """`date.today()` ramené à AUJOURD_HUI : les fenêtres glissantes du connecteur tombent sur les données de l'essai."""
    @classmethod
    def today(cls):
        return AUJOURD_HUI


class FauxGoogle:
    """Répond comme les API Search Console et GA4, à partir de lignes fabriquées ; note chaque appel."""

    def __init__(self, lignes, sessions=None):
        self.lignes, self.sessions, self.appels = lignes, sessions or [], []

    def __call__(self, methode, url, corps=None):
        self.appels.append((methode, url, corps))
        if url.endswith('/sitemaps'):
            return {'sitemap': [{'path': 'https://labelle-table.com/sitemap.xml', 'errors': '0', 'warnings': '1', 'contents': [{'submitted': '12', 'indexed': '9'}]}]}
        if 'analyticsdata' in url:
            if corps.get('dimensions'):
                return {'rows': [{'dimensionValues': [{'value': d.replace('-', '')}, {'value': p}, {'value': 'Organic Search'}], 'metricValues': [{'value': str(s)}, {'value': str(s // 2)}, {'value': '1'}]}
                                 for d, p, s in self.sessions if corps['dateRanges'][0]['startDate'] <= d <= corps['dateRanges'][0]['endDate']]}
            return {'rows': [{'metricValues': [{'value': '321'}]}]}
        debut, fin = corps['startDate'], corps['endDate']
        dans = [l for l in self.lignes if debut <= l[0] <= fin]
        if corps['dimensions'] == []:
            return {'rows': [{'clicks': sum(l[3] for l in dans), 'impressions': sum(l[4] for l in dans)}]}
        if corps['dimensions'] == ['date']:
            jours = sorted({l[0] for l in dans})
            return {'rows': [{'keys': [j], 'clicks': sum(l[3] for l in dans if l[0] == j), 'impressions': sum(l[4] for l in dans if l[0] == j), 'ctr': 0.01, 'position': 9.0} for j in jours]}
        depart = corps['startRow'];lot = dans[depart:depart + corps['rowLimit']]  # comme Google : la taille demandée
        return {'rows': [{'keys': [l[0], l[1], l[2]], 'clicks': l[3], 'impressions': l[4], 'ctr': l[3] / max(l[4], 1), 'position': l[5]} for l in lot]}


def jour(n):
    return (AUJOURD_HUI - timedelta(days=n)).isoformat()


class ConnecteurTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup);self.base = Path(tmp.name) / 'cerveau.sqlite'
        self.config = {'gsc_site': 'sc-domain:labelle-table.com', 'ga4_propriete': '123', 'cle': Path(tmp.name) / 'cle.json'}
        lignes = []
        for n in range(2, 60):
            lignes.append((jour(n), 'plateau apero', 'https://labelle-table.com/plateaux-aperitifs/', 2 if n < 30 else 10, 100, 12.0))
            lignes.append((jour(n), 'traiteur monaco', 'https://labelle-table.com/traiteur-monaco/', 1, 40, 6.0))
            lignes.append((jour(n), 'traiteur monaco', 'https://labelle-table.com/', 1, 40, 7.0))  # deux pages sur la même requête
            if n < 30:
                lignes.append((jour(n), 'buffet mariage', 'https://labelle-table.com/mariage/', 0, 5, 30.0))  # requête nouvelle
            else:
                lignes.append((jour(n), 'brunch dimanche', 'https://labelle-table.com/brunch/', 0, 5, 25.0))  # requête perdue
        self.google = FauxGoogle(lignes, sessions=[(jour(3), '/plateaux-aperitifs/?utm=x', 12)])
        self.client = g.Client(self.google, self.config)

    def test_lecture_minimale(self):
        with patch.object(g, 'date', JourFige):
            r = g.tester(self.client)
        self.assertEqual(r['analytics']['sessions_28_jours'], 321);self.assertGreater(r['search_console']['impressions'], 0)
        self.assertIn('sc-domain%3Alabelle-table.com', self.google.appels[0][1])  # le site est encodé dans l'URL

    def test_collecte_paginee_idempotente(self):
        debut, fin = AUJOURD_HUI - timedelta(days=10), AUJOURD_HUI - timedelta(days=2)
        with patch.object(g, 'LIGNES_PAR_APPEL', 2):
            n = g.collecter_gsc(self.client, debut, fin, self.base)
        self.assertEqual(n, 9 * 4);self.assertGreater(sum(1 for a in self.google.appels if a[2] and a[2].get('startRow', 0) > 0), 3)  # pages de 2 lignes
        with patch.object(g, 'LIGNES_PAR_APPEL', 2):
            g.collecter_gsc(self.client, debut, fin, self.base)  # rejouée : rien en double
        with g._db(self.base) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM gsc_ligne').fetchone()[0], 36)
            self.assertEqual(db.execute("SELECT DISTINCT route FROM gsc_ligne WHERE page LIKE '%monaco/'").fetchone()[0], '/traiteur-monaco/')
            self.assertEqual(db.execute('SELECT count(*) FROM gsc_total').fetchone()[0], 9)
        self.assertEqual(g.collecter_ga4(self.client, debut, fin, self.base), 1)
        with g._db(self.base) as db:
            self.assertEqual(tuple(db.execute('SELECT route, sessions FROM ga4_page').fetchone()), ('/plateaux-aperitifs/', 12))

    def test_historique_mois_par_mois_puis_quotidien(self):
        r = g.historique(self.client, AUJOURD_HUI, self.base)
        self.assertEqual(r['search_console'], 58 * 4);self.assertEqual(r['sitemaps'], 1)
        mois = {a[2]['startDate'][:7] for a in self.google.appels if a[2] and a[2].get('dimensions') == ['date']}
        self.assertEqual(len(mois), 17)  # 16 mois d'historique et le mois en cours
        self.assertEqual(g.quotidien(self.client, AUJOURD_HUI, self.base)['search_console'], 5 * 4)

    def test_detecteurs(self):
        g.historique(self.client, AUJOURD_HUI, self.base)
        d = g.detecteurs(jours=28, chemin=self.base, impressions_min=30)
        self.assertIn('plateau apero', [o['requete'] for o in d['opportunites']])  # position 12 : à portée de la première page
        self.assertEqual(d['baisses'][0]['route'], '/plateaux-aperitifs/')  # 10 clics par jour, puis 2
        self.assertEqual([c['requete'] for c in d['cannibalisation']], ['traiteur monaco'])
        self.assertIn('buffet mariage', [r['requete'] for r in d['requetes_nouvelles']]);self.assertIn('brunch dimanche', [r['requete'] for r in d['requetes_perdues']])
        self.assertIn('erreur', g.detecteurs(chemin=Path(self.base).with_name('vide.sqlite')))

    def test_mesure_a_7_14_21_jours(self):
        g.historique(self.client, AUJOURD_HUI, self.base)
        g.noter_modification('/plateaux-aperitifs/', 'title', 'Nouveau title', AUJOURD_HUI - timedelta(days=40), chemin=self.base)
        g.noter_modification('https://labelle-table.com/traiteur-monaco', 'page', 'Publiée', AUJOURD_HUI - timedelta(days=10), chemin=self.base)
        mesures = {m['route']: m['mesures'] for m in g.mesurer_modifications(self.base)}
        # 10 clics par jour, puis 2 à partir de J+15 : la mesure doit le montrer, fenêtre par fenêtre.
        self.assertEqual([mesures['/plateaux-aperitifs/'][k]['clics'] for k in ('J-7', 'J+7', 'J+14', 'J+21')], [70, 70, 38, 14])
        self.assertEqual(mesures['/traiteur-monaco/']['J+14'], 'pas encore')

    def test_configuration_protegee(self):
        with TemporaryDirectory() as tmp:
            with patch.multiple(g, DOSSIER=Path(tmp), CONFIG=Path(tmp) / 'config.json'):
                with self.assertRaises(g.AccesGoogleAbsent):
                    g.configuration()
                (Path(tmp) / 'config.json').write_text(json.dumps({'cle': 'k.json', 'gsc_site': 'x'}))
                (Path(tmp) / 'k.json').write_text('{}');os.chmod(Path(tmp) / 'k.json', 0o644)
                with self.assertRaises(g.AccesGoogleAbsent):
                    g.configuration()  # clé lisible par d'autres : refusée
                os.chmod(Path(tmp) / 'k.json', 0o600);self.assertEqual(g.configuration()['gsc_site'], 'x')


if __name__ == '__main__':
    unittest.main()


class PlanificationTests(unittest.TestCase):
    def test_une_collecte_par_jour_et_seulement_si_configure(self):
        from datetime import datetime
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / 'cerveau.sqlite'
            with patch.multiple(g, CONFIG=Path(tmp) / 'config.json'), patch.object(g.cerveau, 'BASE', base):
                self.assertFalse(g.planifier(datetime(2026, 11, 4, 9)))  # pas d'accès : rien
                (Path(tmp) / 'config.json').write_text('{}')
                lances = []

                class Faux:
                    def __init__(self, target, **_):lances.append(target)
                    def start(self):pass
                self.assertFalse(g.planifier(datetime(2026, 11, 4, 6), Faux))  # avant 7 h : rien
                self.assertTrue(g.planifier(datetime(2026, 11, 4, 9), Faux));self.assertEqual(len(lances), 1)
                with patch.object(g, 'Client', side_effect=g.AccesGoogleAbsent('clé retirée')):
                    lances[0]()  # l'erreur est notée, pas levée
                self.assertEqual(g.etat(base)['derniere_erreur'], 'AccesGoogleAbsent : clé retirée')
                self.assertFalse(g.planifier(datetime(2026, 11, 4, 15), Faux))  # déjà fait aujourd'hui
