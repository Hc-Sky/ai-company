"""Search Console et Analytics (GA4) en lecture seule, stockés dans le cerveau SEO, et les détecteurs du lundi.

- Accès : un compte de service Google ajouté en lecture (Search Console « Restreint », GA4 « Lecteur »). Sa clé et la
  configuration restent hors Git, dans .runtime/google/ (droits 600). Portées en lecture seule uniquement.
- Collecte : historique complet à la première connexion (Google garde 16 mois), puis les derniers jours chaque jour ;
  les jours récents sont réécrits, car Google les consolide pendant quelques jours. Totaux journaliers gardés à part :
  ils comptent aussi les requêtes anonymisées, absentes du détail.
- Détecteurs : du calcul sur les données, sans modèle (opportunités, baisses, requêtes nouvelles ou perdues,
  cannibalisation, pages du plan jamais vues). Mesure des modifications publiées à 7, 14 et 21 jours.
"""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import threading
from urllib.parse import quote, urlparse

from coordination import cerveau
from coordination.referentiel import route as normaliser_route

DOSSIER = cerveau.ROOT / '.runtime/google'
CONFIG = DOSSIER / 'config.json'
PORTEES = ['https://www.googleapis.com/auth/webmasters.readonly', 'https://www.googleapis.com/auth/analytics.readonly']
GSC = 'https://www.googleapis.com/webmasters/v3/sites/{site}'
GA4 = 'https://analyticsdata.googleapis.com/v1beta/properties/{propriete}:runReport'
LIGNES_PAR_APPEL = 25000
MOIS_HISTORIQUE = 16

SCHEMA = '''
CREATE TABLE IF NOT EXISTS gsc_ligne(date TEXT NOT NULL, requete TEXT NOT NULL, page TEXT NOT NULL, route TEXT NOT NULL, clics INTEGER NOT NULL,
  impressions INTEGER NOT NULL, ctr REAL NOT NULL, position REAL NOT NULL, recupere_le TEXT NOT NULL, PRIMARY KEY(date, requete, page));
CREATE INDEX IF NOT EXISTS gsc_ligne_route ON gsc_ligne(route, date);
CREATE TABLE IF NOT EXISTS gsc_total(date TEXT PRIMARY KEY, clics INTEGER NOT NULL, impressions INTEGER NOT NULL, ctr REAL NOT NULL, position REAL NOT NULL, recupere_le TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS gsc_sitemap(chemin TEXT PRIMARY KEY, soumis INTEGER, indexes INTEGER, erreurs INTEGER, avertissements INTEGER, derniere_lecture TEXT, recupere_le TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ga4_page(date TEXT NOT NULL, page TEXT NOT NULL, route TEXT NOT NULL, canal TEXT NOT NULL, sessions INTEGER NOT NULL, sessions_engagees INTEGER NOT NULL,
  conversions REAL NOT NULL, recupere_le TEXT NOT NULL, PRIMARY KEY(date, page, canal));
CREATE TABLE IF NOT EXISTS google_collecte(id INTEGER PRIMARY KEY, source TEXT NOT NULL, debut TEXT NOT NULL, fin TEXT NOT NULL, lignes INTEGER NOT NULL, fait_le TEXT NOT NULL, erreur TEXT);
CREATE TABLE IF NOT EXISTS modification(id INTEGER PRIMARY KEY, route TEXT NOT NULL, genre TEXT NOT NULL, description TEXT NOT NULL, publiee_le TEXT NOT NULL, origine TEXT NOT NULL DEFAULT '');
'''


class AccesGoogleAbsent(RuntimeError):
    pass


def configuration():
    """Lit .runtime/google/config.json : {"cle": "service-account.json", "gsc_site": "sc-domain:…", "ga4_propriete": "123"}."""
    if not CONFIG.is_file():
        raise AccesGoogleAbsent('accès Google non configuré : voir le guide (compte de service en lecture seule)')
    c = json.loads(CONFIG.read_text())
    cle = DOSSIER / c.get('cle', 'service-account.json')
    if not cle.is_file() or cle.stat().st_mode & 0o077:
        raise AccesGoogleAbsent('clé du compte de service absente ou lisible par d’autres (droits 600 attendus)')
    return {**c, 'cle': cle}


