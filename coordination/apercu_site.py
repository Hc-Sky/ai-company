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


LIEN_INTERNE = re.compile(r'''(href|src|action)="/(?!/|agence/apercu/|site/apercu/)''')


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
    # Le code du site compte aussi : sans lui, un aperçu construit avant une évolution du site (mise en page en lecture,
    # repères de l'éditeur…) restait affiché tel quel tant que la page ne changeait pas.
    return hashlib.sha256((s['page'] + s['route'] + empreinte_source()).encode()).hexdigest()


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


CHROME = Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
PORTAIL = 'http://127.0.0.1:8012'


def vignette(ident, chemin=None, executer=subprocess.run):
    """La vignette de la page (comme les visuels des posts dans le calendrier de noctua) : capture de l'aperçu réel par
    Chrome sans fenêtre, à la largeur d'un téléphone (480 × 600, le format 4:5 des cartes de noctua) ; refaite seulement si la page a changé. Rend le chemin du PNG."""
    sortie = assurer(ident, chemin, executer)
    s = agence_seo.sujet(ident, chemin)
    image, marque = sortie / '.vignette.png', sortie / '.vignette-empreinte'
    attendu = empreinte(ident, chemin) + ':mobile-480x600'  # format de la capture dans l'empreinte : la changer refait la vignette
    if image.is_file() and marque.is_file() and marque.read_text() == attendu:
        return image
    if not CHROME.is_file():
        raise ValueError('Chrome absent : vignette impossible.')
    provisoire = sortie / '.vignette-grande.png'
    adresse = PORTAIL + BASE.format(ident) + s['route'].lstrip('/')  # servie par le portail : styles et polices du site compris
    fin = executer([str(CHROME), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--window-size=480,600', '--virtual-time-budget=4000',
                    f'--screenshot={provisoire}', adresse], capture_output=True, text=True, timeout=60)
    if fin.returncode or not provisoire.is_file():
        raise ValueError('Capture de la vignette impossible.')
    executer(['sips', '-Z', '480', str(provisoire), '--out', str(image)], capture_output=True, text=True, timeout=30)
    if not image.is_file():
        provisoire.rename(image)
    marque.write_text(attendu)
    return image


# ---------------------------------------------------------------------------------------------- Aperçus du back-office
# Le site entier construit avec un plan donné (avant ou après des corrections), servi sous /site/apercu/<clé>/ : la page
# telle qu'elle est, et telle qu'elle sera, côte à côte. Même source recopiée, même verrou que les aperçus de l'agence.
DOSSIER_SITE = Path(__file__).resolve().parents[1] / '.runtime/site/apercus'
BASE_SITE = '/site/apercu/{}/'
CLE = re.compile(r'(?:avant|apres|actuel)-[0-9a-f]{12}')


def empreinte_source():
    """L'état du code du site (commit et modifications en cours) : un aperçu se reconstruit quand le site change."""
    try:
        tete = subprocess.run(['git', '-C', str(SITE), 'rev-parse', 'HEAD'], capture_output=True, text=True, timeout=10).stdout
        ecart = subprocess.run(['git', '-C', str(SITE), 'diff', 'HEAD', '--', 'src', 'public', 'astro.config.mjs'], capture_output=True, text=True, timeout=20).stdout
        return hashlib.sha256((tete + ecart).encode()).hexdigest()
    except (OSError, subprocess.SubprocessError):
        return ''


def cle_plan(sorte, plan):
    """Clé d'un aperçu : sa sorte, l'empreinte du plan (hors date d'export) et celle du code du site ; le plan est gardé
    pour la construction."""
    corps = json.dumps({k: v for k, v in plan.items() if k != 'genere_le'}, ensure_ascii=False, sort_keys=True) + empreinte_source()
    cle = f"{sorte}-{hashlib.sha256(corps.encode()).hexdigest()[:12]}"
    DOSSIER_SITE.mkdir(parents=True, exist_ok=True)
    attente = DOSSIER_SITE / f'{cle}.plan.json'
    if not (DOSSIER_SITE / cle).is_dir() and not attente.is_file():
        attente.write_text(json.dumps(plan, ensure_ascii=False))
    return cle


def assurer_plan(cle, executer=subprocess.run):
    """Construit l'aperçu d'une clé à sa première ouverture (quelques secondes) ; ensuite il est servi tel quel."""
    if not CLE.fullmatch(cle):
        raise ValueError('Aperçu invalide.')
    sortie = DOSSIER_SITE / cle
    if sortie.is_dir():
        return sortie
    agence_seo.PRIVE.mkdir(parents=True, exist_ok=True)
    with open(agence_seo.PRIVE / 'apercu.lock', 'w') as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        if sortie.is_dir():  # construit pendant l'attente du verrou (les deux cadres arrivent ensemble)
            return sortie
        attente = DOSSIER_SITE / f'{cle}.plan.json'
        if not attente.is_file():
            raise ValueError('Aperçu expiré : rouvrez la comparaison.')
        _copier_source()
        (SOURCE / 'seo').mkdir(exist_ok=True)
        shutil.copyfile(attente, SOURCE / 'seo/plan.json')
        provisoire = DOSSIER_SITE / (cle + '.tmp');shutil.rmtree(provisoire, ignore_errors=True)
        npx = shutil.which('npx') or '/usr/local/bin/npx'
        env = {**os.environ, 'PATH': os.environ.get('PATH', '') + ':/usr/local/bin:/opt/homebrew/bin', 'ASTRO_TELEMETRY_DISABLED': '1'}
        fin = executer([npx, 'astro', 'build', '--base', BASE_SITE.format(cle), '--outDir', str(provisoire)], cwd=SOURCE, env=env,
                       capture_output=True, text=True, timeout=240)
        if fin.returncode:
            raise ValueError('Construction de l’aperçu impossible : ' + (fin.stderr or fin.stdout)[-600:])
        provisoire.rename(sortie);attente.unlink(missing_ok=True)
    for vieux in sorted((d for d in DOSSIER_SITE.iterdir() if d.is_dir() and CLE.fullmatch(d.name)), key=lambda d: d.stat().st_mtime)[:-6]:
        shutil.rmtree(vieux, ignore_errors=True)  # on garde les six derniers aperçus
    return sortie


def fichier_plan(cle, chemin_demande):
    if not CLE.fullmatch(cle):
        return None
    racine = (DOSSIER_SITE / cle).resolve();cible = (racine / chemin_demande).resolve()
    if cible != racine and racine not in cible.parents:
        return None
    if cible.is_dir():
        cible = cible / 'index.html'
    return (cible, cible.suffix == '.html') if cible.is_file() else None


# Fichiers du site cités hors des attributs href/src : fonds CSS « url(/…) », variantes « srcset », images différées « data-bg ».
RESSOURCE = re.compile(r'(?<=[\s"\'(,])/(?=(?:_astro|accueil|plateaux|polices)/|favicon|logo-|partage)')


def html_plan(cle, cible):
    base = BASE_SITE.format(cle)
    return RESSOURCE.sub(base, LIEN_INTERNE.sub(lambda m: f'{m.group(1)}="{base}', cible.read_text()))
