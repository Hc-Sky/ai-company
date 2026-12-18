#!/usr/bin/env python3
"""Reprise de l'Atelier sur une nouvelle machine, à partir d'une sauvegarde chiffrée (`./atelier backup`).

À lancer sur la machine d'arrivée, juste après `./atelier install` : les données vides de l'installation neuve sont
remplacées par celles de l'archive, puis tout est redémarré et contrôlé.

  .runtime/rag-venv/bin/python ops/restaurer-atelier.py --archive snapshot.tar.enc --cle backup-master.key --remplacer

1. Paperclip : PostgreSQL intégré démarré seul, base remplacée par l'export (pg_restore 18), clé des secrets, pièces
   jointes, journaux et profils d'agents ; la configuration de la machine (chemins) est gardée.
2. n8n : base et volume recréés avec le mot de passe et la clé de chiffrement d'origine (sinon identifiants illisibles).
3. Qdrant : collections rechargées depuis leurs instantanés, alias recréés.
4. Fichiers : missions, assistant, jetons internes, données métier (cerveau SEO, agence, site, Google, réglages) et
   dossiers de La Belle Table dans le dossier personnel.
5. Redémarrage et contrôles : agents et leurs états, comptes n8n, points Qdrant, bases métier.

Refuse une machine qui a déjà des données métier (cerveau SEO) sans --forcer. Les traces Phoenix ne sont pas reprises.
À refaire à la main ensuite : connexion Codex (`./atelier doctor`), `gh auth login`, clone du dépôt du site.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coordination import instance, sauvegarde_metier

PY = str(ROOT / '.runtime/rag-venv/bin/python')
INSTANCE = ROOT / '.runtime/paperclip-data/instances/default'
MACOS = platform.system() == 'Darwin'
DOCKER = shutil.which('docker') or '/Applications/Docker.app/Contents/Resources/bin/docker'
IMAGES = json.loads((ROOT / 'infra/restore-images.lock.json').read_text())
PROJET_DOCKER = 'ai-company-lab'
CLES_INFRA = ('POSTGRES_DB', 'POSTGRES_USER', 'POSTGRES_PASSWORD', 'N8N_ENCRYPTION_KEY')
rapport = {'etapes': {}, 'debut': dt.datetime.now(dt.timezone.utc).isoformat()}


def etape(nom):
    print('— ' + nom + '…', flush=True)


def cmd(args, **kw):
    r = subprocess.run(args, stdout=kw.pop('stdout', subprocess.PIPE), stderr=subprocess.PIPE, **kw)
    if r.returncode:
        fin = [l for l in r.stderr.decode(errors='replace').strip().splitlines() if l.strip()][-3:]
        raise RuntimeError(f"Échec : {' '.join(Path(str(x)).name for x in args[:3])} … ({' | '.join(l.strip() for l in fin)})")
    return r.stdout


def http(url, data=None, methode=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, method=methode,
                                 headers={'Content-Type': 'application/json', 'Origin': 'http://127.0.0.1:3100'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def fichiers_compose():
    noms = ['compose.yaml', 'compose.n8n.lock.json', 'compose.rag.lock.json', 'compose.phoenix.yaml'] + ([] if MACOS else ['compose.linux.yaml'])
    noms += ['compose.machine.yaml'] if (ROOT / 'infra/compose.machine.yaml').exists() else []  # réglages de la machine, hors Git
    return [DOCKER, 'compose', '-p', PROJET_DOCKER, '--env-file', str(ROOT / 'infra/.env'), *sum((['-f', str(ROOT / 'infra' / n)] for n in noms), [])]


def ouvrir(archive, cle, travail):
    """Déchiffre l'archive (AES-256-GCM), l'extrait et vérifie l'empreinte de chaque fichier."""
    clair = travail / 'archive.tar.gz'
    cmd(['node', str(ROOT / 'ops/backup-crypto.cjs'), 'decrypt', str(archive), str(clair), str(cle)])
    with tarfile.open(clair, 'r:gz') as t:
        t.extractall(travail / 'extrait', filter='data')
    clair.unlink()
    data = travail / 'extrait/data'
    manifeste = json.loads((data / 'manifest.json').read_text())
    for nom, empreinte in manifeste['files'].items():
        if hashlib.sha256((data / nom).read_bytes()).hexdigest() != empreinte:
            raise RuntimeError('Empreinte différente dans l’archive : ' + nom)
    return data, json.loads((data / 'metadata.json').read_text())


