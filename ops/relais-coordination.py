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
import time
import urllib.request

COMPANY='82309ef1-d0f8-4d02-9082-ee43d1aa8cda'
PROJECT='4c9d3ed5-9175-4921-be40-afe7f84dc883'
CMO='88c6687d-11af-41d6-9c6b-5f8fc96d5f9b'
WRITER='64f7c1ab-f89b-4748-a2a5-5d246df58f0a'
BASE='http://127.0.0.1:3100/api'
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'projects/campaign-demo/recette-delegation'
PRIVATE=ROOT/'.runtime/coordination'

def api(method,path,data=None):
    req=urllib.request.Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:3100'},method=method)
    with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)

def validate_request(d,lease):
    if not isinstance(d,dict) or set(d)!={'operation','request_id','parent_issue_id','assignee_agent_id','title','description'}:
        raise ValueError('Schéma non autorisé')
    if d['operation']!='create_writer_task':raise ValueError('Opération refusée')
    if d['request_id']!=lease['request_id']:raise ValueError('Identifiant de demande refusé')
    if d['parent_issue_id']!=lease['parent_issue_id']:raise ValueError('Parent refusé')
    if d['assignee_agent_id']!=WRITER:raise ValueError('Destinataire refusé')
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

def receipt(value,dir_fd=None):
    if dir_fd is None and WORK.is_symlink():raise ValueError('Dossier de sortie symbolique refusé')
    tmp=WORK/('.reponse-'+str(os.getpid())+'.tmp')
    fd=os.open(tmp.name if dir_fd is not None else tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=dir_fd)
    with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False,indent=2)
    if dir_fd is None:os.replace(tmp,WORK/'reponse.json')
    else:os.replace(tmp.name,'reponse.json',src_dir_fd=dir_fd,dst_dir_fd=dir_fd)

def process(lease,data,call=api):
    d=validate_request(data,lease)
    # Le parent et le run viennent de l'autorisation opérateur, pas du texte reçu.
    parent=call('GET','/issues/'+lease['parent_issue_id'])
    if parent.get('companyId')!=COMPANY or parent.get('projectId')!=PROJECT or parent.get('assigneeAgentId')!=CMO:
        raise ValueError('Mission hors périmètre')
    run=call('GET','/heartbeat-runs/'+lease['run_id'])
    if run.get('agentId')!=CMO or run.get('status')!='running':raise ValueError('Run CMO inactif')
    if time.time()>lease['expires_at']:raise ValueError('Autorisation expirée')
    # Une seule demande autorisée ; marqueur fixe pour reprendre après réponse perdue.
    marker='[coordination:'+lease['request_id']+']'
    issues=call('GET','/companies/'+COMPANY+'/issues')
    matches=[i for i in issues if marker in (i.get('description') or '')]
    if len(matches)>1:raise ValueError('Doublon existant à examiner')
    if matches:
        item=matches[0]
        if item.get('parentId')!=parent['id'] or item.get('projectId')!=PROJECT or item.get('assigneeAgentId')!=WRITER:
            raise ValueError('Résultat existant hors périmètre')
        action='existing'
    else:
        item=call('POST','/companies/'+COMPANY+'/issues',{'title':d['title'],'description':d['description']+'\n\n'+marker+'\nDemande du CMO appliquée automatiquement par un relais de recette limité. Aucun lancement du Writer ni publication.','status':'todo','assigneeAgentId':WRITER,'parentId':parent['id'],'projectId':PROJECT})
        action='created'
    if item.get('parentId')!=parent['id'] or item.get('assigneeAgentId')!=WRITER or item.get('companyId')!=COMPANY or item.get('projectId')!=PROJECT:
        raise ValueError('Réponse API non conforme')
    return {'status':'PASS','request_id':d['request_id'],'action':action,'issue_id':item['id'],'identifier':item.get('identifier'),'parent_issue_id':parent['id'],'assignee_agent_id':WRITER,'writer_started':False,'publication_authorized':False,'request_sha256':hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False).encode()).hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument('--lease',required=True);a=p.parse_args()
    PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    leasepath=Path(a.lease).resolve()
    if leasepath.parent!=PRIVATE.resolve():raise SystemExit('Autorisation attendue dans le dossier privé du relais')
    lease=json.loads(leasepath.read_text())
    # Verrou exclusif de l'unique autorisation, partagé même après redémarrage.
    with ExitStack() as stack, open(PRIVATE/'worker.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        workfd=os.open(WORK,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        stack.callback(os.close,workfd)
        while time.time()<lease['expires_at']:
            try:data=read_request(WORK/'demande.json',dir_fd=workfd)
            except (FileNotFoundError,json.JSONDecodeError):time.sleep(0.5);continue
            try:
                result=process(lease,data)
                receipt(result,dir_fd=workfd)
                (PRIVATE/(lease['request_id']+'-receipt.json')).write_text(json.dumps(result,indent=2))
                print(json.dumps(result,ensure_ascii=False));return
            except Exception as e:
                receipt({'status':'REFUSED','reason':str(e),'publication_authorized':False},dir_fd=workfd);raise
        raise SystemExit('Autorisation expirée sans demande traitée')

if __name__=='__main__':main()
