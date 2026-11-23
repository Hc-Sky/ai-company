"""Dépôt Paperclip et transitions fermées pour missions documentaires réutilisables."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
import unicodedata
import urllib.request
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from observability.tracing import traced
from coordination import instance,lessons
from coordination.lifecycle import local_token,maintenance,process_identity,same_process
from rag import catalogues
from coordination import dialogue
from coordination import web_sources
from coordination import capabilities,rendus
from coordination import metiers,professions
from coordination import context_inputs

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/'.runtime/missions'
JOBS=PRIVATE/'jobs'
WORKS=ROOT/'projects/missions'
CONFIG=ROOT/'coordination/missions-config.json'
BASE='http://127.0.0.1:3100/api'
TEAM=['CMO','WRITER','QA']
ACTIVE={'FRAMING','EXECUTING'}
MAX_REPRISES=2
CHILDREN={}
MODULE_SHA256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
app=FastAPI(title='Missions documentaires',docs_url=None,redoc_url=None)
from coordination import acces as _acces
_cfg_acces=_acces.config()  # serveur : nom public du tunnel Cloudflare ; Mac : aucun
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','host.docker.internal','testserver']+([_cfg_acces['hote']] if _cfg_acces else []))
app.middleware('http')(_acces.porte)  # par Cloudflare : jeton Access exigé ; en local : inchangé

def api(method,path,data=None):
    req=urllib.request.Request(BASE+path,data=None if data is None else json.dumps(data).encode(),method=method,headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:3100'})
    with urllib.request.urlopen(req,timeout=15) as response:return json.load(response)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def config():return instance.apply(json.loads(CONFIG.read_text()))
def uuid(value):
    if str(UUID(value))!=value:raise ValueError('Identifiant invalide')
    return value
def path_for(iid):return JOBS/(uuid(iid)+'.json')
def save(job):
    path=path_for(job['issue_id']);tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(job,ensure_ascii=False,indent=2)+'\n');os.chmod(tmp,0o600);os.replace(tmp,path)
def fingerprint(issue):
    return hashlib.sha256(json.dumps({'title':issue['title'],'description':issue.get('description') or ''},ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def normalized(text):return ''.join(c for c in unicodedata.normalize('NFD',text.casefold()) if unicodedata.category(c)!='Mn').strip()
def within(path,base):
    if path.is_symlink() or base.is_symlink() or not path.resolve().is_relative_to(base.resolve()):raise ValueError('Chemin hors périmètre')
    return path

def select_context(issue,cfg):
    body=issue.get('description') or ''
    if len(body)>6000 or not body.strip() or len(issue['title'])>200:raise ValueError('Décrire une mission courte : objectif, résultat attendu et contraintes.')
    match=re.search(r'(?im)^\s*(?:Entreprise|Contexte)\s*:\s*(.+?)\s*$',body)
    available=', '.join(x['name'] for x in cfg['contexts'].values() if x.get('enabled',True))
    if not match:raise ValueError('Ajouter une ligne « Contexte : nom du contexte » parmi : '+available)
    name=normalized(match.group(1))
    for key,row in cfg['contexts'].items():
        if not row.get('enabled',True):continue
        if name in {normalized(key),normalized(row['name']),*(normalized(x) for x in row.get('aliases',[]))}:return key
    raise ValueError('Contexte non activé ou non enregistré. Disponibles : '+available)

def sources(context,cfg):
    return catalogues.load(ROOT,cfg,context)


def current_issue(job,allow_done=False):
    issue=api('GET','/issues/'+job['issue_id']);cfg=config()
    if issue['companyId']!=cfg['company_id'] or issue.get('projectId')!=cfg['inbox_project_id'] or issue.get('parentId'):raise ValueError('Mission déplacée hors de la boîte de réception')
    if issue['status'] in {'cancelled','canceled'} or (issue['status']=='done' and not allow_done):raise ValueError('Mission déjà close')
    if fingerprint(issue)!=job['brief_sha256']:raise ValueError('Demande modifiée : le cadrage précédent ne permet plus de lancer cette version')
    return issue

def work(job):return within(WORKS/(job['issue_id']+'-v'+str(job['version'])),WORKS)
def plan(job):
    folder=work(job);p=folder/'execution/cadrage.json'
    data=json.loads(p.read_text());ids={r['doc_id'] for r in json.loads((folder/'sources-manifest.json').read_text())['documents']}
    if job.get('web_sources'):ids.update(row['doc_id'] for row in web_sources.validate(job,folder,config()))
    fields={'type','summary','deliverables','source_ids','team','ready','missing_information','publication_authorized'}
    unavailable=data.get('type')=='indisponible' and 'capabilities_binding' in job
    if set(data)-{'metier','visuels','rendus'}!=fields or data.get('visuels',0) not in {0,1,2,3} or type(data.get('visuels',0)) is not int or data['type'] not in ({'analyse','benchmark','contenu','indisponible'} if unavailable else {'analyse','benchmark','contenu'}) or type(data['ready']) is not bool or data['publication_authorized'] is not False:raise ValueError('Cadrage hors schéma')
    rendus.valider_cadrage(data.get('rendus',[]))
    row=capabilities.select(job,folder,data['type'])
    expected=[] if unavailable else row['team'] if row else TEAM
    if data['team']!=expected:raise ValueError('Équipe hors du parcours autorisé')
    if 'RESEARCH' in expected:capabilities.specialist(job,folder,config())
    if unavailable and (data['ready'] or data['missing_information'] or data['source_ids']):raise ValueError('Capacité indisponible : aucune clarification ni exécution')
    for key,low,high in [('deliverables',0 if unavailable else 1,5),('source_ids',0 if unavailable else 1,24),('missing_information',0,10)]:
        if not isinstance(data[key],list) or not low<=len(data[key])<=high or any(not isinstance(x,str) or not x.strip() or len(x)>600 for x in data[key]):raise ValueError('Liste de cadrage invalide')
    if not set(data['source_ids'])<=ids or (data['ready'] and data['missing_information']):raise ValueError('Sources ou informations manquantes incompatibles avec le lancement')
    if not isinstance(data['summary'],str) or not 1<=len(data['summary'])<=1500:raise ValueError('Résumé invalide')
    specialty=professions.validate_bound(job,folder)
    if specialty and (data['type']!='analyse' or (data['ready'] and not set(specialty['selection']['sources'])<=set(data['source_ids']))):
        raise ValueError('Le cadrage SEO ne respecte pas le périmètre et les sources désignées.')
    metiers.choisi(job,folder,data)
    return data

def interaction(job,key):
    data=api('GET','/issues/'+job['issue_id']+'/interactions')
    rows=data if isinstance(data,list) else data.get('items',data.get('interactions',[]))
    return next((x for x in rows if x['id']==job.get(key)),None)

def current_knowledge(job):
    cfg=config()
    catalogues.bound(ROOT,cfg,job)
    context=catalogues.inside(ROOT/cfg['contexts'][job['context']]['file'],ROOT/'contexts')
    if not context.is_file() or sha(context)!=job.get('context_sha256'):raise ValueError('Contexte entreprise modifié ou supprimé : nouveau cadrage nécessaire')
    if job.get('web_sources'):web_sources.validate(job,work(job),cfg)
    capabilities.bound(job,work(job))
    capabilities.bound_specialists(job,work(job),cfg)
    professions.validate_bound(job,work(job))
    metiers.lies(job,work(job))
    context_inputs.validate_bound(job,work(job))

def check_launch(job):
    current_issue(job);current_knowledge(job)
    folder=work(job)
    if sha(folder/'execution/cadrage.json')!=job['plan_sha256'] or sha(folder/'execution/cadrage.md')!=job['plan_markdown_sha256']:raise ValueError('Cadrage modifié après présentation')
    if sha(folder/'inputs.json')!=job['inputs_sha256']:raise ValueError('Entrées modifiées')
    data=plan(job)
    if not data['ready']:raise ValueError('Cadrage incomplet')
    approved=interaction(job,'launch_interaction_id')
    if not approved or approved['status']!='accepted':raise ValueError('Lancement non validé')
    return data

def validate_result(job):
    current_knowledge(job)
    folder=work(job);result=json.loads((folder/'execution/verdict-qa.json').read_text())
    if set(result)!={'verdict','report_sha256','findings','publication_authorized'} or result['verdict'] not in {'PASS','NEEDS_REVISION','BLOCKED'} or not isinstance(result['findings'],list) or result['publication_authorized'] is not False:raise ValueError('Verdict QA invalide')
    if result['report_sha256']!=sha(folder/'execution/livrable.md') or (result['verdict']=='PASS' and result['findings']):raise ValueError('Verdict non conforme au livrable')
    return result

def confirm(job,key,title,details,accept_label,reject_label):
    response=api('POST','/issues/'+job['issue_id']+'/interactions',{'kind':'request_confirmation','resolverPolicy':'human_only','idempotencyKey':key+':'+job['issue_id']+':v'+str(job['version']), 'title':title,'continuationPolicy':'none','payload':{'version':1,'prompt':title,'detailsMarkdown':details[:19500],'acceptLabel':accept_label,'rejectLabel':reject_label,'supersedeOnUserComment':True}})
    return response['id']

def comment(job,body):api('POST','/issues/'+job['issue_id']+'/comments',{'body':body})

def claim(job,phase,spawn=subprocess.Popen):
    # Persist before spawning. An uncertain launch is never automatically replayed.
    job.pop('all_agents_paused',None)
    job.update(status='FRAMING' if phase in {'frame','clarify','reframe'} else 'EXECUTING',phase=phase,dispatch_at=time.time(),pid=None);save(job)
    private=PRIVATE/job['issue_id'];private.mkdir(mode=0o700,exist_ok=True)
    try:
        with open(private/('v'+str(job['version'])+'-'+phase+'.log'),'a') as log:
            proc=spawn([sys.executable,str(ROOT/'ops/executer-mission.py'),job['issue_id'],phase],cwd=ROOT,stdout=log,stderr=log,start_new_session=True)
        job['pid']=proc.pid;job['process_identity']=process_identity(proc.pid);save(job);CHILDREN[proc.pid]=proc
    except Exception:
        job['status']='DISPATCH_FAILED_REQUIRES_REVIEW';save(job);raise

def reprises_restantes(job,phase):
    return MAX_REPRISES-sum(r['phase']==phase for r in job.get('reprises',[]))

def demander_reprise(job,phase,motif):
    """Un refus motivé relance le travail, dans la limite prévue. Rien n'est validé sans une nouvelle décision humaine."""
    motif=str(motif or '').strip()
    if not motif or reprises_restantes(job,phase)<=0:return False
    job.setdefault('reprises',[]).append({'numero':len(job.get('reprises',[]))+1,'phase':phase,'motif':motif[:1000],'demandee_le':time.time()})
    job['status']='REPRISE_DEMANDEE';save(job)
    return True

