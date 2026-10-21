"""Mission réelle unique : contexte RAG isolé et lancement depuis n8n."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from qdrant_client import models as m
from rag.common import clients, embed, chunks
from rag.policy import validate_vectors
from observability.tracing import traced, attributes, carrier
from coordination.lifecycle import maintenance

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'projects/benchmark-la-belle-table'
PRIVATE=ROOT/'.runtime/benchmark-lbt'
MANIFEST=WORK/'sources-manifest.json'
STATE=WORK/'EXECUTION.json'
MISSION='LBT-BENCHMARK-001'
BRIEF_ID='53cfaa10-721e-4cf6-870f-9fed96f45083'
COLLECTION='lbt_benchmark_public_001'
app=FastAPI(title='Benchmark réel borné',docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','host.docker.internal','testserver'])

def authenticate(token):
    expected=(ROOT/'.runtime/n8n-chain/token').read_text().strip()
    if not token or not secrets.compare_digest(token,expected):raise HTTPException(401,'Unauthorized')

def validate_body(body):
    if not isinstance(body,dict) or set(body)!={'mission_id','publication_authorized'} or body['mission_id']!=MISSION or body['publication_authorized'] is not False:raise ValueError('Mission non autorisée')

def frozen_sources():
    manifest=json.loads(MANIFEST.read_text())
    if manifest['mission']!=MISSION or len(manifest['documents'])!=11:raise ValueError('Corpus inattendu')
    for row in manifest['documents']:
        path=WORK/row['path']
        if path.is_symlink() or path.parent!=WORK/'sources' or row['classification']!='public_business':raise ValueError('Source hors périmètre')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Source modifiée')
    return manifest

def write(path,value):
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');os.replace(temporary,path)

def prepare_index():
    manifest=frozen_sources();q,ollama=clients();points=[];dimension=None
    for row in manifest['documents']:
        texts=list(chunks((WORK/row['path']).read_text()))
        vectors=embed(ollama,texts);dimension=validate_vectors(vectors,len(texts),dimension)
        for index,(text,vector) in enumerate(zip(texts,vectors)):
            points.append(m.PointStruct(id=str(uuid4()),vector=vector,payload={**row,'text':text,'chunk':index}))
    if q.collection_exists(COLLECTION):raise RuntimeError('Collection déjà existante : pas de réindexation silencieuse')
    q.create_collection(COLLECTION,vectors_config=m.VectorParams(size=dimension,distance=m.Distance.COSINE))
    q.upsert(COLLECTION,points=points,wait=True)
    if q.count(COLLECTION,exact=True).count!=len(points):raise RuntimeError('Index incomplet')
    write(WORK/'INDEX.json',{'collection':COLLECTION,'documents':len(manifest['documents']),'points':len(points),'manifest_sha256':hashlib.sha256(MANIFEST.read_bytes()).hexdigest()})

def get_context():
    manifest=frozen_sources();q,ollama=clients()
    if (WORK/'contexte-rag.json').exists():
        saved=json.loads((WORK/'contexte-rag.json').read_text())
        if saved['mission_id']!=MISSION or {r['doc_id'] for r in saved['results']}!={r['doc_id'] for r in manifest['documents']}:raise ValueError('Contexte existant invalide')
        for row in saved['results']:
            source=next(x for x in manifest['documents'] if x['doc_id']==row['doc_id'])
            if row['sha256']!=source['sha256'] or row['text']!=list(chunks((WORK/source['path']).read_text()))[row['chunk']]:raise ValueError('Contexte modifié')
        return {'mission_id':MISSION,'documents':len(manifest['documents']),'results':len(saved['results']),'context_sha256':hashlib.sha256((WORK/'contexte-rag.json').read_bytes()).hexdigest(),'publication_authorized':False,'existing':True}
    with traced('benchmark.rag',{'brief.id':BRIEF_ID,'openinference.span.kind':'CHAIN'}):
        vector=embed(ollama,['Plateaux traiteur : prix portions délai commande livraison conditions contradictions'])[0]
        validate_vectors([vector],1)
        rows=[]
        with traced('benchmark.qdrant.retrieve',{'openinference.span.kind':'RETRIEVER'}) as span:
            for source in manifest['documents']:
                found=q.query_points(COLLECTION,query=vector,query_filter=m.Filter(must=[
                    m.FieldCondition(key='classification',match=m.MatchValue(value='public_business')),
                    m.FieldCondition(key='doc_id',match=m.MatchValue(value=source['doc_id']))]),limit=2,with_payload=True).points
                if not found:raise ValueError('Document absent de l’index')
                for point in found:
                    p=point.payload
                    if p['sha256']!=source['sha256']:raise ValueError('Index obsolète')
                    expected=list(chunks((WORK/source['path']).read_text()))[p['chunk']]
                    if p['text']!=expected:raise ValueError('Extrait altéré')
                    rows.append({'doc_id':p['doc_id'],'source':p['path'],'url':p['url'],'sha256':p['sha256'],'chunk':p['chunk'],'text':p['text'],'score':float(point.score)})
            attributes(span,{'rag.result_count':len(rows),'rag.document_ids':sorted({r['doc_id'] for r in rows})})
        result={'mission_id':MISSION,'brief_id':BRIEF_ID,'classification':'public_business','retrieval_policy':'Deux fragments par document pour couverture ; sources intégrales disponibles aux agents','results':rows}
        write(WORK/'contexte-rag.json',result)
        return {'mission_id':MISSION,'documents':len(manifest['documents']),'results':len(rows),'context_sha256':hashlib.sha256((WORK/'contexte-rag.json').read_bytes()).hexdigest(),'publication_authorized':False}

def accept(body,spawn=subprocess.Popen):
    validate_body(body);frozen_sources()
    if not (WORK/'contexte-rag.json').exists():raise ValueError('Contexte n8n absent')
    PRIVATE.mkdir(mode=0o700,exist_ok=True)
    with open(PRIVATE/'dispatch.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        ledger=PRIVATE/'job.json'
        fingerprint=hashlib.sha256(MANIFEST.read_bytes()+(WORK/'BRIEF-AGENTS.md').read_bytes()+(WORK/'profils/MANIFEST.json').read_bytes()).hexdigest()
        if ledger.exists():
            prior=json.loads(ledger.read_text())
            if prior['fingerprint']!=fingerprint:raise ValueError('Mission modifiée après lancement')
            return {'mission_id':MISSION,'existing':True,'status':json.loads(STATE.read_text()).get('status') if STATE.exists() else prior['status'],'publication_authorized':False}
        if STATE.exists():raise ValueError('État antérieur sans registre : revue nécessaire')
        job={'mission_id':MISSION,'fingerprint':fingerprint,'status':'DISPATCHING'};write(ledger,job)
        try:
            with open(PRIVATE/'worker.log','a') as log:
                proc=spawn([sys.executable,str(ROOT/'ops/executer-benchmark-reel.py')],cwd=ROOT,stdout=log,stderr=log,start_new_session=True,env={**os.environ,'CHAIN_TRACEPARENT':carrier().get('traceparent','')})
            job.update(pid=proc.pid,status='DISPATCHED');write(ledger,job)
        except Exception:
            job['status']='DISPATCH_FAILED_REQUIRES_REVIEW';write(ledger,job);raise
        return {'mission_id':MISSION,'existing':False,'status':job['status'],'publication_authorized':False}

@app.get('/health')
def health():return {'status':'alive','scope':MISSION}

@app.post('/context')
def context(body:dict,x_chain_token:str|None=Header(default=None)):
    authenticate(x_chain_token)
    try:validate_body(body);return get_context()
    except ValueError:raise HTTPException(422,'Contexte refusé')

@app.post('/benchmark',status_code=202)
def dispatch(body:dict,x_chain_token:str|None=Header(default=None)):
    authenticate(x_chain_token)
    if maintenance():raise HTTPException(503,'Maintenance du laboratoire')
    try:
        with traced('n8n.benchmark.accept',{'brief.id':BRIEF_ID,'openinference.span.kind':'CHAIN'}):return accept(body)
    except ValueError:raise HTTPException(422,'Mission refusée')
