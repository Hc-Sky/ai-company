import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import sys
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware
from rag.common import chunks
from rag.policy import documents
from observability.tracing import traced, carrier
from coordination.lifecycle import maintenance

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / '.runtime/n8n-chain'
ARMED_BRIEF = 'd5964cb1-45c9-457f-a6c7-32c7ef30d415'
STRATEGY = 'f7c9694cb36d291837d49c5f4651350c3231f52b2144a7bccda91559729e7538'
SOURCE_HASHES = {
    'DEMO-001':'7730d06714d2f95bce9877160ee5f2ed98d9008abc2dcad4c0556dcd409fbbb5',
    'DEMO-002':'9387a8814b596c85db12b41ff4b74fc1a6f4fe8fc94a96ced43aefa6754c23c7',
}
RESULT = ROOT / 'docs/recettes/n8n-chaine-001.json'
app = FastAPI(title='Recette locale de campagne', docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost','host.docker.internal','testserver'])


def authenticate(value):
    token = (PRIVATE / 'token').read_text().strip()
    if not value or not secrets.compare_digest(value, token):
        raise HTTPException(401, 'Unauthorized')


def validate_payload(body):
    fields = {'brief_id','project_id','objective','classification','content_source',
              'publication_authorized','strategy_sha256','rag_context'}
    if not isinstance(body,dict) or set(body) != fields:
        raise ValueError('Schéma de brief invalide')
    if body['brief_id'] != ARMED_BRIEF or str(UUID(body['brief_id'])) != body['brief_id']:
        raise ValueError('Brief non armé')
    if body['project_id'] != 'campaign-demo' or body['classification'] != 'demo_public' or body['content_source'] != 'knowledge/company':
        raise ValueError('Périmètre refusé')
    if body['publication_authorized'] is not False or body['strategy_sha256'] != STRATEGY:
        raise ValueError('Autorisation refusée')
    campaign = ROOT / 'projects/campaign-demo'
    if body['objective'] != (campaign / 'brief.md').read_text():
        raise ValueError('La recette exige le brief déjà cadré')
    if hashlib.sha256((campaign / 'strategie.md').read_bytes()).hexdigest() != STRATEGY:
        raise ValueError('Stratégie modifiée')
    context = body['rag_context']
    if not isinstance(context,dict) or set(context) != {'sources'} or not isinstance(context['sources'],list) or len(context['sources']) != 2:
        raise ValueError('Sources absentes')
    current = {m['doc_id']:(p,t,m,h) for p,t,m,h in documents(ROOT / 'knowledge/company')}
    seen = set()
    normalized = []
    for source in context['sources']:
        if not isinstance(source,dict) or set(source) != {'score','source','text','chunk','doc_id','version','content_hash'}:
            raise ValueError('Source invalide')
        p,text,meta,digest = current[source['doc_id']]
        if meta['version'] != '1.0' or digest != SOURCE_HASHES[source['doc_id']]:
            raise ValueError('Corpus différent de la recette approuvée')
        if source['doc_id'] in seen or source['source'] != 'knowledge/company/' + p.name or source['version'] != meta['version'] or source['content_hash'] != digest:
            raise ValueError('Source obsolète ou hors périmètre')
        if type(source['chunk']) is not int or not 0 <= source['chunk'] < len(list(chunks(text))):
            raise ValueError('Extrait inconnu')
        if source['text'] != list(chunks(text))[source['chunk']]:
            raise ValueError('Extrait altéré')
        if type(source['score']) not in (int,float) or not math.isfinite(source['score']) or source['score'] < .5:
            raise ValueError('Pertinence insuffisante')
        if hashlib.sha256((campaign / 'knowledge/company' / p.name).read_bytes()).hexdigest() != digest:
            raise ValueError('Copie de travail différente')
        seen.add(source['doc_id'])
        normalized.append({k:v for k,v in source.items() if k != 'score'})
    if seen != {'DEMO-001','DEMO-002'}:
        raise ValueError('Corpus incomplet')
    # Ranking variations do not turn the same brief into a different mission.
    stable = dict(body,rag_context={'sources':sorted(normalized,key=lambda x:x['doc_id'])})
    return hashlib.sha256(json.dumps(stable,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def write_atomic(path,value):
    temp = path.with_suffix('.tmp')
    fd = os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(value,f,ensure_ascii=False,indent=2)
        f.flush();os.fsync(f.fileno())
    os.replace(temp,path)


def view(job,existing=True):
    try:result = json.loads(RESULT.read_text())
    except (FileNotFoundError,json.JSONDecodeError):result = {}
    return {'brief_id':job['brief_id'],'existing':existing,'status':result.get('status',job['status']),
            'parent_issue_id':result.get('parent_issue_id'),'parent_identifier':result.get('parent_identifier'),
            'qa_verdict':(result.get('qa_verdict') or {}).get('verdict'),
            'completed_stages':[k for k,v in result.get('steps',{}).items() if v.get('status')=='succeeded'],
            'publication_authorized':False,'human_decision':result.get('human_decision','PENDING')}


def accept(body,launch=subprocess.Popen):
    fingerprint = validate_payload(body)
    with open(PRIVATE / 'dispatch.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        ledger = PRIVATE / 'job.json'
        if ledger.exists():
            job = json.loads(ledger.read_text())
            if job['fingerprint'] != fingerprint:
                raise HTTPException(409,'Même identifiant avec un contenu différent')
            return view(job)
        if RESULT.exists() or (PRIVATE / 'manifest.json').exists():
            raise HTTPException(409,'État antérieur à examiner, aucun nouveau lancement')
        write_atomic(PRIVATE / 'manifest.json',body)
        job = {'brief_id':body['brief_id'],'fingerprint':fingerprint,'status':'DISPATCHING'}
        write_atomic(ledger,job)
        # Once committed, a duplicate never spawns a second process, even after a crash.
        log = open(PRIVATE / 'worker.log','a')
        try:
            proc = launch([sys.executable,str(ROOT / 'ops/tester-chaine-complete.py'),
                           '--manifest',str(PRIVATE / 'manifest.json')],cwd=ROOT,
                          stdout=log,stderr=log,start_new_session=True,
                          env={**os.environ,'CHAIN_TRACEPARENT':carrier().get('traceparent','')})
            job.update(pid=proc.pid,status='DISPATCHED')
            write_atomic(ledger,job)
        except Exception:
            job['status']='DISPATCH_FAILED_REQUIRES_REVIEW';write_atomic(ledger,job)
            raise HTTPException(503,'Lancement interrompu ; revue nécessaire, aucun rejeu automatique')
        finally:
            log.close()
        return view(job,existing=False)


@app.get('/health')
def health():
    return {'status':'alive','scope':'single-demo-campaign'}


@app.post('/campaign',status_code=202)
async def campaign(request:Request,x_chain_token:str|None=Header(default=None)):
    authenticate(x_chain_token)
    if maintenance():raise HTTPException(503,'Maintenance du laboratoire')
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data)>32768:raise HTTPException(413,'Payload trop grand')
    try:
        body=json.loads(data)
        # Validate before starting a trace: no arbitrary metadata from request text.
        validate_payload(body)
        with traced('n8n.accept-campaign',{'brief.id':body['brief_id'],'openinference.span.kind':'CHAIN'}):
            return accept(body)
    except (ValueError,KeyError,TypeError):
        raise HTTPException(422,'Brief ou sources refusés')


@app.get('/campaign/{brief_id}')
def status(brief_id:str,x_chain_token:str|None=Header(default=None)):
    authenticate(x_chain_token)
    if brief_id!=ARMED_BRIEF or not (PRIVATE / 'job.json').exists():
        raise HTTPException(404,'Brief inconnu')
    return view(json.loads((PRIVATE / 'job.json').read_text()))