def session(config=None):
    """Session HTTP authentifiée par le compte de service, limitée aux portées de lecture."""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    config = config or configuration()
    return AuthorizedSession(service_account.Credentials.from_service_account_file(str(config['cle']), scopes=PORTEES))


class Client:
    """Appels aux API. `transport(methode, url, corps)` est remplaçable pour les tests : aucune donnée réelle n'y est nécessaire."""

    def __init__(self, transport=None, config=None):
        self.config = config or configuration()
        if transport is None:
            http = session(self.config)

            def transport(methode, url, corps=None):
                r = http.request(methode, url, json=corps, timeout=120)
                if r.status_code >= 400:
                    raise RuntimeError(f'Google a répondu {r.status_code} : {r.text[:300]}')
                return r.json()
        self.transport = transport

    def gsc(self, chemin, corps=None, methode='POST'):
        return self.transport(methode, GSC.format(site=quote(self.config['gsc_site'], safe='')) + chemin, corps)

    def ga4(self, corps):
        return self.transport('POST', GA4.format(propriete=self.config['ga4_propriete']), corps)


def _db(chemin=None):
    db = cerveau.connecter(chemin or cerveau.BASE);db.executescript(SCHEMA);return db


def _maintenant():
    return datetime.now(timezone.utc).isoformat()


def tester(client):
    """Une lecture minimale de chaque source : les clics des 28 derniers jours et les sessions de la veille."""
    fin = date.today() - timedelta(days=3);debut = fin - timedelta(days=27)
    gsc = client.gsc('/searchAnalytics/query', {'startDate': debut.isoformat(), 'endDate': fin.isoformat(), 'dimensions': [], 'dataState': 'final'})
    ligne = (gsc.get('rows') or [{}])[0]
    resultat = {'search_console': {'site': client.config['gsc_site'], 'periode': f'{debut} → {fin}', 'clics': ligne.get('clicks', 0), 'impressions': ligne.get('impressions', 0)}}
    if client.config.get('ga4_propriete'):
        ga4 = client.ga4({'dateRanges': [{'startDate': '28daysAgo', 'endDate': 'yesterday'}], 'metrics': [{'name': 'sessions'}]})
        resultat['analytics'] = {'propriete': client.config['ga4_propriete'], 'sessions_28_jours': int(float(((ga4.get('rows') or [{}])[0].get('metricValues') or [{'value': 0}])[0]['value']))}
    return resultat


def collecter_gsc(client, debut, fin, chemin=None):
    """Détail requête × page × jour, paginé, puis totaux journaliers. Réécrit la période (jours consolidés par Google)."""
    lignes, depart = [], 0
    while True:
        r = client.gsc('/searchAnalytics/query', {'startDate': debut.isoformat(), 'endDate': fin.isoformat(), 'dimensions': ['date', 'query', 'page'],
                                                   'rowLimit': LIGNES_PAR_APPEL, 'startRow': depart, 'dataState': 'all'})
        lot = r.get('rows') or []
        lignes += lot
        if len(lot) < LIGNES_PAR_APPEL:
            break
        depart += LIGNES_PAR_APPEL
    totaux = client.gsc('/searchAnalytics/query', {'startDate': debut.isoformat(), 'endDate': fin.isoformat(), 'dimensions': ['date'], 'dataState': 'all'}).get('rows') or []
    quand = _maintenant()
    with _db(chemin) as db:
        db.execute('DELETE FROM gsc_ligne WHERE date BETWEEN ? AND ?', (debut.isoformat(), fin.isoformat()))
        db.executemany('INSERT OR REPLACE INTO gsc_ligne VALUES(?,?,?,?,?,?,?,?,?)', [
            (l['keys'][0], l['keys'][1], l['keys'][2], normaliser_route(urlparse(l['keys'][2]).path or '/'), int(l['clicks']), int(l['impressions']), float(l['ctr']), float(l['position']), quand)
            for l in lignes])
        db.executemany('INSERT OR REPLACE INTO gsc_total VALUES(?,?,?,?,?,?)', [(t['keys'][0], int(t['clicks']), int(t['impressions']), float(t['ctr']), float(t['position']), quand) for t in totaux])
        db.execute('INSERT INTO google_collecte(source, debut, fin, lignes, fait_le) VALUES(?,?,?,?,?)', ('search_console', debut.isoformat(), fin.isoformat(), len(lignes), quand))
    return len(lignes)


