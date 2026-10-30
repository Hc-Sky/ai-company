"""Arrêt et démarrage locaux, avec maintenance persistante et identité des processus."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import instance
from coordination.lifecycle import MAINTENANCE,process_identity,same_process

SERVICES=[('paperclip',3100,'paperclipai run','start-paperclip.command','/api/health'),
          ('rag',8008,'uvicorn rag.service:app','start-rag.command','/health'),
          ('coordination',8010,'uvicorn coordination.service:app','start-coordination.command','/health'),
          ('benchmark',8011,'uvicorn coordination.benchmark:app','start-benchmark.command','/health'),
          ('missions',8012,'uvicorn coordination.missions:app','start-missions.command','/health')]
MACOS=platform.system()=='Darwin'
# Sous Linux, Ollama et le relais vers l'hôte sont des conteneurs (infra/compose.linux.yaml).
CONTAINERS=['ai-company-lab-'+x+'-1' for x in ['n8n','phoenix','qdrant','db']+([] if MACOS else ['ollama','relais-hote'])]
DOCKER=shutil.which('docker') or '/Applications/Docker.app/Contents/Resources/bin/docker'
COMPANY=instance.load()['company_id']
OPERATION_LOG=None
FRIENDLY=False
SERVICE_LABELS={'paperclip':'Paperclip','rag':'recherche documentaire','coordination':'liaison des campagnes','benchmark':'liaison des benchmarks','missions':'superviseur des missions'}

def progress(message):
    if FRIENDLY:print(message,flush=True)

def wait_ready(check,label,timeout):
    deadline=time.monotonic()+timeout;next_notice=0
    while not check():
        if time.monotonic()>=deadline:raise RuntimeError(label+' ne répond pas encore. Relancer le lanceur après vérification de l’application.')
        if time.monotonic()>=next_notice:
            progress('En attente : '+label+'…');next_notice=time.monotonic()+15
        time.sleep(2)

def docker_ready():
    try:return subprocess.run([DOCKER,'info','--format','{{.ServerVersion}}'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5).returncode==0
    except (OSError,subprocess.TimeoutExpired):return False

def open_app(path):
    if not Path(path).is_dir():raise RuntimeError('Application absente : '+Path(path).stem)
    result=subprocess.run(['/usr/bin/open','-g','-a',path],capture_output=True,timeout=15)
    if result.returncode:raise RuntimeError('Impossible d’ouvrir '+Path(path).stem+'. Ouvrir cette application puis relancer le lanceur.')

def dependencies():
    if not docker_ready():
        if not MACOS:raise RuntimeError('Docker ne répond pas : démarrer le service docker, puis relancer.')
        progress('Ouverture de Docker Desktop…');open_app('/Applications/Docker.app')
        wait_ready(docker_ready,'Docker Desktop',180)
    progress('Docker prêt.')
    if MACOS and not healthy(11434,'/api/tags'):
        if listener(11434):raise RuntimeError('Le port Ollama est occupé mais ne répond pas correctement.')
        progress('Ouverture d’Ollama…');open_app('/Applications/Ollama.app')
        wait_ready(lambda:healthy(11434,'/api/tags'),'Ollama',90)
    if MACOS:progress('Ollama prêt.')

def knowledge_status():
    # Read-only checks: no download, indexing, embedding or agent execution.
    from qdrant_client.http.exceptions import UnexpectedResponse
    from rag.common import clients
    from rag import catalogues
    cfg=json.loads((ROOT/'coordination/missions-config.json').read_text())
    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=5) as r:models=json.load(r)['models']
    warnings=[]
    # Seule l'installation démarre les services avant de télécharger les modèles ; sinon ce manque bloque la reprise.
    if not any(x['name'].split(':')[0]=='nomic-embed-text' for x in models):
        if os.environ.get('ATELIER_INSTALLATION')!='1':raise RuntimeError('Modèle documentaire nomic-embed-text absent ; installation à reprendre.')
        warnings.append('Le modèle documentaire nomic-embed-text est absent : la recherche ne répondra pas.')
    if not any(x['name']=='qwen3:4b-instruct' for x in models):warnings.append('Le modèle de l’atelier Ollama est absent.')
    q,_=clients()
    for context,entry in cfg['contexts'].items():
        if not entry.get('enabled',True):continue
        try:
            manifest,rows=catalogues.load(ROOT,cfg,context)
            catalogues.verify_index(q,catalogues.binding(cfg,context)['collection'],catalogues.expected_points(manifest,rows))
        # Sur une instance neuve, les corpus privés et leurs index n'existent pas encore.
        except (ValueError,OSError,UnexpectedResponse):warnings.append('Connaissances à réviser : '+entry['name']+' ; les missions de ce contexte seront refusées.')
    return warnings

def healthy(port,path):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}'+path,timeout=2) as r:return r.status==200
    except Exception:return False

def listener(port):
    out=subprocess.run(['lsof','-nP','-tiTCP:'+str(port),'-sTCP:LISTEN'],capture_output=True,text=True)
    pids=set(out.stdout.split())
    if len(pids)>1:raise RuntimeError('Plusieurs processus sur le port '+str(port))
    return process_identity(int(next(iter(pids)))) if pids else None

def owned(service,identity):
    # Au tout premier lancement, Paperclip tourne sous sa commande de configuration initiale.
    marker=service[2] in identity['command'] or service[0]=='paperclip' and 'paperclipai onboard' in identity['command'] if identity else False
    return bool(identity and marker and
        # Sous macOS, un Python Homebrew affiche son chemin réel, hors du projet : le dossier de travail fait foi.
        (str(ROOT)+'/' in identity['command'] or identity.get('cwd')==str(ROOT)))

def quiescent(require_paperclip=True):
    for p in (ROOT/'.runtime/missions/jobs').glob('*.json'):
        job=json.loads(p.read_text())
        if job.get('status') in {'FRAMING','EXECUTING'}:raise RuntimeError('Mission active ou interrompue à examiner avant arrêt : '+job.get('identifier',p.stem))
        if job.get('status') in {'INTERRUPTED_REQUIRES_REVIEW','STOPPED_REVIEW_REQUIRED','DISPATCH_FAILED_REQUIRES_REVIEW'} and any(not step.get('restored_and_paused') for step in job.get('steps',{}).values()):
            raise RuntimeError('Configuration temporaire à récupérer : '+job.get('identifier',p.stem))
    if not require_paperclip:return
    # Première installation : Paperclip démarre avant la création de l'entreprise.
    if not instance.FILE.exists():
        with urllib.request.urlopen('http://127.0.0.1:3100/api/companies',timeout=10) as r:
            if not any(c['id']==COMPANY for c in json.load(r)):return
    with urllib.request.urlopen('http://127.0.0.1:3100/api/companies/'+COMPANY+'/agents',timeout=10) as r:agents=json.load(r)
    if not all(a['status'] in {'paused','pending_approval','terminated'} for a in agents):raise RuntimeError('Mettre les agents en pause avant arrêt')
    with urllib.request.urlopen('http://127.0.0.1:3100/api/companies/'+COMPANY+'/live-runs',timeout=10) as r:runs=json.load(r)
    if runs:raise RuntimeError('Exécution agent encore active : arrêt refusé')

def maintenance_on():
    MAINTENANCE.parent.mkdir(exist_ok=True)
    if not MAINTENANCE.exists():MAINTENANCE.write_text(json.dumps({'reason':'Opération locale de maintenance','since':time.time()}))
    MAINTENANCE.chmod(0o600)

def stop():
    maintenance_on()
    # Lock dispatch before examining jobs: no claim can race the stop preflight.
    with (ROOT/'.runtime/missions/dispatch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        quiescent(require_paperclip=healthy(3100,'/api/health'))
        targets=[]
        for service in reversed(SERVICES):
            identity=listener(service[1])
            if identity and not owned(service,identity):raise RuntimeError('Processus étranger sur '+service[0]+' : arrêt refusé')
            if identity:targets.append((service,identity))
        for service,identity in targets:
            if not same_process(identity):raise RuntimeError('Identité changée avant arrêt : '+service[0])
            os.kill(identity['pid'],signal.SIGTERM)
            deadline=time.monotonic()+30
            while same_process(identity) and time.monotonic()<deadline:time.sleep(.2)
            if same_process(identity):raise RuntimeError('Arrêt gracieux incomplet : '+service[0])
        if docker_ready():subprocess.run([DOCKER,'stop','--time','30',*CONTAINERS],check=True,stdout=subprocess.DEVNULL)

def start():
    maintenance_on()
    dependencies()
    progress('Démarrage des bases, de n8n et de Phoenix…')
    with open(OPERATION_LOG or os.devnull,'ab') as log:
        subprocess.run(['bash',str(ROOT/'ops/start-infra.command')],check=True,stdout=log,stderr=log,timeout=1200)  # Une machine neuve télécharge d'abord ses images.
    for label,port,path in [('Ollama',11434,'/api/tags'),('Qdrant',6333,'/readyz'),('n8n',5678,'/healthz'),('Phoenix',6006,'/healthz')]:
        wait_ready(lambda p=port,h=path:healthy(p,h),label,60)
    logs=ROOT/'.runtime/lifecycle';logs.mkdir(mode=0o700,exist_ok=True)
    for service in SERVICES:
        identity=listener(service[1])
        if identity and not owned(service,identity):raise RuntimeError('Port occupé par un processus étranger : '+service[0])
        progress(('Vérification : ' if identity else 'Démarrage : ')+SERVICE_LABELS[service[0]]+'…')
        child=None
        if not identity:
            with (logs/(service[0]+'.log')).open('ab') as log:
                child=subprocess.Popen(['bash',str(ROOT/'ops'/service[3])],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
        deadline=time.monotonic()+90
        while not healthy(service[1],service[4]) and time.monotonic()<deadline:
            if child and child.poll() is not None:raise RuntimeError('Échec du service '+service[0]+' ; consulter '+str(logs/(service[0]+'.log')))
            time.sleep(.5)
        if not healthy(service[1],service[4]):raise RuntimeError('Service non prêt : '+service[0])
    # Unexpected jobs stay frozen, even after a successful application restart.
    quiescent()
    warnings=knowledge_status()
    MAINTENANCE.unlink(missing_ok=True)
    for warning in warnings:progress('À vérifier : '+warning)
    return warnings

def status():
    return {'maintenance':MAINTENANCE.exists(),'services':{s[0]:healthy(s[1],s[4]) for s in SERVICES},
            'dependencies':{k:healthy(p,h) for k,p,h in [('ollama',11434,'/api/tags'),('n8n',5678,'/healthz'),('qdrant',6333,'/healthz'),('phoenix',6006,'/healthz')]}}

def main():
    global FRIENDLY,OPERATION_LOG
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['status','start','stop','restart','maintenance'])
    parser.add_argument('--friendly',action='store_true',help='Affichage lisible pour le lanceur macOS')
    args=parser.parse_args();os.umask(0o077)
    FRIENDLY=args.friendly
    os.environ['PATH']=os.pathsep.join([str(Path(DOCKER).parent),'/usr/local/bin','/opt/homebrew/bin','/usr/bin','/bin','/usr/sbin','/sbin',os.environ.get('PATH','')])
    if args.action=='status':print(json.dumps(status()));return
    (ROOT/'.runtime').mkdir(exist_ok=True)
    logs=ROOT/'.runtime/lifecycle';logs.mkdir(mode=0o700,exist_ok=True)
    OPERATION_LOG=logs/('operation-'+str(time.time_ns())+'.log')
    warnings=[]
    try:
        with (ROOT/'.runtime/lifecycle.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError('Un démarrage ou un arrêt est déjà en cours. Attendre sa fin.')
            if args.action=='maintenance':maintenance_on()
            if args.action in {'stop','restart'}:stop()
            if args.action in {'start','restart'}:warnings=start()
        result=status();result.update(action=args.action,warnings=warnings)
        if args.action in {'start','restart'}:
            if not all(result['services'].values()) or not all(result['dependencies'].values()) or result['maintenance']:
                maintenance_on();raise RuntimeError('Un service ne répond plus lors du contrôle final.')
        (logs/'dernier-resultat.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        if FRIENDLY:
            progress(('Services démarrés ; des vérifications restent nécessaires (voir ci-dessus).' if warnings else 'Laboratoire prêt.') if args.action in {'start','restart'} else 'Opération terminée.')
            progress('Votre espace : http://127.0.0.1:8012/atelier')
            progress('Tu peux fermer cette fenêtre : les services restent en route.')
        else:print(json.dumps(result))
    except Exception as exc:
        (logs/'dernier-resultat.json').write_text(json.dumps({'action':args.action,'status':'FAILED','error':str(exc),'maintenance':MAINTENANCE.exists()},ensure_ascii=False,indent=2)+'\n')
        if not FRIENDLY:raise
        print('Opération arrêtée : '+str(exc)+'\nDiagnostic : '+str(logs)+'\nLa maintenance reste active si le démarrage est incomplet.',flush=True)
        sys.exit(1)

if __name__=='__main__':main()
