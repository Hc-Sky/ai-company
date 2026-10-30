"""Relais ponctuel de laboratoire, sans serveur réseau et à autorisation fermée.

L'opérateur fixe la mission, le run CMO et le destinataire. Le texte de demande
ne choisit aucune URL, commande, identité, permission ou autre organisation.
"""
import argparse
from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import instance
INSTANCE=instance.load()
COMPANY=INSTANCE['company_id']
PROJECT=INSTANCE['campaign_project_id']
CMO=INSTANCE['agents']['CMO']
WRITER=INSTANCE['agents']['WRITER']
QA=INSTANCE['agents']['QA']
ROUTES={'create_writer_task':(CMO,WRITER),'create_qa_task':(WRITER,QA)}
BASE='http://127.0.0.1:3100/api'
WORK=ROOT/'projects/campaign-demo/recette-delegation'
PRIVATE=ROOT/'.runtime/coordination'

def api(method,path,data=None):
    req=urllib.request.Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:3100'},method=method)
    with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)

def route(lease):
    operation=lease.get('operation','create_writer_task')
    if operation not in ROUTES:raise ValueError('Autorisation inconnue')
    requester,target=ROUTES[operation]
    return operation,requester,target

def workspace(lease):
    if 'workspace_name' not in lease:return WORK
    if lease['workspace_name'] not in {'recette-chaine-001','recette-n8n-001'}:raise ValueError('Espace de travail refusé')
    return ROOT/'projects/campaign-demo'/lease['workspace_name']

def filenames(lease):
    if 'workspace_name' not in lease:return 'demande.json','reponse.json'
    suffix='cmo' if route(lease)[0]=='create_writer_task' else 'writer'
    return 'demande-'+suffix+'.json','reponse-'+suffix+'.json'

def validate_request(d,lease):
    if not isinstance(d,dict) or set(d)!={'operation','request_id','parent_issue_id','assignee_agent_id','title','description'}:
        raise ValueError('Schéma non autorisé')
    operation,requester,target=route(lease)
    if d['operation']!=operation:raise ValueError('Opération refusée')
    if d['request_id']!=lease['request_id']:raise ValueError('Identifiant de demande refusé')
    if d['parent_issue_id']!=lease['parent_issue_id']:raise ValueError('Parent refusé')
    if d['assignee_agent_id']!=target:raise ValueError('Destinataire refusé')
    for name,limit in [('title',120),('description',4000)]:
        if not isinstance(d[name],str) or not d[name].strip() or len(d[name])>limit or '\x00' in d[name]:raise ValueError('Texte invalide')
    return dict(d)

def read_request(path,dir_fd=None):
    if dir_fd is None and path.parent.is_symlink():raise ValueError('Dossier symbolique refusé')
    fd=os.open(path.name if dir_fd is not None else path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=dir_fd)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size>8192:raise ValueError('Fichier refusé')
        data=f.read(8193)
    if len(data)>8192:raise ValueError('Fichier trop grand')
    return json.loads(data)

def receipt(value,dir_fd=None,filename='reponse.json',directory=None):
    directory=directory or WORK
    if filename not in {'reponse.json','reponse-cmo.json','reponse-writer.json'}:raise ValueError('Nom de réponse refusé')
    if dir_fd is None and directory.is_symlink():raise ValueError('Dossier de sortie symbolique refusé')
    tmp=directory/('.reponse-'+str(os.getpid())+'.tmp')
    fd=os.open(tmp.name if dir_fd is not None else tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=dir_fd)
    with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2)
    if dir_fd is None:os.replace(tmp,directory/filename)
    else:os.replace(tmp.name,filename,src_dir_fd=dir_fd,dst_dir_fd=dir_fd)

