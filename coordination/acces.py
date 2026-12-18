"""Porte d'entrée de l'Atelier hors du Mac : Cloudflare Access (rapport « Hébergement Atelier au meilleur coût »).

L'Atelier n'a pas de comptes : sur un serveur, il est publié par un tunnel Cloudflare (`cloudflared`) derrière une
application Cloudflare Access (liste d'e-mails, code à usage unique ou Google). Chaque requête qui arrive par Cloudflare
porte un jeton signé (`Cf-Access-Jwt-Assertion`, ou le cookie `CF_Authorization`) : il est vérifié ici (signature RS256
avec les clés publiques de l'équipe, application, émetteur, dates), sinon la requête est refusée. Ainsi, même un accès
qui contournerait Access ne passe pas.

Les requêtes locales du serveur (n8n et sa route /tick, scripts d'exploitation, contrôles de santé) n'arrivent pas par
Cloudflare : elles restent permises, comme sur le Mac. Sans réglage, rien ne change (le Mac).

Réglages : `.env.acces` à la racine (hors Git), trois lignes :
  ATELIER_ACCES_HOTE=atelier.labelle-table.com        nom public du tunnel
  ATELIER_ACCES_EQUIPE=<equipe>.cloudflareaccess.com  domaine de l'équipe Zero Trust
  ATELIER_ACCES_AUD=<étiquette AUD de l'application Access>
et, en option, les adresses du labo, qui n'ouvrent que le Dépôt 3D (envoi des vidéos des plateaux) :
  ATELIER_ACCES_LABO=labo@exemple.fr,autre@exemple.fr
Ces adresses doivent aussi figurer dans la règle de l'application Access, qui reste la première porte.
Indépendamment de Cloudflare, un serveur joint par tunnel SSH depuis un poste qui a déjà son Atelier sur 8012 :
  ATELIER_ACCES_TUNNEL_SSH=18012                      (ssh -L 18012:127.0.0.1:8012 …, puis http://localhost:18012)
"""
import base64
import json
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / '.env.acces'
MARGE = 60  # secondes de tolérance sur les horloges
_CLES = {'le': 0.0, 'equipe': None, 'cles': {}}
_VERROU = threading.Lock()


def config(env=None):
    """Les trois réglages, ou None (porte d'entrée éteinte : le Mac)."""
    try:
        lignes = Path(env or ENV).read_text().splitlines()
    except OSError:
        return None
    valeurs = {}
    for ligne in lignes:
        cle, _, valeur = ligne.partition('=')
        if cle.strip().startswith('ATELIER_ACCES_'):
            valeurs[cle.strip()[len('ATELIER_ACCES_'):].lower()] = valeur.strip()
    if not all(valeurs.get(k) for k in ('hote', 'equipe', 'aud')):
        return None
    cfg = {k: valeurs[k] for k in ('hote', 'equipe', 'aud')}
    labo = tuple(a.strip().lower() for a in valeurs.get('labo', '').split(',') if a.strip())
    if labo:
        cfg['labo'] = labo
    return cfg


def permis_au_labo(chemin):
    return chemin == '/depot3d' or chemin.startswith('/depot3d/') or chemin.startswith('/statique/')


def origine(request, cfg=None):
    """L'origine que voit le navigateur : https sur le nom public du tunnel, http en local."""
    hote = request.headers.get('host', '')
    cfg = cfg if cfg is not None else config()
    return ('https://' if cfg and hote == cfg['hote'] else 'http://') + hote


def ports_tunnel(env=None):
    """Ports locaux d'un tunnel SSH vers ce serveur (`ATELIER_ACCES_TUNNEL_SSH=18012` dans `.env.acces`).

    Le poste qui ouvre le tunnel garde souvent son propre Atelier sur 8012 : le navigateur voit alors
    http://localhost:18012, que l'interface doit accepter comme origine. Seuls des numéros de port sont retenus."""
    try:
        lignes = Path(env or ENV).read_text().splitlines()
    except OSError:
        return ()
    for ligne in lignes:
        cle, _, valeur = ligne.partition('=')
        if cle.strip() == 'ATELIER_ACCES_TUNNEL_SSH':
            return tuple(int(p) for p in (x.strip() for x in valeur.split(',')) if p.isdigit() and 0 < int(p) < 65536)
    return ()


def origines(cfg=None, env=None):
    base = {'http://127.0.0.1:8012', 'http://localhost:8012'}
    base |= {f'http://{h}:{p}' for p in ports_tunnel(env) for h in ('127.0.0.1', 'localhost')}
    cfg = cfg if cfg is not None else config(env)
    return base | ({'https://' + cfg['hote']} if cfg else set())