def reconcile(job):
    if job['status']=='REPRISE_DEMANDEE':
        try:current_issue(job);return job['reprises'][-1]['phase']
        except ValueError as exc:
            job.update(status='REVIEW_REQUIRED',error=str(exc));save(job);comment(job,str(exc));return None
    if job['status']=='AWAITING_INFORMATION':
        try:
            current_issue(job)
            phase=dialogue.consume(job,interaction(job,'question_interaction_id'),config())
            if phase:
                sources(job['context'],config())
                if phase=='clarify':current_knowledge(job)
            save(job);return phase
        except ValueError as exc:
            job.update(status='REVIEW_REQUIRED',error=str(exc));save(job);comment(job,str(exc));return None
    if job['status'] not in {'AWAITING_LAUNCH','AWAITING_RESULT'}:return None
    try:
        current_issue(job,allow_done=job['status']=='AWAITING_RESULT')
        key='launch_interaction_id' if job['status']=='AWAITING_LAUNCH' else 'result_interaction_id'
        card=interaction(job,key)
        if card and card['status'] in {'rejected','superseded','cancelled'}:
            job['status']='PLAN_REJECTED' if key=='launch_interaction_id' else 'RESULT_REJECTED';save(job)
            if card['status']=='rejected':lessons.from_rejection(JOBS.parent/'lessons.sqlite',job,card,key)
            if card['status']=='rejected' and demander_reprise(job,'reframe' if key=='launch_interaction_id' else 'rework',(card.get('result') or {}).get('reason')):
                comment(job,'Refus enregistré : le travail reprend avec ce motif, puis revient à votre validation.')
                return None
            comment(job,'Demande à retravailler. Modifier la description pour préparer une nouvelle version ; aucun rejeu automatique des agents.')
            return None
        if not card or card['status']!='accepted':return None
        if key=='launch_interaction_id':check_launch(job);return 'execute'
        verdict=validate_result(job)
        if verdict['verdict']!='PASS' or verdict['report_sha256']!=job['reviewed_report_sha256']:raise ValueError('Le résultat approuvé ne correspond plus au contrôle')
        api('PATCH','/issues/'+job['issue_id'],{'status':'done','comment':'Résultat validé humainement et empreinte conforme au contrôle QA. Mission terminée ; aucune action extérieure autorisée.'})
        job['status']='APPROVED';job['human_accepted_at']=card.get('resolvedAt');save(job)
    except ValueError as exc:
        job['status']='REVIEW_REQUIRED';job['error']=str(exc);save(job);comment(job,str(exc))
    return None

