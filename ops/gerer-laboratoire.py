"""Arrêt et démarrage locaux, avec maintenance persistante et identité des processus."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination.lifecycle import MAINTENANCE,process_identity,same_process

SERVICES=[('paperclip',3100,'paperclipai run','start-paperclip.command','/api/health'),
          ('rag',8008,'uvicorn rag.service:app','start-rag.command','/health'),
          ('coordination',8010,'uvicorn coordination.service:app','start-coordination.command','/health'),
          ('benchmark',8011,'uvicorn coordination.benchmark:app','start-benchmark.command','/health'),
          ('missions',8012,'uvicorn coordination.missions:app','start-missions.command','/health')]
CONTAINERS=['ai-company-lab-'+x+'-1' for x in ['n8n','phoenix','qdrant','db']]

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
    return bool(identity and service[2] in identity['command'] and
        (str(ROOT)+'/' in identity['command'] or
         identity.get('cwd')==str(ROOT) and identity['command'].startswith('.runtime/rag-venv/bin/python ')))

def quiescent(require_paperclip=True):
    for p in (ROOT/'.runtime/missions/jobs').glob('*.json'):
        job=json.loads(p.read_text())
        if job.get('status') in {'FRAMING','EXECUTING'}:raise RuntimeError('Mission active ou interrompue à examiner avant arrêt : '+job.get('identifier',p.stem))
        if job.get('status') in {'INTERRUPTED_REQUIRES_REVIEW','STOPPED_REVIEW_REQUIRED','DISPATCH_FAILED_REQUIRES_REVIEW'} and any(not step.get('restored_and_paused') for step in job.get('steps',{}).values()):
            raise RuntimeError('Configuration temporaire à récupérer : '+job.get('identifier',p.stem))
    if not require_paperclip:return
    with urllib.request.urlopen('http://127.0.0.1:3100/api/companies/82309ef1-d0f8-4d02-9082-ee43d1aa8cda/agents',timeout=10) as r:agents=json.load(r)
    if not all(a['status']=='paused' for a in agents):raise RuntimeError('Mettre les agents en pause avant arrêt')
    with urllib.request.urlopen('http://127.0.0.1:3100/api/companies/82309ef1-d0f8-4d02-9082-ee43d1aa8cda/live-runs',timeout=10) as r:runs=json.load(r)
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
        subprocess.run(['docker','stop','--time','30',*CONTAINERS],check=True,stdout=subprocess.DEVNULL)

def start():
    maintenance_on()
    if not healthy(11434,'/api/tags'):raise RuntimeError('Ouvrir Ollama avant le démarrage')
    subprocess.run(['bash',str(ROOT/'ops/start-infra.command')],check=True,stdout=subprocess.DEVNULL)
    logs=ROOT/'.runtime/lifecycle';logs.mkdir(mode=0o700,exist_ok=True)
    for service in SERVICES:
        identity=listener(service[1])
        if identity and not owned(service,identity):raise RuntimeError('Port occupé par un processus étranger : '+service[0])
        if not identity:
            with (logs/(service[0]+'.log')).open('ab') as log:
                subprocess.Popen(['bash',str(ROOT/'ops'/service[3])],cwd=ROOT,stdout=log,stderr=log,start_new_session=True)
        deadline=time.monotonic()+90
        while not healthy(service[1],service[4]) and time.monotonic()<deadline:time.sleep(.5)
        if not healthy(service[1],service[4]):raise RuntimeError('Service non prêt : '+service[0])
    # Unexpected jobs stay frozen, even after a successful application restart.
    quiescent()
    MAINTENANCE.unlink(missing_ok=True)

def status():
    return {'maintenance':MAINTENANCE.exists(),'services':{s[0]:healthy(s[1],s[4]) for s in SERVICES},
            'dependencies':{k:healthy(p,h) for k,p,h in [('ollama',11434,'/api/tags'),('n8n',5678,'/healthz'),('qdrant',6333,'/healthz'),('phoenix',6006,'/healthz')]}}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['status','start','stop','restart','maintenance'])
    args=parser.parse_args();os.umask(0o077)
    if args.action=='status':print(json.dumps(status()));return
    (ROOT/'.runtime').mkdir(exist_ok=True)
    with (ROOT/'.runtime/lifecycle.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='maintenance':maintenance_on()
        if args.action in {'stop','restart'}:stop()
        if args.action in {'start','restart'}:start()
    print(json.dumps(status()))

if __name__=='__main__':main()
