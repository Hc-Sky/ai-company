"""Porte d'entrée Cloudflare Access : jetons vérifiés (signature, application, émetteur, dates), requêtes par le tunnel
refusées sans jeton valide, requêtes locales inchangées, Mac sans réglage inchangé."""
import base64
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

from coordination import acces

CFG = {'hote': 'atelier.exemple.fr', 'equipe': 'lbt.cloudflareaccess.com', 'aud': 'aud-123'}
CLE = rsa.generate_private_key(public_exponent=65537, key_size=2048)
AUTRE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def b64(octets):
    return base64.urlsafe_b64encode(octets).rstrip(b'=').decode()


def entier(n):
    return b64(n.to_bytes((n.bit_length() + 7) // 8, 'big'))


JWKS = {'keys': [{'kty': 'RSA', 'kid': 'k1', 'alg': 'RS256', 'n': entier(CLE.public_key().public_numbers().n), 'e': entier(65537)}]}


def jeton(cle=CLE, kid='k1', **corps):
    maintenant = int(time.time())
    revendications = {'aud': ['aud-123'], 'iss': 'https://lbt.cloudflareaccess.com', 'email': 'logan@exemple.fr', 'iat': maintenant,
                      'nbf': maintenant, 'exp': maintenant + 3600, **corps}
    tete = b64(json.dumps({'alg': 'RS256', 'kid': kid}).encode());charge = b64(json.dumps(revendications).encode())
    signature = cle.sign(f'{tete}.{charge}'.encode(), padding.PKCS1v15(), hashes.SHA256())
    return f'{tete}.{charge}.{b64(signature)}'


class Verification(unittest.TestCase):
    def setUp(self):
        acces._CLES.update(le=0.0, equipe=None, cles={})
        self.lire = lambda url: JWKS

    def test_jeton_valide(self):
        self.assertEqual(acces.verifier(jeton(), CFG, self.lire)['email'], 'logan@exemple.fr')

    def test_refus(self):
        cas = {'signature invalide': jeton(cle=AUTRE), 'autre application': jeton(aud=['autre']), 'autre émetteur': jeton(iss='https://pirate.cloudflareaccess.com'),
               'jeton expiré': jeton(exp=int(time.time()) - 3600), 'clé inconnue': jeton(kid='inconnue'), 'jeton absent': '', 'jeton illisible': 'a.b.c'}
        for raison, j in cas.items():
            with self.subTest(raison), self.assertRaisesRegex(ValueError, raison):
                acces.verifier(j, CFG, self.lire)

    def test_algorithme_none_refuse(self):
        tete = b64(json.dumps({'alg': 'none', 'kid': 'k1'}).encode());corps = b64(json.dumps({'aud': ['aud-123']}).encode())
        with self.assertRaisesRegex(ValueError, 'algorithme'):
            acces.verifier(f'{tete}.{corps}.', CFG, self.lire)

    def test_cles_gardees_puis_relues_si_rotation(self):
        appels = []
        lire = lambda url: (appels.append(url), JWKS)[1]
        acces.verifier(jeton(), CFG, lire);acces.verifier(jeton(), CFG, lire)
        self.assertEqual(appels, ['https://lbt.cloudflareaccess.com/cdn-cgi/access/certs'])  # une heure de cache


class Porte(unittest.TestCase):
    def setUp(self):
        acces._CLES.update(le=time.time(), equipe=CFG['equipe'], cles={'k1': JWKS['keys'][0]})
        app = FastAPI()
        app.middleware('http')(acces.porte)

        @app.get('/')
        def racine(request: __import__('fastapi').Request):
            return {'utilisateur': getattr(request.state, 'utilisateur', None)}
        @app.get('/depot3d')
        def depot(request: __import__('fastapi').Request):
            return {'depot': getattr(request.state, 'utilisateur', None)}

        @app.post('/lecons')
        def lecons():
            return {}
        self.client = TestClient(app, base_url='http://127.0.0.1:8012', follow_redirects=False)

    def test_compte_du_labo_borne_au_depot_3d(self):
        cfg = {**CFG, 'labo': ('labo@exemple.fr',)}
        tunnel = {'host': CFG['hote'], 'cf-access-jwt-assertion': jeton(email='Labo@exemple.fr')}
        with patch.object(acces, 'config', return_value=cfg):
            self.assertEqual(self.client.get('/depot3d', headers=tunnel).json(), {'depot': 'Labo@exemple.fr'})
            accueil = self.client.get('/', headers=tunnel)
            self.assertEqual((accueil.status_code, accueil.headers['location']), (303, '/depot3d'))
            self.assertEqual(self.client.post('/lecons', headers=tunnel).status_code, 403)
            self.assertEqual(self.client.get('/depot3dx', headers=tunnel).status_code, 303)
            equipe = {'host': CFG['hote'], 'cf-access-jwt-assertion': jeton()}
            self.assertEqual(self.client.get('/', headers=equipe).status_code, 200)  # l'équipe garde tout

    def test_mac_sans_reglage_inchange(self):
        with patch.object(acces, 'config', return_value=None):
            self.assertEqual(self.client.get('/', headers={'cf-connecting-ip': '1.2.3.4'}).status_code, 200)

    def test_par_cloudflare_jeton_exige(self):
        with patch.object(acces, 'config', return_value=CFG):
            self.assertEqual(self.client.get('/', headers={'host': CFG['hote']}).status_code, 403)
            self.assertEqual(self.client.get('/', headers={'cf-connecting-ip': '1.2.3.4'}).status_code, 403)
            ok = self.client.get('/', headers={'host': CFG['hote'], 'cf-access-jwt-assertion': jeton()})
            self.assertEqual((ok.status_code, ok.json()['utilisateur']), (200, 'logan@exemple.fr'))
            self.client.cookies.set('CF_Authorization', jeton())
            self.assertEqual(self.client.get('/', headers={'host': CFG['hote']}).status_code, 200)

    def test_local_inchange_sur_le_serveur(self):
        with patch.object(acces, 'config', return_value=CFG):
            self.assertEqual(self.client.get('/').status_code, 200)  # n8n (/tick), scripts, santé : pas par Cloudflare


class Reglages(unittest.TestCase):
    def test_config_et_origines(self):
        with tempfile.NamedTemporaryFile('w', suffix='.env', delete=False) as f:
            f.write('ATELIER_ACCES_HOTE=atelier.exemple.fr\nATELIER_ACCES_EQUIPE=lbt.cloudflareaccess.com\nATELIER_ACCES_AUD=aud-123\n')
        self.assertEqual(acces.config(f.name), CFG)
        self.assertIn('https://atelier.exemple.fr', acces.origines(CFG))
        self.assertIsNone(acces.config(Path(f.name).with_suffix('.absent')))
        with open(f.name, 'a') as g:
            g.write('ATELIER_ACCES_LABO= Labo@Exemple.fr , autre@exemple.fr\n')
        self.assertEqual(acces.config(f.name)['labo'], ('labo@exemple.fr', 'autre@exemple.fr'))
        Path(f.name).write_text('ATELIER_ACCES_HOTE=atelier.exemple.fr\n')
        self.assertIsNone(acces.config(f.name))  # incomplet : porte éteinte plutôt que mal réglée
        Path(f.name).unlink()

    def test_tunnel_ssh(self):
        with tempfile.NamedTemporaryFile('w', suffix='.env', delete=False) as f:
            f.write('ATELIER_ACCES_TUNNEL_SSH= 18012 , x, 99999\n')
        self.assertEqual(acces.ports_tunnel(f.name), (18012,))
        self.assertIsNone(acces.config(f.name))  # le tunnel seul n'allume pas Cloudflare Access
        self.assertEqual(acces.origines(env=f.name), {'http://127.0.0.1:8012', 'http://localhost:8012',
                                                       'http://127.0.0.1:18012', 'http://localhost:18012'})
        self.assertNotIn('http://localhost:18012', acces.origines(env=Path(f.name).with_suffix('.absent')))
        Path(f.name).unlink()


if __name__ == '__main__':
    unittest.main()