def collecter_sitemaps(client, chemin=None):
    r = client.gsc('/sitemaps', methode='GET')
    quand = _maintenant();sitemaps = r.get('sitemap') or []
    with _db(chemin) as db:
        for s in sitemaps:
            contenus = s.get('contents') or [{}]
            db.execute('INSERT OR REPLACE INTO gsc_sitemap VALUES(?,?,?,?,?,?,?)', (s['path'], sum(int(c.get('submitted', 0)) for c in contenus), sum(int(c.get('indexed', 0) or 0) for c in contenus),
                                                                               int(s.get('errors', 0)), int(s.get('warnings', 0)), s.get('lastDownloaded'), quand))
    return len(sitemaps)


def collecter_ga4(client, debut, fin, chemin=None):
    """Sessions, sessions engagées et conversions par page d'entrée, jour et canal."""
    lignes, depart = [], 0
    while True:
        r = client.ga4({'dateRanges': [{'startDate': debut.isoformat(), 'endDate': fin.isoformat()}], 'dimensions': [{'name': 'date'}, {'name': 'landingPage'}, {'name': 'sessionDefaultChannelGroup'}],
                        'metrics': [{'name': 'sessions'}, {'name': 'engagedSessions'}, {'name': 'keyEvents'}], 'limit': 100000, 'offset': depart})
        lot = r.get('rows') or [];lignes += lot
        if len(lot) < 100000:
            break
        depart += 100000
    quand = _maintenant()
    with _db(chemin) as db:
        db.execute('DELETE FROM ga4_page WHERE date BETWEEN ? AND ?', (debut.isoformat(), fin.isoformat()))
        for l in lignes:
            d, page, canal = (v['value'] for v in l['dimensionValues'])
            sessions, engagees, conversions = (float(v['value']) for v in l['metricValues'])
            db.execute('INSERT OR REPLACE INTO ga4_page VALUES(?,?,?,?,?,?,?,?)', (f'{d[:4]}-{d[4:6]}-{d[6:]}', page, normaliser_route(page.split('?')[0] or '/'), canal, int(sessions), int(engagees), conversions, quand))
        db.execute('INSERT INTO google_collecte(source, debut, fin, lignes, fait_le) VALUES(?,?,?,?,?)', ('analytics', debut.isoformat(), fin.isoformat(), len(lignes), quand))
    return len(lignes)


def _mois(debut, fin):
    courant = debut
    while courant <= fin:
        suivant = (courant.replace(day=1) + timedelta(days=32)).replace(day=1)
        yield courant, min(fin, suivant - timedelta(days=1))
        courant = suivant


def historique(client, aujourd_hui=None, chemin=None):
    """Première connexion : les 16 mois que Google conserve, mois par mois."""
    aujourd_hui = aujourd_hui or date.today()
    fin = aujourd_hui - timedelta(days=2);debut = (aujourd_hui - timedelta(days=round(30.4 * MOIS_HISTORIQUE))).replace(day=1)
    total = {'search_console': 0, 'analytics': 0}
    for a, b in _mois(debut, fin):
        total['search_console'] += collecter_gsc(client, a, b, chemin)
        if client.config.get('ga4_propriete'):
            total['analytics'] += collecter_ga4(client, a, b, chemin)
    total['sitemaps'] = collecter_sitemaps(client, chemin)
    return total


def quotidien(client, aujourd_hui=None, chemin=None):
    """Chaque jour : les 5 derniers jours disponibles, réécrits (Google consolide les jours récents)."""
    aujourd_hui = aujourd_hui or date.today();fin = aujourd_hui - timedelta(days=2);debut = fin - timedelta(days=4)
    resultat = {'search_console': collecter_gsc(client, debut, fin, chemin), 'sitemaps': collecter_sitemaps(client, chemin)}
    if client.config.get('ga4_propriete'):
        resultat['analytics'] = collecter_ga4(client, debut, fin, chemin)
    return resultat


# Détecteurs du lundi : du SQL, aucun modèle ---------------------------------------------------------------------------

def _periodes(db, jours):
    fin = db.execute('SELECT max(date) FROM gsc_ligne').fetchone()[0]
    if not fin:
        return None
    f = date.fromisoformat(fin)
    return (f - timedelta(days=jours - 1)).isoformat(), fin, (f - timedelta(days=2 * jours - 1)).isoformat(), (f - timedelta(days=jours)).isoformat()


