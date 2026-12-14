"""Chaîne 3D : étapes dans l'ordre avec un faux exécuteur (jamais Object Capture ni Blender ici), échec arrêté et lisible,
chaîne interrompue, validation (copie dans modeles/, ancienne version gardée), refus motivé, fichiers servis et page."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import chaine3d as c, depot3d as d, portal as p, quota_codex
import tests.test_front as tf


class FauxOutils:
    """Crée les fichiers qu'aurait produits chaque outil ; peut échouer à une étape donnée."""

    def __init__(self, echoue=None):
        self.appels, self.echoue = [], echoue

    def __call__(self, cmd, stdout=None, stderr=None, timeout=None, cwd=None, env=None):
        outil = Path(cmd[1] if cmd[0] == 'swift' else cmd[3]).name
        self.appels.append((outil, cmd, env))
        stdout.write(f'sortie de {outil}\n')
        code = 1 if outil == self.echoue else 0
        if not code:
            if outil == 'video-vers-photos.swift':
                Path(cmd[2]).mkdir(parents=True)
            elif outil == 'reconstruire.swift':
                Path(cmd[3]).write_bytes(b'usdz')
            elif outil == 'vers_web.py':
                Path(cmd[6]).write_bytes(b'glb' * 1000);Path(cmd[8]).write_bytes(b'usdz' * 1000)
            else:
                Path(cmd[6]).write_bytes(b'\x89PNG')
        return type('R', (), {'returncode': code})()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for garde in [patch.object(d, 'DOSSIER', self.tmp / 'depots'), patch.object(c, 'MODELES', self.tmp / 'modeles'),
                      patch.object(c.platform, 'system', return_value='Darwin'), patch.object(c.shutil, 'which', return_value='/usr/bin/swift')]:
            garde.start();self.addCleanup(garde.stop)
        self.did = self.depot_pret()

    def depot_pret(self, pid='la-pause-gourmande'):
        depot = d.creer(pid, 'La Pause Gourmande', 'labo@exemple.fr', 45)
        def pret(x):
            x['etat'] = 'pret'
            x['videos'] = {t: {'etat': 'ok', 'taille': 4, 'recu': 4} for t in d.TOURS}
        d.modifier(depot['id'], pret)
        for t in d.TOURS:
            (d.DOSSIER / depot['id'] / f'{t}.mov').write_bytes(b'mov!')
        return depot['id']


class Chaine(Base):
    def test_quatre_etapes_dans_l_ordre(self):
        outils = FauxOutils()
        etat = c.traiter(self.did, outils)
        self.assertEqual(etat['chaine']['etat'], 'fini')
        self.assertEqual([a[0] for a in outils.appels], ['video-vers-photos.swift', 'reconstruire.swift', 'vers_web.py'] + ['mise_en_scene_lbt.py'] * 3)
        web = outils.appels[2][1]
        self.assertEqual(web[web.index('--taille-cm') + 1], '45')  # échelle réelle donnée par le labo
        self.assertIn('--usdz', web)
        self.assertEqual([a[1][7] for a in outils.appels[3:]], list(c.AMBIANCES))
        self.assertTrue(outils.appels[3][2]['SCAN3D_BIBLIOTHEQUE'].endswith('Scans 3D/bibliotheque'))
        self.assertTrue(all(e['etat'] == 'fini' for e in etat['chaine']['etapes'].values()))
        self.assertIn('sortie de reconstruire.swift', (d.DOSSIER / self.did / 'chaine.log').read_text())

    def test_echec_arrete_la_chaine(self):
        outils = FauxOutils(echoue='reconstruire.swift')
        etat = c.traiter(self.did, outils)
        self.assertEqual(etat['chaine']['etat'], 'echec')
        self.assertIn('Object Capture', etat['chaine']['erreur'])
        self.assertIn('sortie de reconstruire.swift', etat['chaine']['erreur'])
        self.assertEqual(len(outils.appels), 2)

    def test_hors_mac_ou_depot_incomplet(self):
        with patch.object(c.platform, 'system', return_value='Linux'):
            self.assertIn('Mac', c.traiter(self.did, FauxOutils())['chaine']['erreur'])
        autre = d.creer('la-pause-gourmande', 'La Pause Gourmande', None, 45)['id']
        self.assertIn('pas toutes validées', c.traiter(autre, FauxOutils())['chaine']['erreur'])

    def test_interrompue_puis_relancee(self):
        d.modifier(self.did, lambda x: x.update(chaine={'etat': 'en_cours', 'etape': 'modele', 'etapes': {}}))
        self.assertEqual(c.vue()[0]['chaine']['etat'], 'interrompue')  # aucun travailleur pour ce dépôt
        with patch.object(c, '_FILE') as file, patch.object(c.threading, 'Thread'):
            self.assertTrue(c.demarrer(self.did))
            self.assertFalse(c.demarrer(self.did))  # déjà dans la file
        file.put.assert_called_once_with(self.did)
        c._EN_COURS.discard(self.did)

    def test_validation_copie_et_garde_l_ancienne(self):
        with self.assertRaisesRegex(ValueError, 'pas terminée'):
            c.valider(self.did)
        c.traiter(self.did, FauxOutils())
        self.assertEqual(c.a_valider(), 1)
        c.valider(self.did, 'moi@exemple.fr')
        cible = c.MODELES / 'la-pause-gourmande'
        self.assertEqual(sorted(f.name for f in cible.iterdir()), ['creme.png', 'plateau.glb', 'plateau.usdz', 'riviera.png', 'version.json', 'yacht.png'])
        self.assertEqual(json.loads((cible / 'version.json').read_text())['depot'], self.did)
        self.assertEqual(c.a_valider(), 0)
        second = self.depot_pret()
        c.traiter(second, FauxOutils());c.valider(second)
        self.assertEqual(json.loads((cible / 'version.json').read_text())['depot'], second)
        self.assertEqual(len(list((c.MODELES / '.anciens').iterdir())), 1)

    def test_refus_motive_vu_par_le_labo(self):
        c.traiter(self.did, FauxOutils())
        with self.assertRaisesRegex(ValueError, 'motif'):
            c.refuser(self.did, ' ')
        c.refuser(self.did, 'Poignée coupée au tour haut')
        self.assertEqual(d.resume(d.lire(self.did))['validation'], {'decision': 'refuse', 'motif': 'Poignée coupée au tour haut'})

    def test_fichiers_servis_seulement_s_ils_sont_prevus(self):
        c.traiter(self.did, FauxOutils())
        self.assertEqual(c.fichier(self.did, 'yacht.png').name, 'yacht.png')
        for nom in ('depot.json', '../depot.json', 'chaine.log', 'bas.mov'):
            with self.assertRaises(ValueError):
                c.fichier(self.did, nom)


