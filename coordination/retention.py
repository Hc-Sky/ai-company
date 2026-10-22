"""Retrait documentaire et inventaire non destructif des copies connues."""
import copy
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4
from rag import catalogues as c
from coordination.restore_policy import preserve_floor

UNCOVERED=[
    'Contenu dérivé des livrables et commentaires Paperclip : revue nécessaire',
    'Journaux Paperclip, n8n et anciennes sessions : revue nécessaire',
    'Historique Git : copie conservée, aucune réécriture automatique',
    'Archives chiffrées : contenu non inspecté, aucune suppression automatique',
    'Copies externes ou fournisseur de modèle : non contrôlées par cet inventaire',
]

def digest(data):return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def inventory(root,cfg,context,doc_id):
    if c.withdrawn(cfg,context,doc_id):raise ValueError('Source déjà retirée ; conserver le registre de retrait')
    # Withdrawal must remain possible for an expired, disabled or missing source.
    # Trust the pinned manifest, never a modified document, for the document identity.
    entry=cfg['contexts'].get(context)
    if not entry or entry['catalogue'] not in cfg['catalogues']:raise ValueError('Contexte non enregistré')
    cat=cfg['catalogues'][entry['catalogue']]
    manifest=c.inside(root/cat['manifest'],root/'projects')
    if not manifest.is_file() or c.sha(manifest)!=cat['manifest_sha256']:raise ValueError('Manifeste modifié ou supprimé : revue opérateur nécessaire')
    rows=json.loads(manifest.read_text())['documents']
    if not 1<=len(rows)<=24 or len({x['doc_id'] for x in rows})!=len(rows):raise ValueError('Manifeste invalide')
    row=next((r for r in rows if r['doc_id']==doc_id),None)
    if not row:raise ValueError('Source absente du contexte demandé')
    copies=[];uncertain=[]
    source=c.inside(manifest.parent/row['path'],manifest.parent/'sources')
    actual=c.sha(source) if source.is_file() else None
    copies.append({'kind':'catalogue_source','path':str(source.relative_to(root)),'sha256':actual,
                   'expected_sha256':row['sha256'],'integrity':'missing' if actual is None else 'unchanged' if actual==row['sha256'] else 'modified'})
    # Scan only declared mission manifests; never grep private logs or arbitrary files.
    for p in sorted((root/'projects/missions').glob('*-v*/sources-manifest.json')):
        c.inside(p,root/'projects/missions')
        entries=json.loads(p.read_text()).get('documents',[])
        for item in entries:
            # Hash identifies the original copy even if its context was later changed.
            if item.get('doc_id')!=doc_id:continue
            if item.get('sha256')!=row['sha256']:
                uncertain.append({'kind':'same_id_other_version_or_context','path':str(p.relative_to(root))});continue
            path=c.inside(p.parent/item['path'],p.parent/'sources')
            copies.append({'kind':'mission_source','path':str(path.relative_to(root)),
                           'sha256':c.sha(path) if path.is_file() else None,'mission_folder':p.parent.name})
    backups=[str(p.relative_to(root)) for p in sorted((root/'backups').glob('*/snapshot.tar.enc')) if p.is_file() and not p.is_symlink()]
    return {'context':context,'doc_id':doc_id,'source_sha256':row['sha256'],'binding':c.binding(cfg,context),
            'known_source_copies':copies,'uncertain_references':uncertain,'encrypted_archives_to_review':backups,
            'other_copy_categories':UNCOVERED,'physical_erasure_complete':False,'automatic_deletion':False}

def plan(root,cfg,context,doc_id):
    data={'schema':1,'operation':'withdraw_source','plan_id':str(uuid4()),
          'created_at':datetime.now(timezone.utc).isoformat(),'config_sha256':digest(cfg),
          'inventory':inventory(root,cfg,context,doc_id)}
    data['plan_sha256']=digest(data)
    return data

def verify_plan(data):
    if data.get('schema')!=1 or data.get('operation')!='withdraw_source':raise ValueError('Plan de retrait inconnu')
    bare={k:v for k,v in data.items() if k!='plan_sha256'}
    if data.get('plan_sha256')!=digest(bare):raise ValueError('Plan modifié : refaire la prévisualisation')

def apply(root,config_path,data):
    verify_plan(data);before=config_path.read_bytes();cfg=json.loads(before)
    old=data['inventory'];context=old['context'];doc_id=old['doc_id']
    # Retry after success is harmless, but an unrelated withdrawal cannot impersonate this plan.
    records=cfg.get('withdrawn_sources',[])
    if any(r.get('plan_id')==data['plan_id'] and r.get('context')==context and r.get('doc_id')==doc_id for r in records):
        return {'status':'ALREADY_WITHDRAWN','model_calls':0,'physical_erasure_complete':False}
    if digest(cfg)!=data['config_sha256']:raise ValueError('Configuration modifiée : refaire la prévisualisation')
    current=inventory(root,cfg,context,doc_id)
    if digest(current)!=digest(old):raise ValueError('Copies ou références modifiées : refaire la prévisualisation')
    updated=copy.deepcopy(cfg)
    updated.setdefault('withdrawn_sources',[]).append({'context':context,'doc_id':doc_id,
        'source_sha256':old['source_sha256'],'withdrawn_at':datetime.now(timezone.utc).isoformat(),
        'plan_id':data['plan_id'],'reason':'operator_withdrawal'})
    if config_path.read_bytes()!=before:raise ValueError('Configuration modifiée pendant le contrôle')
    temp=config_path.with_suffix('.withdrawal.tmp')
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(updated,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    try:
        if config_path.read_bytes()!=before:raise ValueError('Configuration modifiée avant activation')
        # Persist denials first: a crash before config replacement fails closed on reads.
        combined=preserve_floor(root,updated['withdrawn_sources'])
        if combined!=updated['withdrawn_sources']:
            updated['withdrawn_sources']=combined
            with temp.open('w') as f:
                json.dump(updated,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        if config_path.read_bytes()!=before:raise ValueError('Configuration modifiée après conservation du garde-fou')
        os.replace(temp,config_path)
    finally:temp.unlink(missing_ok=True)
    return {'status':'WITHDRAWN_FOR_FUTURE_USE','context':context,'doc_id':doc_id,
            'model_calls':0,'physical_erasure_complete':False,'copies_deleted':0}
