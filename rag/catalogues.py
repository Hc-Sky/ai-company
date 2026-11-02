"""Contrôles documentaires du superviseur ; ne constitue pas une sandbox des agents."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
from uuid import uuid4
from qdrant_client import models as qm
from rag.common import chunks,embed
from rag.policy import validate_vectors
from coordination.restore_policy import check_floor

MODULE_SHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def withdrawn(cfg,context,doc_id):
    records=cfg.get('withdrawn_sources',[])
    if not isinstance(records,list):raise ValueError('Registre de retrait invalide')
    for row in records:
        if not isinstance(row,dict) or not isinstance(row.get('context'),str) or not isinstance(row.get('doc_id'),str):raise ValueError('Registre de retrait invalide')
    return any(row['context']==context and row['doc_id']==doc_id for row in records)

def inside(path,base):
    path=Path(path);base=Path(base)
    if not path.resolve().is_relative_to(base.resolve()):raise ValueError('Chemin documentaire hors périmètre')
    for ancestor in [path,*path.parents]:
        if ancestor.is_symlink():raise ValueError('Lien symbolique documentaire interdit')
        if ancestor==base:break
    return path

def load(root,cfg,context,now=None):
    check_floor(root,cfg)
    now=now or datetime.now(timezone.utc)
    entry=cfg['contexts'].get(context)
    if not entry or not entry.get('enabled',True):raise ValueError('Contexte non autorisé')
    cat=cfg['catalogues'].get(entry['catalogue'])
    if not cat:raise ValueError('Catalogue retiré')
    if not cat.get('enabled',True):raise ValueError('Catalogue révoqué')
    age=cat.get('max_age_days')
    if type(age) is not int or not 1<=age<=90:raise ValueError('Durée de validité documentaire absente ou invalide')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,100}',cat['collection']):raise ValueError('Collection documentaire invalide')
    manifest=inside(root/cat['manifest'],root/'projects')
    if not manifest.is_file() or sha(manifest)!=cat['manifest_sha256']:raise ValueError('Catalogue modifié ou supprimé : nouvelle version nécessaire')
    rows=json.loads(manifest.read_text())['documents']
    if not 1<=len(rows)<=24 or len({r['doc_id'] for r in rows})!=len(rows):raise ValueError('Catalogue invalide')
    total=0
    for row in rows:
        if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{0,79}',row['doc_id']):raise ValueError('Identifiant documentaire invalide')
        if withdrawn(cfg,context,row['doc_id']):raise ValueError('Source retirée par l’opérateur : réutilisation refusée')
        path=inside(manifest.parent/row['path'],manifest.parent/'sources')
        classification=cat.get('classification','public_business')
        if classification not in {'public_business','user_provided'} or row['classification']!=classification:raise ValueError('Classification documentaire refusée')
        if not path.is_file() or sha(path)!=row['sha256']:raise ValueError('Source modifiée ou supprimée')
        if not isinstance(row.get('version'),str) or not row['version'].strip():raise ValueError('Version documentaire absente')
        value=row.get('retrieved_at') or row.get('observed_date')
        try:observed=datetime.fromisoformat(value.replace('Z','+00:00'))
        except (TypeError,ValueError,AttributeError):raise ValueError('Date documentaire absente ou invalide')
        if observed.tzinfo is None:observed=observed.replace(tzinfo=timezone.utc)
        elapsed=(now-observed).total_seconds()
        if elapsed < -86400 or elapsed>age*86400:raise ValueError('Source expirée ou datée dans le futur : révision opérateur nécessaire')
        total+=path.stat().st_size
    if total>150000:raise ValueError('Corpus trop volumineux')
    return manifest,rows

def binding(cfg,context):
    entry=cfg['contexts'].get(context)
    if not entry or entry['catalogue'] not in cfg['catalogues']:raise ValueError('Contexte ou catalogue retiré')
    cat_id=entry['catalogue'];cat=cfg['catalogues'][cat_id]
    return {'context':context,'catalogue':cat_id,'manifest_sha256':cat['manifest_sha256'],'collection':cat['collection']}

def bound(root,cfg,job,now=None):
    scope=job.get('knowledge_binding')
    if not scope or scope!=binding(cfg,job['context']):raise ValueError('Version documentaire de la mission remplacée : nouveau cadrage nécessaire')
    return load(root,cfg,job['context'],now)

def expected_points(manifest,rows):
    return {(row['doc_id'],i):(row,text) for row in rows for i,text in enumerate(chunks((manifest.parent/row['path']).read_text()))}

def check_point(payload,expected):
    if type(payload.get('chunk')) is not int or payload['chunk']<0:raise ValueError('Fragment documentaire invalide')
    key=(payload.get('doc_id'),payload['chunk'])
    if key not in expected:raise ValueError('Fragment hors catalogue autorisé')
    row,text=expected[key]
    if any(payload.get(k)!=row.get(k) for k in ['sha256','classification','version','url']) or payload.get('text')!=text:raise ValueError('Fragment obsolète ou altéré')
    return key

def verify_index(q,collection,expected):
    seen=set();offset=None
    while True:
        points,offset=q.scroll(collection,limit=128,offset=offset,with_payload=True,with_vectors=False)
        for point in points:
            key=check_point(point.payload,expected)
            if key in seen:raise ValueError('Fragment documentaire dupliqué')
            seen.add(key)
        if offset is None:break
        if len(seen)>len(expected):raise ValueError('Index documentaire hors périmètre')
    if seen!=set(expected):raise ValueError('Index documentaire incomplet')

def index(root,cfg,context,q,ollama):
    manifest,rows=load(root,cfg,context);collection=binding(cfg,context)['collection'];expected=expected_points(manifest,rows)
    if q.collection_exists(collection):
        verify_index(q,collection,expected)
        return {'collection':collection,'documents':len(rows),'fragments':len(expected),'created':False}
    points=[];dimension=None
    for row in rows:
        texts=list(chunks((manifest.parent/row['path']).read_text()));vectors=embed(ollama,texts)
        dimension=validate_vectors(vectors,len(texts),dimension)
        for i,(text,vector) in enumerate(zip(texts,vectors)):
            points.append(qm.PointStruct(id=str(uuid4()),vector=vector,payload={**row,'text':text,'chunk':i}))
    q.create_collection(collection,vectors_config=qm.VectorParams(size=dimension,distance=qm.Distance.COSINE))
    q.upsert(collection,points=points,wait=True);verify_index(q,collection,expected)
    return {'collection':collection,'documents':len(rows),'fragments':len(points),'created':True}

def retrieve_ranked(root,cfg,job,query,q,ollama,source_ids=None,limit=10,per_document=3):
    """Les meilleurs fragments sur tout le corpus autorisé. Mêmes contrôles que retrieve ; les pièces hors catalogue sont ignorées."""
    manifest,rows=bound(root,cfg,job);expected=expected_points(manifest,rows)
    ids={r['doc_id'] for r in rows}
    wanted=sorted(ids) if source_ids is None else sorted(set(source_ids)&ids)
    if not wanted:return []
    collection=job['knowledge_binding']['collection']
    verify_index(q,collection,expected)
    vector=embed(ollama,[query])[0];validate_vectors([vector],1)
    results=[]
    for doc_id in wanted:
        row=next(r for r in rows if r['doc_id']==doc_id)
        found=q.query_points(collection,query=vector,query_filter=qm.Filter(must=[
            qm.FieldCondition(key=k,match=qm.MatchValue(value=row[k])) for k in ['doc_id','classification','sha256']]),limit=per_document,with_payload=True).points
        for point in found:
            key=check_point(point.payload,expected)
            if key[0]!=doc_id:raise ValueError('Résultat hors contexte')
            p=point.payload
            results.append((point.score,{k:p[k] for k in ['doc_id','text','chunk','sha256','url','version']}))
    results.sort(key=lambda item:item[0],reverse=True)
    return [row for _,row in results[:limit]]


def retrieve(root,cfg,job,query,q,ollama,source_ids=None):
    manifest,rows=bound(root,cfg,job);expected=expected_points(manifest,rows)
    ids={r['doc_id'] for r in rows}
    if source_ids is None:source_ids=sorted(ids)
    if not source_ids or len(set(source_ids))!=len(source_ids) or not set(source_ids)<=ids:raise ValueError('Demande de source hors contexte')
    collection=job['knowledge_binding']['collection']
    verify_index(q,collection,expected)
    vector=embed(ollama,[query])[0];validate_vectors([vector],1)
    results=[]
    for doc_id in source_ids:
        row=next(r for r in rows if r['doc_id']==doc_id)
        found=q.query_points(collection,query=vector,query_filter=qm.Filter(must=[
            qm.FieldCondition(key=k,match=qm.MatchValue(value=row[k])) for k in ['doc_id','classification','sha256']]),limit=2,with_payload=True).points
        if not found:raise ValueError('Source absente de l’index autorisé')
        for point in found:
            key=check_point(point.payload,expected)
            if key[0]!=doc_id:raise ValueError('Résultat hors contexte')
            p=point.payload
            results.append({k:p[k] for k in ['doc_id','text','chunk','sha256','url','version']})
    return results