class Direct(Base):
    def test_avancement_en_cours_et_fini(self):
        dossier = d.DOSSIER / self.did
        (dossier / 'photos').mkdir()
        for i in range(60):
            (dossier / 'photos' / f't1_{i:03d}.jpg').write_bytes(b'j')
        (dossier / 'chaine.log').write_text('== modele\n120 photos\nAvancement :   7 %\rAvancement :  38 %\r')
        with patch.object(c, '_EN_COURS', {self.did}):
            d.modifier(self.did, lambda x: x.update(chaine={'etat': 'en_cours', 'etape': 'modele', 'debut': '2026-12-14T12:00:00+01:00',
                                                            'etapes': {'photos': {'etat': 'fini', 'secondes': 29}, 'modele': {'etat': 'en_cours', 'debut': '2026-12-14T12:00:29+01:00'}}}))
            etat = c.direct()['depots'][0]
        self.assertEqual(etat['avancement'], {'photos': 100, 'modele': 38, 'web': 0, 'rendus': 0})
        self.assertEqual((etat['chaine']['etape'], etat['photos']), ('modele', 60))
        self.assertNotIn('erreur', etat['chaine']['etapes']['modele'])
        self.assertEqual(c.direct()['depots'][0]['chaine']['etat'], 'interrompue')  # plus de travailleur
        c.traiter(self.did, FauxOutils())
        fini = c.direct()
        self.assertEqual(fini['depots'][0]['avancement'], dict.fromkeys(('photos', 'modele', 'web', 'rendus'), 100))
        self.assertEqual(fini['depots'][0]['rendus'], ['creme', 'yacht', 'riviera'])
        self.assertEqual(set(fini['typiques']), {'photos', 'modele', 'web', 'rendus'})

    def test_vignette_bornee(self):
        for rang in (-1, 8, 99):
            with self.assertRaises(ValueError):
                c.vignette(self.did, rang)


class Page(Base):
    def setUp(self):
        super().setUp()
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(m, 'JOBS', Path(tmp.name) / 'jobs'), patch.object(m, 'maintenance', return_value=False), patch.object(m, 'config', return_value=tf.CFG),
                      patch.object(p, 'snapshot', return_value=tf.SNAP), patch.object(quota_codex, 'actuel', return_value=tf.QUOTA)]:
            garde.start();self.addCleanup(garde.stop)
        self.client = TestClient(m.app, base_url='http://127.0.0.1:8012', follow_redirects=False);self.client.get('/site/3d')
        self.origine = {'Origin': 'http://127.0.0.1:8012'}

    def test_page_fichiers_et_validation(self):
        c.traiter(self.did, FauxOutils())
        page = self.client.get('/site/3d')
        self.assertEqual(page.status_code, 200)
        for texte in ('La Pause Gourmande', 'À valider', f'/site/3d/{self.did}/yacht.png', 'USDZ · AR iPhone', '45 cm'):
            self.assertIn(texte, page.text)
        self.assertEqual(self.client.get(f'/site/3d/{self.did}/plateau.usdz').headers['content-type'], 'model/vnd.usdz+zip')
        self.assertEqual(self.client.get(f'/site/3d/{self.did}/depot.json').status_code, 404)
        self.assertEqual(self.client.post(f'/site/3d/{self.did}/valider').status_code, 403)  # sans origine
        r = self.client.post(f'/site/3d/{self.did}/refuser', data={'motif': ''}, headers=self.origine)
        self.assertIn('erreur=', r.headers['location'])
        r = self.client.post(f'/site/3d/{self.did}/valider', headers=self.origine)
        self.assertIn('info=', r.headers['location'])
        self.assertTrue((c.MODELES / 'la-pause-gourmande' / 'plateau.glb').is_file())
        self.assertIn('Validé le', self.client.get('/site/3d').text)
        direct = self.client.get('/site/3d/direct')
        self.assertEqual(direct.json()['depots'][0]['validation'], 'valide')
        self.assertEqual(TestClient(m.app, base_url='http://127.0.0.1:8012').get('/site/3d/direct').status_code, 403)  # sans session
        self.assertEqual(self.client.get(f'/site/3d/{self.did}/photo/3').status_code, 404)  # pas de photos ici


if __name__ == '__main__':
    unittest.main()
