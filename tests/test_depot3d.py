"""Dépôt 3D : envoi par morceaux (ordre, reprise, recommencement), contrôle des vidéos, page et routes protégées."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import depot3d as d

TAILLE = 2_500_000
VIDEO = bytes(range(256)) * (TAILLE // 256) + b'x' * (TAILLE % 256)
PLATEAUX = [{'id': 'la-pause-gourmande', 'nom': 'La Pause Gourmande'}]


class Envoi(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(d, 'DOSSIER', Path(tmp.name) / 'depots'), patch.object(d, 'MORCEAU', 1_000_000)]:
            garde.start();self.addCleanup(garde.stop)
        self.depot = d.creer('la-pause-gourmande', 'La Pause Gourmande', 'labo@exemple.fr', 45)

    def envoyer(self, tour, octets=VIDEO):
        for i in range(0, len(octets), d.MORCEAU):
            etat = d.recevoir(self.depot['id'], tour, i, octets[i:i + d.MORCEAU], len(octets), 'IMG_1.MOV', lancer=False)
        return etat

    def test_morceaux_dans_l_ordre_puis_controle(self):
        etat = self.envoyer('bas')
        dossier = d.DOSSIER / self.depot['id']
        self.assertEqual((dossier / 'bas.mov').read_bytes(), VIDEO)
        self.assertFalse((dossier / 'bas.partiel').exists())
        self.assertEqual((etat['videos']['bas']['etat'], etat['etat']), ('controle', 'en_cours'))
        for tour in ('milieu', 'haut'):
            self.envoyer(tour)
        self.assertEqual(d.lire(self.depot['id'])['etat'], 'controle')
        for tour in d.TOURS:
            etat = d.controler(self.depot['id'], tour, analyse=lambda f: ([], {'duree': 35.0}), lancer_chaine=False)
        self.assertEqual(etat['etat'], 'pret')
        self.assertIn('pret_le', etat)

    def test_reprise_et_morceau_hors_place(self):
        d.recevoir(self.depot['id'], 'bas', 0, VIDEO[:1_000_000], TAILLE, 'a.mov', lancer=False)
        with self.assertRaises(d.Decalage) as e:
            d.recevoir(self.depot['id'], 'bas', 2_000_000, VIDEO[2_000_000:], TAILLE, 'a.mov', lancer=False)
        self.assertEqual(e.exception.recu, 1_000_000)  # le client reprend là
        with self.assertRaises(d.Decalage) as e:
            d.recevoir(self.depot['id'], 'bas', 1_000_000, VIDEO[1_000_000:2_000_000], TAILLE + 1, 'a.mov', lancer=False)
        self.assertEqual(e.exception.recu, 0)  # autre fichier : recommencer
        d.recevoir(self.depot['id'], 'bas', 1_000_000, VIDEO[1_000_000:2_000_000], TAILLE, 'a.mov', lancer=False)
        self.assertEqual(d.lire(self.depot['id'])['videos']['bas']['recu'], 2_000_000)

    def test_tour_a_refaire_puis_renvoye(self):
        self.envoyer('haut')
        etat = d.controler(self.depot['id'], 'haut', analyse=lambda f: (['Trop courte (12 s)'], {}), lancer_chaine=False)
        self.assertEqual((etat['etat'], etat['videos']['haut']['raisons']), ('a_refaire', ['Trop courte (12 s)']))
        etat = self.envoyer('haut', VIDEO[:1_500_000])
        self.assertEqual((etat['videos']['haut']['etat'], etat['videos']['haut']['raisons']), ('controle', []))
        self.assertEqual((d.DOSSIER / self.depot['id'] / 'haut.mov').stat().st_size, 1_500_000)

    def test_resultat_perime_ignore(self):
        self.envoyer('bas')
        d.recevoir(self.depot['id'], 'bas', 0, VIDEO[:1_000_000], TAILLE, 'b.mov', lancer=False)  # recommencé pendant le contrôle
        etat = d.controler(self.depot['id'], 'bas', analyse=lambda f: ([], {}), lancer_chaine=False)
        self.assertEqual(etat['videos']['bas']['etat'], 'envoi')

    def test_refus(self):
        i = self.depot['id']
        for args, motif in [(('cote', 0, b'x', TAILLE, 'a.mov'), 'Tour'), (('bas', 0, b'x', TAILLE, 'a.exe'), 'Format'),
                            (('bas', 0, b'x', 10, 'a.mov'), 'petite'), (('bas', 0, b'x' * 1_000_001, TAILLE, 'a.mov'), 'Morceau')]:
            with self.assertRaisesRegex(ValueError, motif):
                d.recevoir(i, *args, lancer=False)
        for autre in ('../x', '20261214-120000_absent', ''):
            with self.assertRaisesRegex(ValueError, 'inconnu'):
                d.lire(autre)

    def test_longueur_et_derniere_connue(self):
        for texte, attendu in (('45', 45), ('38,4', 38), (' 120 ', 120)):
            self.assertEqual(d.longueur_cm(texte), attendu)
        for texte in ('', 'abc', '5', '400'):
            with self.assertRaises(ValueError):
                d.longueur_cm(texte)
        self.assertEqual(d.longueurs_connues(), {'la-pause-gourmande': 45})

    def test_pret_lance_la_chaine(self):
        for tour in d.TOURS:
            self.envoyer(tour)
        with patch('coordination.chaine3d.demarrer') as demarrer:
            for tour in d.TOURS:
                d.controler(self.depot['id'], tour, analyse=lambda f: ([], {}))
        demarrer.assert_called_once_with(self.depot['id'])

    def test_resume_et_liste_sans_chemins(self):
        self.envoyer('bas')
        r = d.lister()[0]
        self.assertEqual((r['nom'], r['videos']['bas']['etat'], r['videos']['haut']['etat']), ('La Pause Gourmande', 'controle', 'absent'))
        self.assertNotIn('fichier', r['videos']['bas'])
        self.assertNotIn('auteur', r)


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'ffmpeg absent')
class Analyse(unittest.TestCase):
    def video(self, dossier, nom, entree, duree, taille, filtre='null'):
        cible = Path(dossier) / nom
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'{entree}{"" if entree.endswith(":") else "="}s={taille}:r=4:d={duree}', '-vf', filtre, '-c:v', 'libx264',
                        '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(cible)], check=True)
        return cible

    def test_video_correcte_et_video_ratee(self):
        with TemporaryDirectory() as tmp:
            raisons, mesures = d.analyser(self.video(tmp, 'ok.mp4', 'testsrc', 27, '2400x2400', 'rotate=2*PI*t/25,crop=1920:1080'))  # un tour, sans coins noirs
            self.assertEqual(raisons, [], mesures)
            self.assertEqual((mesures['duree'], mesures['largeur']), (27.0, 1920))
            raisons, _ = d.analyser(self.video(tmp, 'fixe.mp4', 'color=c=gray:', 8, '640x360'))
            texte = ' '.join(raisons)
            for motif in ('Trop courte', 'Définition', 'ne semble pas tourner'):
                self.assertIn(motif, texte)


class Routes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for garde in [patch.object(d, 'DOSSIER', Path(tmp.name) / 'depots'), patch.object(d, 'MORCEAU', 1_000_000),
                      patch('coordination.site_pilotage.produits', return_value=PLATEAUX), patch.object(d, 'controler')]:
            garde.start();self.addCleanup(garde.stop)
        self.client = TestClient(m.app, base_url='http://127.0.0.1:8012', follow_redirects=False)
        self.origine = {'Origin': 'http://127.0.0.1:8012'}

    def test_page_du_labo_apercu_et_plateaux_deja_en_3d(self):
        from coordination import chaine3d
        with TemporaryDirectory() as modeles:
            (Path(modeles) / 'la-pause-gourmande').mkdir()
            (Path(modeles) / 'la-pause-gourmande' / 'version.json').write_text('{}')
            with patch.object(chaine3d, 'MODELES', Path(modeles)):
                page = self.client.get('/depot3d')
        self.assertIn('La Pause Gourmande · déjà en 3D ✓', page.text)
        self.assertIn(f'data-duree-min="{d.DUREE_MIN}"', page.text)  # contrôle immédiat sur le téléphone, mêmes seuils
        csp = page.headers['content-security-policy']
        self.assertIn("media-src 'self' blob:", csp)  # aperçu local de la vidéo choisie
        self.assertIn("script-src 'self';", csp)
        self.assertNotIn('blob:', self.client.get('/site/3d').headers.get('content-security-policy', ''))  # seulement ici

    def test_parcours_du_labo(self):
        page = self.client.get('/depot3d')
        self.assertEqual(page.status_code, 200)
        self.assertIn('La Pause Gourmande', page.text)
        self.assertIn('/statique/depot3d.js', page.text)
        self.assertEqual(self.client.post('/depot3d/nouveau', data={'plateau': 'inconnu', 'longueur': '45'}, headers=self.origine).status_code, 400)
        sans = self.client.post('/depot3d/nouveau', data={'plateau': 'la-pause-gourmande', 'longueur': '4'}, headers=self.origine)
        self.assertIn('poignées comprises', sans.json()['erreur'])
        r = self.client.post('/depot3d/nouveau', data={'plateau': 'la-pause-gourmande', 'longueur': '44,6'}, headers=self.origine)
        self.assertEqual(r.json()['longueur_cm'], 45)
        did = r.json()['id']
        url = f'/depot3d/{did}/bas'
        params = {'taille': TAILLE, 'nom': 'IMG_1.MOV'}
        self.assertEqual(self.client.put(url, params={**params, 'decalage': 0}, content=VIDEO[:1_000_000], headers=self.origine).status_code, 200)
        hors = self.client.put(url, params={**params, 'decalage': 0 + 2_000_000}, content=VIDEO[2_000_000:], headers=self.origine)
        self.assertEqual((hors.status_code, hors.json()['recu']), (409, 1_000_000))
        self.assertEqual(self.client.put(url, params={**params, 'decalage': 1_000_000}, content=b'x' * 1_000_001, headers=self.origine).status_code, 413)
        for debut in (1_000_000, 2_000_000):
            r = self.client.put(url, params={**params, 'decalage': debut}, content=VIDEO[debut:debut + 1_000_000], headers=self.origine)
        self.assertEqual(r.json()['videos']['bas']['etat'], 'controle')
        etat = self.client.get('/depot3d/' + did).json()
        self.assertEqual(etat['nom'], 'La Pause Gourmande')
        self.assertIn('Reçue, contrôle en cours', self.client.get('/depot3d', params={'depot': did}).text)
        self.assertEqual(self.client.get('/depot3d/20990101-000000_absent').status_code, 404)

    def test_sans_origine_ni_session_refuse(self):
        neuf = TestClient(m.app, base_url='http://127.0.0.1:8012')
        self.assertEqual(neuf.post('/depot3d/nouveau', data={'plateau': 'la-pause-gourmande'}, headers=self.origine).status_code, 403)
        self.client.get('/depot3d')
        self.assertEqual(self.client.post('/depot3d/nouveau', data={'plateau': 'la-pause-gourmande'}).status_code, 403)
        self.assertEqual(self.client.put('/depot3d/x/bas', params={'decalage': 0, 'taille': TAILLE, 'nom': 'a.mov'}, content=b'x',
                                         headers={'Origin': 'https://ailleurs.exemple'}).status_code, 403)


if __name__ == '__main__':
    unittest.main()