def par_cloudflare(request, cfg):
    """Requête arrivée par le tunnel : Cloudflare ajoute toujours Cf-Connecting-Ip, et le nom public est le sien."""
    return 'cf-connecting-ip' in request.headers or request.headers.get('host', '') == cfg['hote']


def _b64(texte):
    return base64.urlsafe_b64decode(texte + '=' * (-len(texte) % 4))


def _entier(texte):
    return int.from_bytes(_b64(texte), 'big')


def cles(equipe, lire=None, forcer=False):
    """Clés publiques de l'équipe (JWKS), gardées une heure ; relues si un jeton cite une clé inconnue (rotation)."""
    with _VERROU:
        frais = _CLES['equipe'] == equipe and time.time() - _CLES['le'] < (60 if forcer else 3600)
        if frais and (_CLES['cles'] or not forcer):
            return _CLES['cles']
        lire = lire or (lambda url: json.load(urllib.request.urlopen(url, timeout=5)))
        donnees = lire(f'https://{equipe}/cdn-cgi/access/certs')
        _CLES.update(le=time.time(), equipe=equipe, cles={k['kid']: k for k in donnees.get('keys', []) if k.get('kty') == 'RSA'})
        return _CLES['cles']


def verifier(jeton, cfg, lire=None, maintenant=None):
    """Les revendications d'un jeton Cloudflare Access valide ; ValueError sinon (raison lisible, jamais le jeton)."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    if not jeton or jeton.count('.') != 2:
        raise ValueError('jeton absent')
    tete_b64, corps_b64, signature_b64 = jeton.split('.')
    try:
        tete, corps, signature = json.loads(_b64(tete_b64)), json.loads(_b64(corps_b64)), _b64(signature_b64)
    except ValueError:
        raise ValueError('jeton illisible')
    if tete.get('alg') != 'RS256':
        raise ValueError('algorithme refusé')
    cle = cles(cfg['equipe'], lire).get(tete.get('kid')) or cles(cfg['equipe'], lire, forcer=True).get(tete.get('kid'))
    if not cle:
        raise ValueError('clé inconnue')
    publique = rsa.RSAPublicNumbers(_entier(cle['e']), _entier(cle['n'])).public_key()
    try:
        publique.verify(signature, f'{tete_b64}.{corps_b64}'.encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        raise ValueError('signature invalide')
    maintenant = maintenant or time.time()
    aud = corps.get('aud')
    if cfg['aud'] not in (aud if isinstance(aud, list) else [aud]):
        raise ValueError('autre application')
    if corps.get('iss') != f"https://{cfg['equipe']}":
        raise ValueError('autre émetteur')
    if corps.get('exp', 0) < maintenant - MARGE or corps.get('nbf', 0) > maintenant + MARGE:
        raise ValueError('jeton expiré')
    return corps


REFUS = '''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>Accès refusé · L'Atelier</title>
<style>body{font:16px/1.6 system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1.25rem;color:#1c1917}</style></head>
<body><h1>Accès refusé</h1><p>L'Atelier n'est accessible qu'après connexion par Cloudflare Access. Rechargez la page pour vous reconnecter ;
si le refus persiste, demandez à l'administrateur d'ajouter votre adresse.</p></body></html>'''


REFUS_LABO = '''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="robots" content="noindex"><title>Réservé · L'Atelier</title></head>
<body><p>Ce compte n'ouvre que le <a href="/depot3d">Dépôt 3D</a>.</p></body></html>'''


async def porte(request, call_next):
    """Middleware : par Cloudflare, un jeton Access valide est exigé ; en local, rien ne change."""
    from fastapi.responses import HTMLResponse
    cfg = config()
    if cfg and par_cloudflare(request, cfg):
        jeton = request.headers.get('cf-access-jwt-assertion') or request.cookies.get('CF_Authorization')
        try:
            request.state.utilisateur = verifier(jeton, cfg).get('email')
        except Exception:
            return HTMLResponse(REFUS, status_code=403, headers={'Cache-Control': 'no-store'})
        if (request.state.utilisateur or '').lower() in cfg.get('labo', ()) and not permis_au_labo(request.url.path):
            from fastapi.responses import RedirectResponse
            if request.method == 'GET':
                return RedirectResponse('/depot3d', status_code=303)  # le labo arrive toujours sur sa page
            return HTMLResponse(REFUS_LABO, status_code=403, headers={'Cache-Control': 'no-store'})
    return await call_next(request)
