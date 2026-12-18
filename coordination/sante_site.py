"""Santé du site de La Belle Table et visites Google Analytics, pour la page Statistiques (demande du 17 novembre 2026).

- depot() : le dépôt GitHub du site (dernier passage de la CI/CD sur master et ses étapes, PR ouvertes, clés Cloudflare
  posées ou non) et la copie locale (branche, retard, modifications pas encore publiées). Lu avec `gh` et `git`, en
  lecture seule, gardé 10 minutes dans .runtime/site/sante-depot.json pour ne pas ralentir la page.
- analytics() : les visites des 28 derniers jours (table ga4_page, collectée par google_seo), ou ce qu'il reste à faire
  pour les brancher.
"""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess

from coordination import cerveau, plan_site

DEPOT_GITHUB = 'Hc-Sky/la-belle-table-site'
SITE = plan_site.SORTIE.parents[1]
CACHE = Path(__file__).resolve().parents[1] / '.runtime/site/sante-depot.json'
DUREE_CACHE = timedelta(minutes=10)
ETAPES = {'qualite': 'Qualité (tests, recette, accessibilité)', 'apercu': 'Aperçu en ligne', 'production': 'Mise en ligne'}


def _cmd(args, cwd=None, executer=subprocess.run):
    r = executer(args, cwd=cwd, capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:200])
    return r.stdout


def _gh(args, executer=subprocess.run):
    gh = shutil.which('gh') or '/opt/homebrew/bin/gh'
    try:
        return json.loads(_cmd([gh, *args], executer=executer) or 'null')
    except FileNotFoundError:  # serveur sans GitHub CLI : le dire, plutôt qu'un chemin du Mac
        raise RuntimeError('outil gh absent sur cette machine (accès GitHub non configuré)') from None


def lire_depot(executer=subprocess.run):
    """Interroge GitHub et la copie locale (sans cache)."""
    sante = {'lu_le': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'github': None, 'local': None, 'erreurs': []}
    try:
        runs = _gh(['run', 'list', '-R', DEPOT_GITHUB, '--branch', 'master', '--workflow', 'ci-cd.yml', '--limit', '5',
                    '--json', 'databaseId,status,conclusion,displayTitle,createdAt,url'], executer)
        dernier = runs[0] if runs else None
        etapes = []
        if dernier:
            jobs = (_gh(['run', 'view', str(dernier['databaseId']), '-R', DEPOT_GITHUB, '--json', 'jobs'], executer) or {}).get('jobs') or []
            etapes = [{'nom': ETAPES.get(j['name'], j['name']), 'cle': j['name'], 'etat': j.get('conclusion') or j.get('status')} for j in jobs if j['name'] in ETAPES]
        prs = _gh(['pr', 'list', '-R', DEPOT_GITHUB, '--json', 'number,title,url,createdAt'], executer) or []
        secrets = {s['name'] for s in (_gh(['secret', 'list', '-R', DEPOT_GITHUB, '--json', 'name'], executer) or [])}
        sante['github'] = {'dernier': dernier, 'etapes': etapes, 'reussis': sum(r.get('conclusion') == 'success' for r in runs), 'sur': len(runs),
                           'prs': prs, 'cloudflare': {'CLOUDFLARE_API_TOKEN', 'CLOUDFLARE_ACCOUNT_ID'} <= secrets}
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        sante['erreurs'].append('GitHub : ' + str(exc)[:160])
    try:
        branche = _cmd(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], SITE, executer).strip()
        modifies = [l[3:] for l in _cmd(['git', 'status', '--porcelain'], SITE, executer).splitlines() if l.strip()]
        try:
            retard = int(_cmd(['git', 'rev-list', '--count', 'HEAD..origin/master'], SITE, executer).strip() or 0)
        except RuntimeError:
            retard = None
        dernier = _cmd(['git', 'log', '-1', '--format=%h|%s|%cI'], SITE, executer).strip().split('|', 2)
        sante['local'] = {'branche': branche, 'modifies': modifies, 'retard': retard, 'commit': {'id': dernier[0], 'titre': dernier[1], 'le': dernier[2]} if len(dernier) == 3 else None}
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        sante['erreurs'].append('copie locale : ' + str(exc)[:160])
    return sante


def depot(rafraichir=False, executer=subprocess.run, cache=None):
    """La santé du dépôt, depuis le cache s'il a moins de 10 minutes."""
    cache = Path(cache or CACHE)
    if not rafraichir and cache.is_file():
        try:
            d = json.loads(cache.read_text())
            if datetime.now(timezone.utc) - datetime.fromisoformat(d['lu_le']) < DUREE_CACHE:
                return d
        except (ValueError, KeyError):
            pass
    d = lire_depot(executer)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(d, ensure_ascii=False))
    return d


def analytics(chemin=None, aujourdhui=None, jours=28):
    """Visites GA4 : {'branche', 'series', 'sessions', 'engagees', 'taux_engagement', 'conversions', 'canaux', 'pages'}."""
    from coordination import google_seo
    try:
        branche = bool((google_seo.configuration() or {}).get('ga4_propriete'))
    except Exception:
        branche = False
    fin = aujourdhui or date.today();debut = fin - timedelta(days=jours)
    try:
        with cerveau.connecter(chemin or cerveau.BASE) as db:
            lignes = [dict(r) for r in db.execute('SELECT date, route, canal, sessions, sessions_engagees, conversions FROM ga4_page WHERE date > ?', (debut.isoformat(),))]
    except sqlite3.Error:
        lignes = []
    if not lignes:
        return {'branche': branche, 'donnees': False}
    par_jour = {}
    for l in lignes:
        par_jour[l['date']] = par_jour.get(l['date'], 0) + l['sessions']
    somme = lambda cle, champ: sorted(({'nom': k, 'sessions': sum(l[champ] for l in lignes if l[cle] == k)} for k in {l[cle] for l in lignes}), key=lambda x: -x['sessions'])
    sessions = sum(l['sessions'] for l in lignes);engagees = sum(l['sessions_engagees'] for l in lignes)
    return {'branche': branche, 'donnees': True, 'series': [{'jour': j, 'sessions': par_jour[j]} for j in sorted(par_jour)], 'sessions': sessions, 'engagees': engagees,
            'taux_engagement': round(100 * engagees / sessions) if sessions else 0, 'conversions': round(sum(l['conversions'] for l in lignes)),
            'canaux': somme('canal', 'sessions')[:6], 'pages': somme('route', 'sessions')[:8]}
