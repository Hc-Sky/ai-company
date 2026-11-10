"""Aperçu réel d'une page de l'agence SEO : le site Astro construit avec la page proposée, servi par l'Atelier.

Le dépôt du site n'est jamais modifié : sa source est copiée dans `.runtime/agence-seo/source/` (sans node_modules, dist,
.git ni seo/plan.json), le plan exporté du cerveau y reçoit la page proposée et son maillage, puis `astro build` écrit
le site dans `.runtime/agence-seo/apercus/<sujet>/` (1 à 2 secondes). Une seule construction à la fois.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from coordination import agence_seo, plan_site

SITE = plan_site.SORTIE.parents[1]
DOSSIER = agence_seo.PRIVE / 'apercus'
SOURCE = agence_seo.PRIVE / 'source'
EXCLUS = ('node_modules', 'dist', '.git', '.astro')
IDENT = re.compile(r'[0-9a-f]{12}')
BASE = '/agence/apercu/{}/'


def plan_avec(ident, chemin=None):
    """Le plan du site tel qu'il serait avec la page proposée : la page (créée ou mise à jour) et ses liens de structure."""
    s = agence_seo.sujet(ident, chemin);page = json.loads(s['page']);f = agence_seo.fiche(s['route'], chemin)
    plan = plan_site.export(chemin)
    pages = {p['route']: p for p in plan['pages']}
    with agence_seo.connecter(chemin) as db:
        ligne = dict(db.execute('SELECT * FROM ref_page WHERE route=?', (s['route'],)).fetchone())
    parent = pages.get(ligne['parent'])
    entree = pages.get(s['route']) or {
        'route': s['route'], 'titre': ligne['titre'], 'gabarit': f['gabarit'], 'parent': ligne['parent'], 'silo': ligne['silo'], 'mot_cle': ligne['mot_cle'],
        'bouton': ligne['bouton'] or (parent or {}).get('bouton'), 'ancienne_route': None, 'niveau': ligne['niveau'] or 'Page',
        'porte': ligne['porte'] or (parent or {}).get('porte') or 'Support', 'phase': ligne['phase'] or (parent or {}).get('phase') or 'Phase 1',
        'optionnelle': False, 'publication': 'lancement', 'au_lancement': True}
    entree.update(h1=page['h1'], title=page['title'], description=page['description'], contenu={k: page[k] for k in ('chapo', 'textes', 'faq')})
    if s['route'] not in pages:
        plan['pages'].append(entree)
        plan['liens'] += agence_seo.maillage(s['route'], f['gabarit'], chemin)
    return plan


def _copier_source():
    """La source du site, recopiée à chaque construction (rsync ne recopie que ce qui a changé)."""
    SOURCE.mkdir(parents=True, exist_ok=True)
    subprocess.run(['rsync', '-a', '--delete', *[f'--exclude={e}' for e in EXCLUS], '--exclude=seo/plan.json', f'{SITE}/', f'{SOURCE}/'], check=True, timeout=60)
    lien = SOURCE / 'node_modules'
    if not lien.is_symlink():
        lien.symlink_to(SITE / 'node_modules')


def construire(ident, chemin=None, executer=subprocess.run):
    """Construit l'aperçu du sujet. Rend le dossier construit ; une erreur de construction est levée telle quelle."""
    if not IDENT.fullmatch(ident):
        raise ValueError('Sujet invalide.')
    plan = plan_avec(ident, chemin)
    agence_seo.PRIVE.mkdir(parents=True, exist_ok=True)
    with open(agence_seo.PRIVE / 'apercu.lock', 'w') as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        _copier_source()
        (SOURCE / 'seo').mkdir(exist_ok=True)
        (SOURCE / 'seo/plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=1) + '\n')
        sortie = DOSSIER / ident
        provisoire = DOSSIER / (ident + '.tmp')
        shutil.rmtree(provisoire, ignore_errors=True)
        npx = shutil.which('npx') or '/usr/local/bin/npx'
        env = {**os.environ, 'PATH': os.environ.get('PATH', '') + ':/usr/local/bin:/opt/homebrew/bin', 'ASTRO_TELEMETRY_DISABLED': '1'}
        fin = executer([npx, 'astro', 'build', '--base', BASE.format(ident), '--outDir', str(provisoire)], cwd=SOURCE, env=env,
                       capture_output=True, text=True, timeout=180)
        if fin.returncode:
            raise ValueError('Construction de l’aperçu impossible : ' + (fin.stderr or fin.stdout)[-600:])
        shutil.rmtree(sortie, ignore_errors=True);provisoire.rename(sortie)
    return sortie


LIEN_INTERNE = re.compile(r'''(href|src|action)="/(?!/|agence/apercu/)''')


def fichier(ident, chemin_demande):
    """Le fichier de l'aperçu demandé, borné à son dossier. Rend (chemin, est_html) ou None."""
    if not IDENT.fullmatch(ident):
        return None
    racine = (DOSSIER / ident).resolve()
    cible = (racine / chemin_demande).resolve()
    if cible != racine and racine not in cible.parents:
        return None
    if cible.is_dir():
        cible = cible / 'index.html'
    return (cible, cible.suffix == '.html') if cible.is_file() else None


def html(ident, cible):
    """Les liens internes restent dans l'aperçu : « /route/ » devient « /agence/apercu/<sujet>/route/ »."""
    return LIEN_INTERNE.sub(lambda m: f'{m.group(1)}="{BASE.format(ident)}', cible.read_text())


def empreinte(ident, chemin=None):
    s = agence_seo.sujet(ident, chemin)
    if not s['page']:
        raise ValueError('Cette page n’est pas encore écrite.')
    return hashlib.sha256((s['page'] + s['route']).encode()).hexdigest()


def assurer(ident, chemin=None, executer=subprocess.run):
    """L'aperçu à jour : construit à la première ouverture, reconstruit seulement si la page a changé (correction, reprise)."""
    if not IDENT.fullmatch(ident):
        raise ValueError('Sujet invalide.')
    attendu = empreinte(ident, chemin);marque = DOSSIER / ident / '.empreinte'
    if marque.is_file() and marque.read_text() == attendu:
        return DOSSIER / ident
    sortie = construire(ident, chemin, executer)
    (sortie / '.empreinte').write_text(attendu)
    return sortie
