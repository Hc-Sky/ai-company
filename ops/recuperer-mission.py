"""Restauration explicite après interruption ; aucun lancement ou rejeu de modèle."""
import argparse
import fcntl
import hashlib
import json
import os
import signal
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import instance,missions as m
from coordination.lifecycle import maintenance,same_process

AGENTS={role:aid for role,aid in instance.load()['agents'].items() if role in {'CMO','WRITER','QA'}}

def stop_worker(job):
    if not maintenance():raise ValueError('Maintenance obligatoire')
    identity=job.get('process_identity')
    if not same_process(identity):return
    expected=str(ROOT/'ops/executer-mission.py')+' '+m.uuid(job['issue_id'])+' '+job['phase']
    if identity.get('cwd')!=str(ROOT) or not identity['command'].endswith(expected):raise ValueError('Processus hors périmètre : arrêt refusé')
    if not same_process(identity):raise ValueError('Identité modifiée avant arrêt')
    os.kill(identity['pid'],signal.SIGTERM)
    deadline=time.monotonic()+10
    while same_process(identity) and time.monotonic()<deadline:time.sleep(.2)
    if same_process(identity):raise ValueError('Worker encore actif ; aucun arrêt forcé')

def recover(job):
    if not maintenance():raise ValueError('Maintenance obligatoire avant récupération')
    if same_process(job.get('process_identity')):raise ValueError('Le worker existe encore : attendre son arrêt')
    if job.get('status') not in {'FRAMING','EXECUTING','INTERRUPTED_REQUIRES_REVIEW','STOPPED_REVIEW_REQUIRED','DISPATCH_FAILED_REQUIRES_REVIEW'}:raise ValueError('État non récupérable par cette commande')
    version=job['version']
    if type(version) is not int or version<1:raise ValueError('Version invalide')
    if job['phase'] not in {'frame','clarify','execute'}:raise ValueError('Phase inconnue')
    folder=m.PRIVATE/m.uuid(job['issue_id'])/f'v{version}-{job["phase"]}'
    plans=[]
    for stage,step in job.get('steps',{}).items():
        if step.get('restored_and_paused'):continue
        role='CMO' if stage.startswith(('CMO_CLARIFY_','CMO_REPRISE_')) else 'WRITER' if stage.startswith('WRITER_REPRISE_') else 'QA' if stage.startswith('QA_REPRISE_') else {'WRITER_REVISION':'WRITER','QA_RECHECK':'QA'}.get(stage,stage)
        if role not in AGENTS or (step['agent_id']!=AGENTS[role] and not (role=='WRITER' and step.get('metier'))):raise ValueError('Agent hors périmètre')
        snapshot=m.within(folder/(stage+'-original.json'),m.PRIVATE)
        original=json.loads(snapshot.read_text());aid=step['agent_id'];agent=m.api('GET','/agents/'+aid)
        if original['agent']['id']!=aid:raise ValueError('Snapshot agent incohérent')
        now=m.api('GET','/agents/'+aid+'/instructions-bundle/file?path=AGENTS.md')
        known={hashlib.sha256(original['instructions']['content'].encode()).hexdigest(),step.get('injected_instructions_sha256')}
        if hashlib.sha256(now['content'].encode()).hexdigest() not in known:raise ValueError('Instructions modifiées en dehors de la mission : revue manuelle')
        if agent['adapterConfig'] not in [original['agent']['adapterConfig'],step.get('configured_adapter')]:raise ValueError('Configuration agent inconnue : revue manuelle')
        if agent['runtimeConfig'] not in [original['agent']['runtimeConfig'],step.get('configured_runtime')]:raise ValueError('Réveils agent inconnus : revue manuelle')
        runs=m.api('GET','/companies/'+m.config()['company_id']+'/live-runs')
        if not isinstance(runs,list):raise ValueError('Format des exécutions à examiner')
        runs=[r for r in runs if r['agentId']==aid]
        if any(r['id']!=step.get('run_id') for r in runs):raise ValueError('Exécution non enregistrée : revue manuelle')
        run=None
        if step.get('run_id'):
            run=m.api('GET','/heartbeat-runs/'+step['run_id'])
            if run['agentId']!=aid or (run.get('contextSnapshot') or {}).get('issueId')!=step['issue_id']:raise ValueError('Exécution hors périmètre')
        plans.append((step,aid,original,now,run))
    for step,aid,original,now,run in plans:
        if run and run['status'] in {'queued','running'}:
            m.api('POST','/heartbeat-runs/'+run['id']+'/cancel',{})
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                if m.api('GET','/heartbeat-runs/'+run['id'])['status'] not in {'queued','running'}:break
                time.sleep(.3)
            else:raise ValueError('Annulation non confirmée')
        m.api('POST','/agents/'+aid+'/pause',{})
        m.api('PATCH','/agents/'+aid,{'adapterConfig':original['agent']['adapterConfig'],'runtimeConfig':original['agent']['runtimeConfig']})
        if now['content']!=original['instructions']['content']:
            m.api('PUT','/agents/'+aid+'/instructions-bundle/file',{'path':'AGENTS.md','content':original['instructions']['content'],'baseHash':now['contentHash']})
        observed=m.api('GET','/agents/'+aid);text=m.api('GET','/agents/'+aid+'/instructions-bundle/file?path=AGENTS.md')
        if observed['status']!='paused' or any(observed[k]!=original['agent'][k] for k in ['adapterConfig','runtimeConfig']) or text['content']!=original['instructions']['content']:raise ValueError('Restauration non confirmée')
        step['restored_and_paused']=True;m.save(job)
    job.update(status='RECOVERED_REVIEW_REQUIRED',recovery={'at':time.time(),'model_calls':0,'automatic_replay':False,'restored_steps':len(plans)})
    m.save(job)
    return job['recovery']

def main():
    parser=argparse.ArgumentParser();parser.add_argument('issue_id');parser.add_argument('--stop-worker',action='store_true');args=parser.parse_args();os.umask(0o077)
    with (m.PRIVATE/'dispatch.lock').open('a') as dispatch:
        fcntl.flock(dispatch,fcntl.LOCK_EX|fcntl.LOCK_NB)
        job=json.loads(m.path_for(args.issue_id).read_text())
        if args.stop_worker:stop_worker(job)
        with (m.PRIVATE/'agents.lock').open('a') as agents:
            fcntl.flock(agents,fcntl.LOCK_EX|fcntl.LOCK_NB);result=recover(job)
        m.comment(job,'Récupération opérateur : configurations et instructions restaurées, agents en pause. Aucun appel modèle rejoué. Examiner les livrables existants avant de préparer une nouvelle mission explicite.')
    print(json.dumps(result))

if __name__=='__main__':main()