def process(lease,data,call=api):
    d=validate_request(data,lease)
    operation,requester,target=route(lease)
    # Le parent et le run viennent de l'autorisation opérateur, pas du texte reçu.
    parent=call('GET','/issues/'+lease['parent_issue_id'])
    if parent.get('companyId')!=COMPANY or parent.get('projectId')!=PROJECT or parent.get('assigneeAgentId')!=CMO:
        raise ValueError('Mission hors périmètre')
    run=call('GET','/heartbeat-runs/'+lease['run_id'])
    if run.get('agentId')!=requester or run.get('status')!='running':raise ValueError('Run demandeur inactif')
    source_id=lease.get('source_issue_id',parent['id'])
    if 'source_issue_id' in lease:
        context=run.get('contextSnapshot') or {}
        if context.get('issueId',context.get('taskId'))!=source_id:raise ValueError('Run non rattaché à la tâche autorisée')
        source=call('GET','/issues/'+source_id)
        if source.get('companyId')!=COMPANY or source.get('projectId')!=PROJECT or source.get('assigneeAgentId')!=requester:raise ValueError('Tâche demandeuse hors périmètre')
        if requester!=CMO and source.get('parentId')!=parent['id']:raise ValueError('Tâche demandeuse hors parent')
    if time.time()>lease['expires_at']:raise ValueError('Autorisation expirée')
    # Une seule demande autorisée ; marqueur fixe pour reprendre après réponse perdue.
    marker='[coordination:'+lease['request_id']+']'
    issues=call('GET','/companies/'+COMPANY+'/issues')
    matches=[i for i in issues if marker in (i.get('description') or '')]
    if len(matches)>1:raise ValueError('Doublon existant à examiner')
    if matches:
        item=matches[0]
        if item.get('parentId')!=parent['id'] or item.get('projectId')!=PROJECT or item.get('assigneeAgentId')!=target:
            raise ValueError('Résultat existant hors périmètre')
        action='existing'
    else:
        item=call('POST','/companies/'+COMPANY+'/issues',{'title':d['title'],'description':d['description']+'\n\n'+marker+'\nDemande appliquée automatiquement par un relais limité. La création seule ne lance aucun agent et n’autorise aucune publication.','status':('backlog' if 'workspace_name' in lease else 'todo'),'assigneeAgentId':target,'parentId':parent['id'],'projectId':PROJECT})
        action='created'
    if item.get('parentId')!=parent['id'] or item.get('assigneeAgentId')!=target or item.get('companyId')!=COMPANY or item.get('projectId')!=PROJECT:
        raise ValueError('Réponse API non conforme')
    return {'status':'PASS','request_id':d['request_id'],'action':action,'issue_id':item['id'],'identifier':item.get('identifier'),'parent_issue_id':parent['id'],'assignee_agent_id':target,'writer_started':False,'target_started_by_relay':False,'publication_authorized':False,'request_sha256':hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--lease',required=True);a=p.parse_args()
    PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    leasepath=Path(a.lease).resolve()
    if leasepath.parent!=PRIVATE.resolve():raise SystemExit('Autorisation attendue dans le dossier privé du relais')
    lease=json.loads(leasepath.read_text())
    active_work=workspace(lease)
    request_name,response_name=filenames(lease)
    # Verrou exclusif de l'unique autorisation, partagé même après redémarrage.
    with ExitStack() as stack, open(PRIVATE/'worker.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        workfd=os.open(active_work,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        stack.callback(os.close,workfd)
        while time.time()<lease['expires_at']:
            try:data=read_request(active_work/request_name,dir_fd=workfd)
            except (FileNotFoundError,json.JSONDecodeError):time.sleep(0.5);continue
            try:
                result=process(lease,data)
                receipt(result,dir_fd=workfd,filename=response_name,directory=active_work)
                (PRIVATE/(lease['request_id']+'-receipt.json')).write_text(json.dumps(result,indent=2))
                print(json.dumps(result,ensure_ascii=False));return
            except Exception as e:
                receipt({'status':'REFUSED','reason':str(e),'publication_authorized':False},dir_fd=workfd,filename=response_name,directory=active_work);raise
        raise SystemExit('Autorisation expirée sans demande traitée')

if __name__=='__main__':main()