def detecteurs(jours=28, chemin=None, impressions_min=30):
    """Compare les `jours` derniers jours disponibles aux `jours` précédents. Rend chaque détecteur avec ses lignes."""
    with _db(chemin) as db:
        periode = _periodes(db, jours)
        if not periode:
            return {'erreur': 'aucune donnée Search Console : lancer la collecte'}
        d1, f1, d0, f0 = periode
        agregat = '''SELECT requete, route, sum(clics) AS clics, sum(impressions) AS impressions, sum(position*impressions)/max(sum(impressions),1) AS position
                     FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY requete, route'''
        actuel = {(r['requete'], r['route']): dict(r) for r in db.execute(agregat, (d1, f1))}
        avant = {(r['requete'], r['route']): dict(r) for r in db.execute(agregat, (d0, f0))}
        pages = lambda debut, fin: {r['route']: dict(r) for r in db.execute('SELECT route, sum(clics) AS clics, sum(impressions) AS impressions FROM gsc_ligne WHERE date BETWEEN ? AND ? GROUP BY route', (debut, fin))}
        pages_actuel, pages_avant = pages(d1, f1), pages(d0, f0)
        plan = [dict(r) for r in db.execute("SELECT route, titre, mot_cle FROM ref_page WHERE statut='a_construire'")] if db.execute("SELECT 1 FROM sqlite_master WHERE name='ref_page'").fetchone() else []
    par_requete_actuel, par_requete_avant = {}, {}
    for (q, r), v in actuel.items():
        par_requete_actuel.setdefault(q, []).append({**v, 'route': r})
    for (q, r), v in avant.items():
        par_requete_avant.setdefault(q, []).append(v)
    somme = lambda lignes, champ: sum(l[champ] for l in lignes)
    opportunites = sorted(({'requete': q, 'route': v['route'], 'position': round(v['position'], 1), 'impressions': v['impressions'], 'clics': v['clics']}
                           for q, lignes in par_requete_actuel.items() for v in lignes if 8 <= v['position'] <= 20 and v['impressions'] >= impressions_min), key=lambda x: -x['impressions'])
    baisses = sorted(({'route': r, 'clics_avant': pages_avant[r]['clics'], 'clics': v['clics'], 'evolution': round(100 * (v['clics'] - pages_avant[r]['clics']) / pages_avant[r]['clics'])}
                      for r, v in pages_actuel.items() if r in pages_avant and pages_avant[r]['clics'] >= 10 and v['clics'] <= 0.7 * pages_avant[r]['clics']), key=lambda x: x['evolution'])
    nouvelles = sorted(({'requete': q, 'impressions': somme(l, 'impressions')} for q, l in par_requete_actuel.items() if q not in par_requete_avant and somme(l, 'impressions') >= impressions_min), key=lambda x: -x['impressions'])
    perdues = sorted(({'requete': q, 'impressions_avant': somme(l, 'impressions')} for q, l in par_requete_avant.items() if q not in par_requete_actuel and somme(l, 'impressions') >= impressions_min), key=lambda x: -x['impressions_avant'])
    cannibalisation = []
    for q, lignes in par_requete_actuel.items():
        total = somme(lignes, 'impressions')
        partagees = [l for l in lignes if total and l['impressions'] / total >= 0.2]
        if total >= impressions_min and len(partagees) >= 2:
            cannibalisation.append({'requete': q, 'impressions': total, 'pages': [{'route': l['route'], 'part': round(100 * l['impressions'] / total), 'position': round(l['position'], 1)} for l in partagees]})
    vues = set(pages_actuel) | set(pages_avant)
    jamais_vues = [p for p in plan if p['route'] not in vues]
    return {'periode': {'actuelle': f'{d1} → {f1}', 'precedente': f'{d0} → {f0}'}, 'opportunites': opportunites[:50], 'baisses': baisses[:30], 'requetes_nouvelles': nouvelles[:40],
            'requetes_perdues': perdues[:40], 'cannibalisation': sorted(cannibalisation, key=lambda x: -x['impressions'])[:30], 'pages_du_plan_jamais_vues': jamais_vues}