def tick(spawn=subprocess.Popen):
    PRIVATE.mkdir(mode=0o700,parents=True,exist_ok=True);JOBS.mkdir(mode=0o700,exist_ok=True)
    if maintenance():return {'status':'maintenance','model_dispatch':False}
    for pid,proc in list(CHILDREN.items()):
        if proc.poll() is not None:CHILDREN.pop(pid,None)
    with open(PRIVATE/'dispatch.lock','a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {'status':'busy'}
        if maintenance():return {'status':'maintenance','model_dispatch':False}
        cfg=config();jobs=[json.loads(p.read_text()) for p in sorted(JOBS.glob('*.json'))]
        for job in jobs:
            if job['status'] in ACTIVE:
                if not same_process(job.get('process_identity')):
                    if time.time()-job.get('dispatch_at',0)>30:
                        job['status']='INTERRUPTED_REQUIRES_REVIEW';save(job);comment(job,'Processus interrompu : reprise opérateur nécessaire, aucun appel modèle rejoué automatiquement.')
                return {'status':'busy','issue_id':job['issue_id']}
        from coordination import agence_superviseur
        if agence_superviseur.occupee():return {'status':'busy','agence_seo':True}  # un agent à la fois, agence comprise
        for job in jobs:
            phase=reconcile(job)
            if phase:
                claim(job,phase,spawn);return {'status':'dispatched','phase':phase,'issue_id':job['issue_id']}
        pending=sum(j['status'] in {'AWAITING_LAUNCH','AWAITING_INFORMATION'} for j in jobs)
        if pending>=cfg['max_pending_plans']:return {'status':'waiting_for_validation'}
        issues=api('GET','/companies/'+cfg['company_id']+'/issues?projectId='+cfg['inbox_project_id'])
        by_id={j['issue_id']:j for j in jobs}
        for issue in sorted(issues,key=lambda x:x.get('createdAt','')):
            if issue.get('companyId')!=cfg['company_id'] or issue.get('parentId') or issue.get('projectId')!=cfg['inbox_project_id'] or issue.get('assigneeAgentId') or issue['status'] not in {'backlog','todo','in_review','blocked'}:continue
            if issue.get('descriptionTruncated'):
                issue=api('GET','/issues/'+uuid(issue['id']))
                if issue.get('companyId')!=cfg['company_id'] or issue.get('parentId') or issue.get('projectId')!=cfg['inbox_project_id'] or issue.get('assigneeAgentId') or issue['status'] not in {'backlog','todo','in_review','blocked'}:continue
            prior=by_id.get(issue['id']);digest=fingerprint(issue)
            if not professions.intake_ready(issue,cfg,PRIVATE/'ui-submissions'):continue
            if prior and prior['brief_sha256']==digest:continue
            version=prior['version']+1 if prior else 1
            if prior:
                history=PRIVATE/issue['id'];history.mkdir(mode=0o700,exist_ok=True)
                (history/('version-'+str(prior['version'])+'.json')).write_text(json.dumps(prior,ensure_ascii=False,indent=2)+'\n')
            job={'issue_id':uuid(issue['id']),'identifier':issue['identifier'],'version':version,'brief_sha256':digest,'status':'PREPARING','steps':{},'publication_authorized':False}
            try:
                job['context']=dialogue.natural_context(issue,cfg,select_context,normalized)
                if job['context'] is None:
                    dialogue.ask(job,['Pour quelle activité ou quel contexte souhaitez-vous travailler ?'],api,save,'context',cfg)
                    return {'status':'waiting_for_information','issue_id':job['issue_id']}
                sources(job['context'],cfg)
            except ValueError as exc:
                job.update(status='NEEDS_INFORMATION',error=str(exc));save(job);comment(job,str(exc));continue
            claim(job,'frame',spawn);return {'status':'dispatched','phase':'frame','issue_id':job['issue_id']}
        return {'status':'idle'}

def authenticate(value):
    key=local_token()
    if not value or not key or not secrets.compare_digest(key,value):raise HTTPException(401,'Unauthorized')

@app.get('/health')
def health():return {'status':'alive','scope':'documentary-missions','publication_authorized':False,'module_sha256':MODULE_SHA256,'knowledge_policy_sha256':catalogues.MODULE_SHA256,'web':{'acquisition':'public_https_static_or_bundled','search':'configured_live','command_network_enabled':False}}

@app.get('/capabilities')
def list_capabilities():return capabilities.overview()

@app.post('/tick')
def advance(body:dict,x_chain_token:str|None=Header(default=None)):
    authenticate(x_chain_token)
    if body!={}:raise HTTPException(422,'Aucun paramètre de commande accepté')
    from coordination import bilan
    bilan.demarrer()  # Bilan de la semaine close, une seule fois, en arrière-plan.
    from coordination import google_seo
    try:google_seo.planifier()  # Search Console et GA4 : une collecte par jour, seulement si l'accès est configuré.
    except Exception:pass
    from coordination import agence_superviseur
    try:agence_superviseur.planifier()  # Agence SEO : cycle du dimanche, puis une étape d'agent à la fois, sans mission en cours.
    except Exception:pass
    from coordination import quota_codex
    try:quota_codex.planifier()  # Limites 5 h et semaine de l'abonnement Codex, relues toutes les 5 minutes, sans token.
    except Exception:pass
    with traced('n8n.missions.tick',{'openinference.span.kind':'CHAIN'}):return tick()

from coordination.portal import router as portal_router
from coordination.front import router as front_router
app.include_router(portal_router)

app.include_router(front_router)