def remplacer(src, dst):
    """Remplace dst par src (fichier ou dossier), droits privés."""
    if dst.is_dir() and not dst.is_symlink():
        shutil.rmtree(dst)
    elif dst.exists() or dst.is_symlink():
        dst.unlink()
    dst.parent.mkdir(parents=True, exist_ok=True)
    (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)


def pg_paperclip(data):
    """PostgreSQL intégré de Paperclip, démarré seul (Paperclip arrêté) : base `paperclip` remplacée par l'export."""
    bins = sorted((ROOT / '.runtime/paperclip-cli/node_modules/@embedded-postgres').glob('*/native/bin/pg_ctl'))
    if not bins:
        raise RuntimeError('PostgreSQL intégré de Paperclip introuvable : lancer d’abord ./atelier install')
    pg_ctl, donnees = str(bins[0]), str(INSTANCE / 'db')
    # Le serveur lancé par pg_ctl garderait ouverts les tuyaux de sortie : journal dans un fichier, sinon l'attente est sans fin.
    journal = ROOT / '.runtime/lifecycle/reprise-postgres.log';journal.parent.mkdir(parents=True, exist_ok=True)
    silence = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    if subprocess.run([pg_ctl, '-D', donnees, 'status'], **silence).returncode == 0:  # resté allumé (arrêt incomplet) : arrêt propre
        subprocess.run([pg_ctl, '-D', donnees, '-m', 'fast', '-w', '-t', '60', 'stop'], **silence, check=True)
    subprocess.run([pg_ctl, '-D', donnees, '-l', str(journal), '-o', '-p 54329 -c listen_addresses=127.0.0.1', '-w', '-t', '60', 'start'],
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    try:
        hote = 'host.docker.internal' if MACOS else '127.0.0.1'
        client = [DOCKER, 'run', '--rm', '-i', *([] if MACOS else ['--network', 'host']), '-e', 'PGPASSWORD=paperclip', IMAGES['paperclip_postgres']]
        cmd(client + ['psql', '-h', hote, '-p', '54329', '-U', 'paperclip', '-d', 'postgres', '-v', 'ON_ERROR_STOP=1',
                      '-c', 'DROP DATABASE IF EXISTS paperclip WITH (FORCE);', '-c', 'CREATE DATABASE paperclip OWNER paperclip;'])
        with open(data / 'databases/paperclip.dump', 'rb') as f:
            cmd(client + ['pg_restore', '-h', hote, '-p', '54329', '-U', 'paperclip', '-d', 'paperclip', '--no-owner', '--no-acl', '--exit-on-error'], stdin=f)
    finally:
        subprocess.run([pg_ctl, '-D', donnees, '-m', 'fast', '-w', 'stop'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def fichiers_paperclip(data):
    remplacer(data / 'secrets/paperclip-master.key', INSTANCE / 'secrets/master.key')
    remplacer(data / 'secrets/paperclip.env', INSTANCE / '.env')
    for sous in ('storage', 'run-logs'):
        if (data / 'paperclip' / sous).is_dir():
            remplacer(data / 'paperclip' / sous, INSTANCE / 'data' / sous)
    for agents in (data / 'paperclip/companies').glob('*/agents'):
        remplacer(agents, INSTANCE / 'companies' / agents.parent.name / 'agents')
    remplacer(data / 'secrets/paperclip-client.env', ROOT / '.runtime/backup-paperclip-client.env')
    origine = data / 'runtime-state/instance.json'
    if origine.is_file():
        remplacer(origine, instance.FILE)
    else:
        instance.FILE.unlink(missing_ok=True)  # archive du laboratoire historique : identifiants par défaut


def infra_env(data):
    """Garde les images de cette machine, reprend base et clé de chiffrement de n8n de l'archive."""
    archive = dict(l.split('=', 1) for l in (data / 'secrets/infra.env').read_text().splitlines() if '=' in l and not l.startswith('#'))
    lignes = [(f'{l.split("=", 1)[0]}={archive[l.split("=", 1)[0]]}' if '=' in l and l.split('=', 1)[0] in CLES_INFRA else l)
              for l in (ROOT / 'infra/.env').read_text().splitlines()]
    (ROOT / 'infra/.env').write_text('\n'.join(lignes) + '\n');os.chmod(ROOT / 'infra/.env', 0o600)
    return {k: archive[k] for k in ('POSTGRES_DB', 'POSTGRES_USER')}


def n8n(data, base):
    """Base et volume de n8n recréés vides avec les accès d'origine, puis remplis depuis l'archive."""
    compose = fichiers_compose()
    cmd(compose + ['rm', '-s', '-f', 'n8n', 'db'])
    for volume in ('pg_data', 'n8n_data'):
        subprocess.run([DOCKER, 'volume', 'rm', f'{PROJET_DOCKER}_{volume}'], capture_output=True)
    cmd(compose + ['up', '-d', '--wait', '--wait-timeout', '180', 'db'])
    with open(data / 'databases/n8n.dump', 'rb') as f:
        cmd([DOCKER, 'exec', '-i', f'{PROJET_DOCKER}-db-1', 'pg_restore', '-U', base['POSTGRES_USER'], '-d', base['POSTGRES_DB'],
             '--no-owner', '--no-acl', '--exit-on-error'], stdin=f)
    cmd(compose + ['create', 'n8n'])
    with gzip.open(data / 'n8n-files.tar.gz', 'rb') as f:
        cmd([DOCKER, 'cp', '-', f'{PROJET_DOCKER}-n8n-1:/home/node/.n8n'], input=f.read())
    requete = 'SELECT count(*) FROM {};'
    return {t: int(cmd([DOCKER, 'exec', f'{PROJET_DOCKER}-db-1', 'psql', '-U', base['POSTGRES_USER'], '-d', base['POSTGRES_DB'], '-At', '-c', requete.format(t)]))
            for t in ('workflow_entity', 'credentials_entity', 'execution_entity')}


def qdrant(data, metadata):
    cmd(fichiers_compose() + ['up', '-d', '--wait', '--wait-timeout', '120', 'qdrant'])
    base = 'http://127.0.0.1:6333'
    for c in metadata.get('qdrant', []):
        url = base + '/collections/' + urllib.parse.quote(c['name'], safe='')
        try:
            http(url, methode='DELETE')
        except urllib.error.HTTPError:
            pass
        cmd(['curl', '-fsS', '-X', 'POST', url + '/snapshots/upload?priority=snapshot&wait=true', '-F', 'snapshot=@' + str(data / c['snapshot'])])
    for alias in metadata.get('aliases', []):
        http(base + '/collections/aliases', {'actions': [{'create_alias': {'collection_name': alias['collection_name'], 'alias_name': alias['alias_name']}}]}, 'POST')
    return {c['name']: http(base + '/collections/' + urllib.parse.quote(c['name'], safe=''))['result']['points_count'] for c in metadata.get('qdrant', [])}


def fichiers_atelier(data, maison):
    for nom in ('missions', 'benchmark-lbt', 'coordination', 'assistant'):
        if (data / 'runtime-state' / nom).is_dir():
            remplacer(data / 'runtime-state' / nom, ROOT / '.runtime' / nom)
    remplacer(data / 'coordination', ROOT / '.runtime/n8n-chain')  # jetons de la routine n8n
    remplacer(data / 'secrets/rag-token', ROOT / '.runtime/rag-token')
    remplacer(data / 'secrets/coordination-token', ROOT / '.runtime/n8n-chain/token')
    metier = data / 'metier'
    for racine, cible in (('projet', ROOT), ('maison', maison)):
        if (metier / racine).is_dir():
            for src in (metier / racine).rglob('*'):
                if src.is_file():
                    dst = cible / src.relative_to(metier / racine);dst.parent.mkdir(parents=True, exist_ok=True);shutil.copy2(src, dst)


def controles(metadata, maison):
    resultat = {}
    agents = http(f"http://127.0.0.1:3100/api/companies/{metadata['company_id']}/agents")
    etats = {a['id']: a['status'] for a in agents}
    attendus = metadata.get('lab_agents') or {}
    if attendus and etats != attendus:
        raise RuntimeError('Agents différents après reprise')
    resultat['agents'] = len(etats)
    inv = metadata.get('metier')
    if inv:
        for rel, comptes in inv['bases'].items():
            racine, chemin = rel.split('/', 1)
            base = (ROOT if racine == 'projet' else maison) / chemin
            if sauvegarde_metier._comptes(base) != comptes:
                raise RuntimeError('Base métier différente après reprise : ' + chemin)
        resultat['bases_metier'] = len(inv['bases'])
    portail = urllib.request.urlopen('http://127.0.0.1:8012/health', timeout=30).status
    resultat['portail'] = portail
    return resultat


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--archive', type=Path, required=True)
    a.add_argument('--cle', type=Path, required=True, help='clé de la sauvegarde (backup-master.key de la machine de départ)')
    a.add_argument('--remplacer', action='store_true', help='confirme le remplacement des données de cette machine')
    a.add_argument('--forcer', action='store_true', help='même si cette machine a déjà des données métier')
    a.add_argument('--maison', type=Path, default=Path.home())
    o = a.parse_args()
    if not o.remplacer:
        sys.exit('Ajouter --remplacer : les données de cette machine seront remplacées par celles de l’archive.')
    if (ROOT / '.runtime/cerveau/lbt.sqlite').exists() and not o.forcer:
        sys.exit('Cette machine a déjà un cerveau SEO : reprise refusée sans --forcer (machine déjà utilisée ?).')
    os.umask(0o077)
    # Comme ./atelier : node et les outils de l'installation d'abord (sur Linux, node est dans .runtime/node).
    os.environ['PATH'] = os.pathsep.join([str(ROOT / '.runtime/node/bin'), '/opt/homebrew/bin', '/usr/local/bin', os.environ.get('PATH', ''), str(Path(DOCKER).parent)])
    travail = ROOT / '.runtime' / ('reprise-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S'));travail.mkdir(mode=0o700, parents=True)
    sortie = ROOT / '.runtime/recettes' / (travail.name + '.json');sortie.parent.mkdir(parents=True, exist_ok=True)
    try:
        etape('Déchiffrement et vérification de l’archive');data, metadata = ouvrir(o.archive.resolve(), o.cle.resolve(), travail)
        etape('Arrêt des services');cmd([PY, str(ROOT / 'ops/gerer-laboratoire.py'), 'stop'])
        etape('Paperclip : base');pg_paperclip(data)
        etape('Paperclip : clés, pièces jointes, agents');fichiers_paperclip(data)
        etape('n8n : base, identifiants, workflows');base = infra_env(data);rapport['etapes']['n8n'] = comptes = n8n(data, base)
        if comptes != metadata['n8n_counts']:
            raise RuntimeError(f"Comptes n8n différents : {comptes} au lieu de {metadata['n8n_counts']}")
        etape('Qdrant : collections');rapport['etapes']['qdrant'] = qdrant(data, metadata)
        etape('Fichiers de l’Atelier et données métier');fichiers_atelier(data, o.maison.resolve())
        etape('Redémarrage');cmd([PY, str(ROOT / 'ops/gerer-laboratoire.py'), 'start'])
        etape('Contrôles');rapport['etapes']['controles'] = controles(metadata, o.maison.resolve())
        rapport.update(statut='REPRISE_OK', archive=str(o.archive), point_de_capture=json.loads((data / 'manifest.json').read_text())['created_at'])
        print(json.dumps(rapport, ensure_ascii=False, indent=1))
    except Exception as exc:
        rapport.update(statut='ECHEC', erreur=f'{type(exc).__name__} : {exc}')
        print('Reprise interrompue : ' + rapport['erreur'], file=sys.stderr)
        raise SystemExit(1)
    finally:
        shutil.rmtree(travail, ignore_errors=True)  # aucune donnée déchiffrée ne reste sur le disque
        rapport['fin'] = dt.datetime.now(dt.timezone.utc).isoformat()
        sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
