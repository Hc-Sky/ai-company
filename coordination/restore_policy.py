"""Réconciliation monotone des retraits ; aucun démarrage ni restauration de bases."""
import copy
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def records(value):
    if not isinstance(value,list):raise ValueError('Registre de retrait invalide')
    seen=set()
    for item in value:
        if not isinstance(item,dict) or any(not isinstance(item.get(k),str) or not item[k].strip() for k in ['context','doc_id']):raise ValueError('Entrée de retrait invalide')
        key=(item['context'],item['doc_id'])
        if key in seen:raise ValueError('Retrait dupliqué dans le registre')
        seen.add(key)
    return copy.deepcopy(value)

def union(*groups):
    # Later groups are the explicit current authority; no group can remove a denial.
    result={}
    for group in groups:
        for item in records(group):result[(item['context'],item['doc_id'])]=item
    return [result[key] for key in sorted(result)]

def floor_path(root):return root/'.runtime/missions/withdrawal-floor.json'

def safe(path,root):
    if not path.resolve().is_relative_to(root.resolve()):raise ValueError('Contrôle hors périmètre')
    for parent in [path,*path.parents]:
        if parent.is_symlink():raise ValueError('Lien symbolique de contrôle interdit')
        if parent==root:break
    return path

def read_floor(root):
    path=safe(floor_path(root),root)
    if not path.exists():return []
    data=json.loads(path.read_text())
    if data.get('schema')!=1:raise ValueError('Garde-fou de retrait invalide')
    return records(data.get('withdrawn_sources'))

def atomic_new_or_replace(path,data):
    temp=path.with_name(path.name+'.'+uuid4().hex+'.tmp')
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)

def preserve_floor(root,value):
    path=safe(floor_path(root),root);path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    combined=union(value,read_floor(root))
    atomic_new_or_replace(path,{'schema':1,'withdrawn_sources':combined})
    return combined

def check_floor(root,cfg):
    expected={(x['context'],x['doc_id']) for x in read_floor(root)}
    actual={(x['context'],x['doc_id']) for x in records(cfg.get('withdrawn_sources',[]))}
    if not expected<=actual:raise ValueError('Configuration antérieure à des retraits connus : réconciliation obligatoire')

def reconcile(archived,current,floor=None):
    if archived.get('company_id')!=current.get('company_id') or not current.get('company_id'):raise ValueError('Archives de sociétés différentes : réconciliation refusée')
    if archived.get('inbox_project_id')!=current.get('inbox_project_id'):raise ValueError('Boîte de réception différente : revue nécessaire')
    for cfg in [archived,current]:
        if not isinstance(cfg.get('contexts'),dict) or not isinstance(cfg.get('catalogues'),dict):raise ValueError('Configuration documentaire invalide')
    result=copy.deepcopy(archived)
    result['withdrawn_sources']=union(archived.get('withdrawn_sources',[]),current.get('withdrawn_sources',[]),[] if floor is None else floor)
    disabled=[]
    for key,entry in result['contexts'].items():
        if key not in current['contexts'] or not current['contexts'][key].get('enabled',True):entry['enabled']=False;disabled.append(key)
    for key,entry in result['catalogues'].items():
        if key not in current['catalogues'] or not current['catalogues'][key].get('enabled',True):entry['enabled']=False
    return result,{'withdrawn_sources_preserved':len(result['withdrawn_sources']),
                   'contexts_forced_disabled':sorted(disabled),'activation_allowed':False,
                   'application_runtimes_started':False,'model_calls':0}

def make_plan(archived,current,floor):
    candidate,summary=reconcile(archived,current,floor)
    return {'schema':1,'operation':'prepare_restored_configuration','archived_sha256':digest(archived),
            'current_sha256':digest(current),'floor_sha256':digest(floor),'candidate_sha256':digest(candidate),
            'summary':summary}

def verify_preparation(plan,archived,current,floor):
    if plan!=make_plan(archived,current,floor):raise ValueError('Plan ou registres modifiés : nouvelle prévisualisation nécessaire')
    return reconcile(archived,current,floor)
