"""Installation idempotente pilotée par stack.json. Le moteur ne connaît rien du métier du projet."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import subprocess
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
STACK=json.loads((ROOT/'stack.json').read_text())
PYTHON=str(ROOT/STACK['python']['venv']/'bin/python')
PLACEHOLDER=re.compile(r'REMPLACER_PAR_[A-Z0-9_]+')

def say(message):print('▸ '+message,flush=True)

def tool_path():
    return os.pathsep.join([str(ROOT/'.runtime/node/bin'),'/opt/homebrew/bin','/usr/local/bin',os.environ.get('PATH',''),str(Path.home()/'.docker/bin'),'/Applications/Docker.app/Contents/Resources/bin','/Applications/Ollama.app/Contents/Resources'])

def run(args,**kwargs):
    kwargs.setdefault('env',{**os.environ,'PATH':tool_path()})
    return subprocess.run(args,cwd=ROOT,check=True,**kwargs)

def private_file(path,content):
    path=ROOT/path
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:f.write(content)

def fill_placeholders(text):
    """Chaque valeur à remplacer reçoit un secret distinct ; le reste du modèle est conservé."""
    return PLACEHOLDER.sub(lambda _:secrets.token_urlsafe(48),text)

def secrets_step():
    compose=STACK['compose']
    if (ROOT/compose['env_file']).exists():say(compose['env_file']+' existe déjà : conservé.')
    else:
        private_file(compose['env_file'],fill_placeholders((ROOT/compose['env_example']).read_text()))
        say(compose['env_file']+' créé avec des secrets aléatoires.')
    for item in STACK['generated_secrets']:
        if not (ROOT/item['path']).exists():private_file(item['path'],item.get('content') or secrets.token_urlsafe(48))

def npm(action,folder):
    subprocess.run(['npm',action,'--loglevel=error','--no-audit','--no-fund'],cwd=folder,check=True,env={**os.environ,'PATH':tool_path()})

def node_packages_step():
    for pack in STACK['node_packages']:
        if pack.get('only_if_missing') and find_codex():continue
        folder=ROOT/pack['dir']
        marker=folder/'node_modules'/pack['package']/'package.json'
        if marker.exists() and json.loads(marker.read_text())['version']==pack['version']:continue
        say('Installation de '+pack['package']+' '+pack['version']+'…')
        folder.mkdir(mode=0o700,parents=True,exist_ok=True)
        (folder/'package.json').write_text(json.dumps({'private':True,'dependencies':{pack['package']:pack['version']}},indent=2)+'\n')
        # Le verrou fige les versions ; install y ajoute les variantes propres à la plateforme, absentes de ci.
        if pack.get('lock'):shutil.copyfile(ROOT/pack['lock'],folder/'package-lock.json')
        npm('install',folder)

def find_codex():
    # L'application ChatGPT embarque le CLI sous macOS ; sinon le paquet figé installé dans .runtime.
    for candidate in ['/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex',str(ROOT/'.runtime/codex-cli/node_modules/.bin/codex')]:
        if Path(candidate).exists():return candidate
    return shutil.which('codex',path=tool_path())

def ollama_command():
    if shutil.which('ollama',path=tool_path()):return ['ollama']
    return ['docker','exec',STACK['compose']['project']+'-ollama-1','ollama']

def models_step():
    installed=json.load(urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=10))['models']
    names={m['name'] for m in installed}|{m['name'].removesuffix(':latest') for m in installed}
    for model in STACK['ollama_models']:
        if model in names:continue
        say('Téléchargement du modèle '+model+'…')
        run([*ollama_command(),'pull',model])

def manage(action,**env):
    run([PYTHON,*STACK['manage'][action]],env={**os.environ,'PATH':tool_path(),**env})

def script_steps(key):
    for line in STACK.get(key,[]):
        run([PYTHON,*line.split()])

def check(url):
    try:
        with urllib.request.urlopen(url,timeout=4) as r:return r.status<400
    except OSError:return False

def doctor():
    failed=0
    for item in STACK['checks']:
        ok=check(item['url']);failed+=not ok
        print(('  ok      ' if ok else '  ÉCHEC   ')+item['name'])
    codex=find_codex()
    if not codex:print('  ÉCHEC   Codex : absent');failed+=1
    else:
        login=subprocess.run([codex,'login','status'],capture_output=True,text=True)
        print(('  ok      ' if login.returncode==0 else '  À FAIRE ')+'Codex : '+(' '.join((login.stdout+login.stderr).split())[:60] if login.returncode==0 else 'lancer « '+codex+' login --device-auth »'))
    if platform.system()=='Darwin':
        vault=subprocess.run(['fdesetup','status'],capture_output=True,text=True).stdout
        print(('  ok      ' if 'On' in vault else '  À FAIRE ')+'Chiffrement du disque (FileVault)')
    else:print('  ?       Chiffrement du disque : à vérifier sur ce serveur')
    print('  note    Accès réservé à cette machine : passer par un tunnel SSH ou un VPN depuis un autre poste.')
    return 1 if failed else 0

def install(without_models,lift_maintenance=False):
    # Une maintenance active attend une revue : l'installation ne la lève pas sans demande explicite.
    if (ROOT/'.runtime/maintenance.json').exists() and not lift_maintenance:
        print('Maintenance active : examiner la situation, puis relancer avec --lever-maintenance.',file=sys.stderr);return 1
    say('Secrets locaux');secrets_step()
    say('Dépendances Node');node_packages_step()
    say('Démarrage des services');manage('start',ATELIER_INSTALLATION='1')
    say('Création de l’instance');script_steps('after_start')
    if without_models:say('Modèles Ollama ignorés (--sans-modeles) : l’assistant et la recherche ne répondront pas encore.')
    else:
        say('Modèles Ollama');models_step()
        script_steps('after_models')
    say('Vérification');code=doctor()
    print('\nInstallation terminée. Ouvrir '+STACK['entry_url'] if code==0 else '\nInstallation terminée avec des points à corriger, voir ci-dessus.')
    return code

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['install','doctor','start','stop','restart','status'])
    parser.add_argument('--sans-modeles',action='store_true');parser.add_argument('--yes',action='store_true');parser.add_argument('--lever-maintenance',action='store_true')
    args=parser.parse_args();os.umask(0o077)
    try:
        if args.action=='install':sys.exit(install(args.sans_modeles,args.lever_maintenance))
        if args.action=='doctor':sys.exit(doctor())
        manage(args.action)
    except subprocess.CalledProcessError as exc:
        print('\nÉtape interrompue : '+' '.join(str(x) for x in exc.cmd)[:160]+'\nJournaux : .runtime/lifecycle/ . Corriger, puis relancer avec --lever-maintenance : la commande reprend sans rien écraser.',file=sys.stderr)
        sys.exit(1)

if __name__=='__main__':main()