def noter_modification(route, genre, description, publiee_le=None, origine='', chemin=None):
    """Chaque page publiée ou modifiée est notée : la mesure à 7, 14 et 21 jours la relira."""
    with _db(chemin) as db:
        return db.execute('INSERT INTO modification(route, genre, description, publiee_le, origine) VALUES(?,?,?,?,?)',
                          (normaliser_route(route), genre, description, (publiee_le or date.today()).isoformat(), origine)).lastrowid


def mesurer_modifications(chemin=None):
    """Pour chaque modification : la semaine avant, comparée aux fenêtres J+1–7, J+8–14 et J+15–21 (clics, impressions, position)."""
    with _db(chemin) as db:
        derniere = db.execute('SELECT max(date) FROM gsc_ligne').fetchone()[0]
        sortie = []
        for m in db.execute('SELECT * FROM modification ORDER BY publiee_le DESC').fetchall():
            j = date.fromisoformat(m['publiee_le'])

            def fenetre(a, b):
                r = db.execute('SELECT sum(clics), sum(impressions), sum(position*impressions)/max(sum(impressions),1) FROM gsc_ligne WHERE route=? AND date BETWEEN ? AND ?',
                               (m['route'], a.isoformat(), b.isoformat())).fetchone()
                return {'clics': r[0] or 0, 'impressions': r[1] or 0, 'position': round(r[2], 1) if r[1] else None}
            mesures = {'J-7': fenetre(j - timedelta(days=7), j - timedelta(days=1))}  # même durée que chaque fenêtre après
            for etiquette, a, b in [('J+7', 1, 7), ('J+14', 8, 14), ('J+21', 15, 21)]:
                mesures[etiquette] = fenetre(j + timedelta(days=a), j + timedelta(days=b)) if derniere and date.fromisoformat(derniere) >= j + timedelta(days=b) else 'pas encore'
            sortie.append({**dict(m), 'mesures': mesures})
    return sortie


_EN_COURS = threading.Lock()


def planifier(maintenant=None, lancer=threading.Thread):
    """Appelé par l'horloge de l'Atelier (chaque minute) : une collecte par jour, après 7 h, seulement si l'accès est configuré.
    La première fois, l'historique complet ; ensuite les derniers jours. Une erreur est notée, jamais bloquante."""
    if not CONFIG.is_file():
        return False
    maintenant = maintenant or datetime.now()
    if maintenant.hour < 7 or not _EN_COURS.acquire(blocking=False):
        return False
    try:
        with _db() as db:
            deja = db.execute("SELECT 1 FROM google_collecte WHERE source='quotidien' AND fait_le >= ?", (maintenant.date().isoformat(),)).fetchone()
            vide = not db.execute('SELECT 1 FROM gsc_ligne LIMIT 1').fetchone()
    except Exception:
        _EN_COURS.release();raise
    if deja:
        _EN_COURS.release();return False

    def travail():
        erreur = None
        try:
            client = Client()
            (historique if vide else quotidien)(client)
        except Exception as exc:  # accès retiré, quota, réseau : visible dans google_collecte
            erreur = type(exc).__name__ + ' : ' + str(exc)[:300]
        finally:
            with _db() as db:
                db.execute('INSERT INTO google_collecte(source, debut, fin, lignes, fait_le, erreur) VALUES(?,?,?,?,?,?)',
                           ('quotidien', maintenant.date().isoformat(), maintenant.date().isoformat(), 0, maintenant.isoformat(), erreur))
            _EN_COURS.release()
    lancer(target=travail, daemon=True, name='google-seo').start()
    return True


def etat(chemin=None):
    """Pour l'interface et pour Nina : l'accès est-il branché, et jusqu'à quelle date vont les données ?"""
    with _db(chemin) as db:
        derniere = db.execute('SELECT min(date), max(date), count(*) FROM gsc_ligne').fetchone()
        collecte = db.execute('SELECT fait_le, erreur FROM google_collecte ORDER BY id DESC LIMIT 1').fetchone()
    return {'configure': CONFIG.is_file(), 'donnees_du': derniere[0], 'donnees_au': derniere[1], 'lignes': derniere[2],
            'derniere_collecte': collecte['fait_le'] if collecte else None, 'derniere_erreur': collecte['erreur'] if collecte else None}
