"""Interface locale : données réelles, décisions du navigateur humain uniquement."""
from datetime import datetime,timezone
import fcntl
import hashlib
import json
import re
from pathlib import Path
import secrets
import time
from typing import Literal
import urllib.error

from fastapi import APIRouter,Depends,HTTPException,Request,Query
from fastapi.responses import HTMLResponse,FileResponse,RedirectResponse
from pydantic import BaseModel,ConfigDict,Field

from coordination import lessons

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'interface'
router=APIRouter()
SESSIONS={}
COOKIE='atelier_session'
ORIGINS={'http://127.0.0.1:8012','http://localhost:8012'}
LABELS={'REPRISE_DEMANDEE':'Reprise demandée','FRAMING':'Cadrage en cours','EXECUTING':'Production en cours','AWAITING_INFORMATION':'Une précision attendue','AWAITING_LAUNCH':'Cadrage à valider','AWAITING_RESULT':'Résultat à valider','APPROVED':'Validée','TECHNICAL_RECIPE_COMPLETE':'Essai terminé','CAPABILITY_UNAVAILABLE':'Capacité indisponible','PLAN_REJECTED':'Cadrage à revoir','RESULT_REJECTED':'Résultat à retravailler','SOURCE_UNAVAILABLE':'Source inaccessible','DEFERRED_BY_USER':'Reportée'}


def manager():
    from coordination import missions
    return missions


def guard(request:Request):
    from coordination import acces
    origin=acces.origine(request)  # https sur le nom public du tunnel (serveur), http en local
    token=request.cookies.get(COOKIE,'')
    if origin not in acces.origines() or (request.headers.get('origin') is not None and request.headers['origin']!=origin):raise HTTPException(403,'Origine du navigateur refusée.')
    if request.method!='GET' and request.headers.get('origin')!=origin:raise HTTPException(403,'Action attendue depuis cette interface.')
    if SESSIONS.get(token,0)<time.time() or not secrets.compare_digest(request.headers.get('x-atelier-token',''),token) or not token:raise HTTPException(403,'Rechargez la page pour reprendre votre session locale.')


def job_for(iid):
    p=manager().path_for(iid)
    return json.loads(p.read_text()) if p.is_file() else None


def native_issue(iid):
    m=manager();m.uuid(iid);issue=m.api('GET','/issues/'+iid);cfg=m.config()
    if issue.get('companyId')!=cfg['company_id'] or issue.get('projectId')!=cfg['inbox_project_id'] or issue.get('parentId'):raise HTTPException(404,'Mission absente de cette boîte de réception.')
    return issue


def public_job(issue,job):
    status=(job or {}).get('status','QUEUED')
    if issue['status'] in {'cancelled','canceled'}:status='CANCELLED'
    elif issue['status']=='done' and status not in {'APPROVED','TECHNICAL_RECIPE_COMPLETE'}:status='CLOSED'
    label=LABELS.get(status,{'QUEUED':'Demande reçue','CANCELLED':'Annulée','CLOSED':'Clôturée'}.get(status,'À vérifier'))
    if status=='EXECUTING' and (job or {}).get('phase')=='rework':label='Reprise en cours'
    if status=='FRAMING' and (job or {}).get('phase')=='reframe':label='Cadrage repris'
    team=(job or {}).get('capability_selection',{}).get('team',[])
    if not team:
        team=list(dict.fromkeys(s.get('assigned_role') or ('CMO' if k.startswith('CMO') else 'QA' if k.startswith('QA') else 'WRITER') for k,s in (job or {}).get('steps',{}).items()))
    return {'id':issue['id'],'identifier':issue['identifier'],'title':issue['title'],'status':status,'label':label,'version':(job or {}).get('version'),
            'context':(job or {}).get('context'),'team':team,
            'updated_at':issue.get('updatedAt'),'paperclip_url':'http://127.0.0.1:3100/LAB/issues/'+issue['identifier'],
            'technical':bool((job or {}).get('technical_recipe')) or issue['title'].casefold().startswith('recette') or status=='TECHNICAL_RECIPE_COMPLETE'}


def artifact(job,name):
    m=manager();folder=m.work(job);p=m.within(folder/'execution'/name,folder)
    if not p.is_file():return None
    if p.stat().st_size>50000:raise ValueError('Document trop volumineux')
    return {'text':p.read_text(),'sha256':m.sha(p)}


@router.get('/atelier')
def index():
    # L'ancien accueil est remplacé par celui du portail (racine) ; les pages encore servies ici posent leur propre jeton.
    return RedirectResponse('/',status_code=307)


def browser_page(request:Request,filename:str):
    from coordination import acces
    if acces.origine(request) not in acces.origines():raise HTTPException(403,'Interface réservée à ce Mac.')
    now=time.time()
    for key in list(SESSIONS):
        if SESSIONS[key]<now:SESSIONS.pop(key,None)
    token=request.cookies.get(COOKIE)
    if token not in SESSIONS:
        if len(SESSIONS)>=128:SESSIONS.pop(next(iter(SESSIONS)))
        token=secrets.token_hex(32)
    SESSIONS[token]=now+28800
    response=HTMLResponse((ASSETS/filename).read_text().replace('__TOKEN__',token))
    response.set_cookie(COOKIE,token,max_age=28800,httponly=True,samesite='strict',path='/atelier')
    response.headers.update({'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})
    return response


@router.get('/atelier/assets/{name}')
def assets(name:str):
    if name not in {'shell.js','shell.css','office.js','office.css','assistant.js','assistant.css','documents.js','context-inputs.js','library.css','library.js','library-model.js','Geist-Variable.woff2'}:raise HTTPException(404)
    return FileResponse(ASSETS/name,headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})


@router.get('/atelier/pixel/{name:path}')
def pixel_asset(name:str):
    # Only bundled public assets, no arbitrary path or source checkout exposure.
    root=(ASSETS/'pixel').resolve();p=(root/name).resolve()
    if root not in p.parents or p.suffix not in {'.png','.json','.txt'} or not p.is_file():raise HTTPException(404)
    return FileResponse(p,headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})


@router.get('/atelier/api/snapshot',dependencies=[Depends(guard)])
def snapshot():
    m=manager();cfg=m.config()
    try:
        issues=m.api('GET','/companies/'+cfg['company_id']+'/issues?projectId='+cfg['inbox_project_id'])
        agents=m.api('GET','/companies/'+cfg['company_id']+'/agents')
        runs=m.api('GET','/companies/'+cfg['company_id']+'/live-runs')
    except (OSError,ValueError):raise HTTPException(503,'Paperclip ne répond pas. Le dernier état affiché peut être ancien.')
    rows=[];jobs={};pending=set()
    for issue in issues:
        if issue.get('companyId')==cfg['company_id'] and issue.get('projectId')==cfg['inbox_project_id'] and not issue.get('parentId'):
            try:
                job=job_for(issue['id']);jobs[issue['id']]=job
                key={'AWAITING_INFORMATION':'question_interaction_id','AWAITING_LAUNCH':'launch_interaction_id','AWAITING_RESULT':'result_interaction_id'}.get((job or {}).get('status'))
                if key and job.get('brief_sha256')==m.fingerprint(issue):
                    card=m.interaction(job,key)
                    if card and card.get('status')=='pending' and card.get('issueId')==issue['id'] and card.get('resolverPolicy')=='human_only':pending.add(issue['id'])
                rows.append(public_job(issue,job))
            except (OSError,ValueError):
                jobs.pop(issue['id'],None);rows.append(public_job(issue,{'status':'UNREADABLE'}))
    from coordination.office import project
    # L'agent d'essai local reste dans Paperclip, hors de l'équipe affichée.
    # Une embauche en attente d'approbation n'a ni carte ni poste.
    agents=[a for a in agents if a.get('adapterType')!='process' and a.get('status')!='pending_approval']
    return {'office':project(rows,jobs,agents,runs,pending),'updated_at':datetime.now(timezone.utc).isoformat(),'maintenance':m.maintenance(),
            'missions':sorted(rows,key=lambda r:r.get('updated_at') or '',reverse=True),
            'drafts':preparing_dossiers(cfg),
            'lessons_pending':lessons.pending_count(lessons_db()),
            'contexts':[{'id':k,'name':v['name']} for k,v in cfg['contexts'].items() if v.get('enabled',True)],
            'capabilities':m.capabilities.overview(),
            'agents':[{'id':a['id'],'name':a['name'],'role':a.get('role'),'title':a.get('title'),'status':a['status'],
                       'live_runs':[{'id':r['id'],'status':r.get('status')} for r in runs if r.get('agentId')==a['id']]} for a in sorted(agents,key=lambda row:row['name'].casefold())]}


class LessonDecision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    rule:str=Field(default='',max_length=lessons.RULE_MAX)
    roles:list[Literal['CMO','WRITER','RESEARCH','QA']]=Field(default_factory=list,max_length=4)
    context:str=Field(default='all',max_length=80)


class LessonNew(LessonDecision):
    error:str=Field(default='',max_length=1000)


class LessonRefusal(BaseModel):
    model_config=ConfigDict(extra='forbid')
    comment:str=Field(default='',max_length=600)


def lessons_db():return manager().JOBS.parent/'lessons.sqlite'


def lesson_scope(body):
    if body.context!='all' and body.context not in manager().config()['contexts']:raise HTTPException(422,'Activité inconnue.')


def lesson_action(action):
    if manager().maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return action()
    except lessons.LessonError as exc:raise HTTPException(409,str(exc))


@router.get('/atelier/api/lessons',dependencies=[Depends(guard)])
def lesson_list():
    db=lessons_db();lessons.start_suggestions(db)
    return {'proposed':lessons.listing(db,'proposed'),'approved':lessons.listing(db,'approved'),'roles':lessons.ROLES,
            'contexts':[{'id':k,'name':v['name']} for k,v in manager().config()['contexts'].items() if v.get('enabled',True)]}


@router.post('/atelier/api/lessons',dependencies=[Depends(guard)])
def lesson_create(body:LessonNew):
    lesson_scope(body)
    return lesson_action(lambda:lessons.add_manual(lessons_db(),body.error,body.rule,body.roles,body.context))


@router.post('/atelier/api/lessons/{lesson_id}/approve',dependencies=[Depends(guard)])
def lesson_approve(lesson_id:int,body:LessonDecision):
    lesson_scope(body)
    return lesson_action(lambda:lessons.approve(lessons_db(),lesson_id,body.rule,body.roles,body.context))


@router.post('/atelier/api/lessons/{lesson_id}/reject',dependencies=[Depends(guard)])
def lesson_reject(lesson_id:int,body:LessonRefusal):
    return lesson_action(lambda:lessons.reject(lessons_db(),lesson_id,body.comment))


@router.post('/atelier/api/lessons/{lesson_id}/retire',dependencies=[Depends(guard)])
def lesson_retire(lesson_id:int):
    return lesson_action(lambda:lessons.retire(lessons_db(),lesson_id))


@router.get('/atelier/api/missions/{iid}',dependencies=[Depends(guard)])
def detail(iid:str):
    m=manager()
    try:
        issue=native_issue(iid);job=job_for(iid);out=public_job(issue,job)
        from coordination import workspaces
        out['conversation_id']=workspaces.linked_conversation(iid,m.config())
        out['profession']=None
        if job and job.get('profession_binding'):
            from coordination import professions
            bound=professions.validate_bound(job,m.work(job))
            out['profession']={'name':bound['profile']['name'],'role':bound['profile']['role'],'qualification':bound['profile']['qualification']}
        out['metier']=(job or {}).get('metier_selection')
        out['visuels'],out['visuels_erreurs']=[],[]
        if job and job.get('visuels'):
            from coordination import visuels
            out['visuels'],out['visuels_erreurs']=visuels.affichables(job,m.work(job)),visuels.erreurs(job)
        out['cartes'],out['cartes_erreurs'],out['graphiques'],out['articles']=[],[],[],[]
        if job and job.get('rendus'):
            from coordination import rendus
            out['cartes'],out['cartes_erreurs']=rendus.affichables(job,m.work(job)),rendus.erreurs(job)
            out['graphiques']=rendus.graphiques(job,m.work(job))
            out['articles']=rendus.articles(job,m.work(job),(m.config()['contexts'].get(job.get('context')) or {}).get('name',''))
        out.update(description=issue.get('description',''),brief_sha256=m.fingerprint(issue),card=None,documents={},steps=[],usage=None)
        if not job:return out
        out['clarifications']=m.dialogue.transcript(job)
        if job['status'] in {'STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW'}:out['stop_reason']=str(job.get('error') or '')[:300]
        if job['status']=='REVIEW_REQUIRED':out['stop_reason']=('Le contrôle qualité n’a pas validé après la correction : '+' '.join(str(f) for f in (job.get('qa_verdict') or {}).get('findings',[])))[:400]
        out['reprises']=job.get('reprises',[])
        out['reprise_possible']=(job['status']=='RESULT_REJECTED' and m.reprises_restantes(job,'rework')>0) or (job['status']=='PLAN_REJECTED' and m.reprises_restantes(job,'reframe')>0)
        out['can_revise']=job['status'] in {'PLAN_REJECTED','RESULT_REJECTED','CAPABILITY_UNAVAILABLE','NEEDS_INFORMATION'}
        if job['status'] in {'PLAN_REJECTED','RESULT_REJECTED'}:
            declined=m.interaction(job,'launch_interaction_id' if job['status']=='PLAN_REJECTED' else 'result_interaction_id')
            out['revision_reason']=(declined or {}).get('result',{}).get('reason','')
        out['brief_matches']=job['brief_sha256']==m.fingerprint(issue)
        out['usage']= {k:v for k,v in job['usage_summary'].items() if k in {'reported_tokens_known','agent_runs_or_reservations','cost_status','usage_complete'}} if job.get('usage_summary') else None
        out['steps']=[{'stage':s.get('assigned_role') or name,'status':s.get('status'),'run_id':s.get('run_id'),'started_at':s.get('startedAt'),'finished_at':s.get('finishedAt'),'identifier':s.get('identifier')} for name,s in job.get('steps',{}).items()]
        for name in ['cadrage.md','livrable.md','controle-qualite.md']:
            value=artifact(job,name)
            if value:out['documents'][name]=value
        out['result_matches_review']=bool(out['documents'].get('livrable.md') and out['documents']['livrable.md']['sha256']==job.get('reviewed_report_sha256'))
        key={'AWAITING_INFORMATION':'question_interaction_id','AWAITING_LAUNCH':'launch_interaction_id','AWAITING_RESULT':'result_interaction_id'}.get(job['status'])
        if key:
            card=m.interaction(job,key)
            if card and card['status']=='pending' and out['brief_matches']:
                out['card']={k:card.get(k) for k in ['id','kind','title','payload']}
            elif card and card['status'] in {'accepted','answered'}:
                out['label']='Réponse enregistrée';out['decision_recorded']=True
        return out
    except HTTPException:raise
    except urllib.error.HTTPError as exc:raise HTTPException(404 if exc.code==404 else 503,'Lecture de la mission indisponible.')
    except (ValueError,OSError):raise HTTPException(409,'Les données de cette mission sont à vérifier dans Paperclip.')


class Submission(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:str=Field(pattern=r'^[0-9a-f-]{36}$')
    description:str=Field(min_length=15,max_length=5000)
    context:str|None=None


@router.post('/atelier/api/missions',dependencies=[Depends(guard)])
def create(body:Submission):
    m=manager()
    try:m.uuid(body.request_id)
    except ValueError:raise HTTPException(422,'Identifiant du dépôt invalide.')
    cfg=m.config()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance. Votre texte est conservé dans cette page.')
    text=body.description.strip()
    if len(text)<15:raise HTTPException(422,'Précisez le résultat attendu en quelques mots.')
    if body.context:
        context=cfg['contexts'].get(body.context)
        if not context or not context.get('enabled',True):raise HTTPException(422,'Ce contexte n’est pas disponible.')
        text='Contexte : '+context['name']+'\n\n'+text
    title=body.description.strip().splitlines()[0][:120]
    digest=hashlib.sha256(json.dumps(body.model_dump(),sort_keys=True).encode()).hexdigest()
    folder=m.PRIVATE/'ui-submissions';folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    receipt=folder/(body.request_id+'.json')
    with (folder/'create.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if receipt.exists():
            old=json.loads(receipt.read_text())
            if old['sha256']!=digest:raise HTTPException(409,'Cette demande a changé. Commencez un nouveau dépôt.')
            if old.get('result'):return old['result']
            raise HTTPException(409,'Réception incertaine : vérifiez Paperclip avant de déposer à nouveau cette demande.')
        receipt.write_text(json.dumps({'sha256':digest,'status':'SENDING'}));receipt.chmod(0o600)
        try:
            issue=m.api('POST','/companies/'+cfg['company_id']+'/issues',{'projectId':cfg['inbox_project_id'],'title':title,'description':text,'status':'backlog','assigneeUserId':'local-board'})
            result={'id':issue['id'],'identifier':issue['identifier'],'message':'Demande reçue. Le cadrage démarrera automatiquement.'}
            receipt.write_text(json.dumps({'sha256':digest,'status':'RECEIVED','result':result}));return result
        except (OSError,ValueError):raise HTTPException(503,'Réception incertaine. Gardez cette page ouverte et vérifiez la liste avant tout nouveau dépôt.')


class Answer(BaseModel):
    model_config=ConfigDict(extra='forbid')
    questionId:str
    optionIds:list[str]=Field(default_factory=list,max_length=1)
    otherText:str|None=Field(default=None,max_length=2000)


class Decision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    card_id:str=Field(pattern=r'^[0-9a-f-]{36}$')
    version:int=Field(ge=1)
    brief_sha256:str=Field(pattern=r'^[0-9a-f]{64}$')
    action:Literal['answer','accept','reject']
    answers:list[Answer]=Field(default_factory=list,max_length=3)
    reason:str=Field(default='',max_length=1000)


class Revision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    description:str=Field(min_length=15,max_length=5000)
    context:str|None=None
    version:int=Field(ge=1)
    brief_sha256:str=Field(pattern=r'^[0-9a-f]{64}$')


@router.patch('/atelier/api/missions/{iid}',dependencies=[Depends(guard)])
def revise(iid:str,body:Revision):
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:
        with (m.PRIVATE/'dispatch.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise HTTPException(409,'Une transition est en cours. Actualisez dans quelques secondes.')
            issue=native_issue(iid);job=job_for(iid)
            if not job or job['status'] not in {'PLAN_REJECTED','RESULT_REJECTED','CAPABILITY_UNAVAILABLE','NEEDS_INFORMATION'}:raise ValueError('Cette mission n’attend pas une nouvelle demande.')
            if job['version']!=body.version or m.fingerprint(issue)!=body.brief_sha256:raise ValueError('La demande a déjà changé. Actualisez avant de la modifier.')
            text=body.description.strip();cfg=m.config()
            if len(text)<15:raise ValueError('Précisez le résultat attendu.')
            if body.context:
                row=cfg['contexts'].get(body.context)
                if not row or not row.get('enabled',True):raise ValueError('Contexte non disponible.')
                text='Contexte : '+row['name']+'\n\n'+text
            title=body.description.strip().splitlines()[0][:120]
            if m.fingerprint({**issue,'title':title,'description':text})==m.fingerprint(issue):raise ValueError('Modifiez la demande avant de préparer une nouvelle version.')
            m.api('PATCH','/issues/'+iid,{'title':title,'description':text,'status':'backlog','assigneeUserId':'local-board'})
            confirmed=m.api('GET','/issues/'+iid)
            if confirmed.get('title')!=title or confirmed.get('description')!=text:raise ValueError('La modification n’est pas confirmée. Actualisez la mission.')
        return {'message':'Demande modifiée. Une nouvelle version sera cadrée automatiquement.'}
    except HTTPException:raise
    except ValueError as exc:raise HTTPException(409,str(exc))
    except OSError:raise HTTPException(503,'La modification n’est pas confirmée. Actualisez avant de réessayer.')


def reprendre(iid,motif):
    """Relance demandée à la main après un refus resté sans suite. Passe par le même superviseur et les mêmes plafonds."""
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:
        with (m.PRIVATE/'dispatch.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise HTTPException(409,'Une transition est en cours. Réessayez dans quelques secondes.')
            native_issue(iid);job=job_for(iid)
            phase={'RESULT_REJECTED':'rework','PLAN_REJECTED':'reframe'}.get((job or {}).get('status'))
            if not phase:raise ValueError('Cette mission n’attend pas de reprise.')
            m.current_issue(job)
            if not str(motif or '').strip():raise ValueError('Indiquez ce qui doit changer.')
            if not m.demander_reprise(job,phase,motif):raise ValueError('Les reprises prévues pour cette mission ont déjà été faites. Modifiez la demande pour repartir.')
        return {'message':'Reprise demandée : le travail repart avec votre motif.'}
    except HTTPException:raise
    except ValueError as exc:raise HTTPException(409,str(exc))
    except OSError:raise HTTPException(503,'La reprise n’est pas confirmée. Actualisez la mission.')


@router.post('/atelier/api/missions/{iid}/decision',dependencies=[Depends(guard)])
def decision(iid:str,body:Decision):
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance ; réessayez après sa remise en route.')
    try:
        with (m.PRIVATE/'dispatch.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise HTTPException(409,'Une transition est en cours. Actualisez dans quelques secondes.')
            native_issue(iid);job=job_for(iid)
            if not job or job['version']!=body.version or job['brief_sha256']!=body.brief_sha256:raise ValueError('Version périmée : actualisez la mission avant de décider.')
            m.current_issue(job)
            key={'AWAITING_INFORMATION':'question_interaction_id','AWAITING_LAUNCH':'launch_interaction_id','AWAITING_RESULT':'result_interaction_id'}.get(job['status'])
            if not key or job.get(key)!=body.card_id:raise ValueError('Cette décision n’est plus attendue.')
            card=m.interaction(job,key)
            if not card or card['status']!='pending' or card.get('issueId')!=iid:raise ValueError('Cette demande a déjà été traitée ou remplacée.')
            if card.get('resolverPolicy')!='human_only':raise ValueError('Décision réservée au parcours natif Paperclip.')
            if body.action=='answer':
                if key!='question_interaction_id' or card['kind']!='ask_user_questions':raise ValueError('Cette carte ne demande pas une réponse écrite.')
                questions=job['dialogue'][-1]['questions'];answers={a.questionId:a for a in body.answers}
                if len(answers)!=len(body.answers) or set(answers)!={q['id'] for q in questions}:raise ValueError('Répondez à chaque question.')
                for q in questions:
                    a=answers[q['id']]
                    if q['answerMode']=='text':
                        if a.optionIds or not a.otherText or not a.otherText.strip():raise ValueError('Une réponse écrite est nécessaire.')
                    elif q['answerMode']=='single_select':
                        if a.otherText or len(a.optionIds)!=1 or a.optionIds[0] not in {o['id'] for o in q['options']} or not m.config()['contexts'].get(a.optionIds[0],{}).get('enabled',True):raise ValueError('Sélectionnez un contexte disponible.')
                    else:raise ValueError('Utilisez Paperclip pour cette question.')
                m.api('POST','/issues/'+iid+'/interactions/'+body.card_id+'/respond',{'answers':[a.model_dump(exclude_none=True) for a in body.answers]})
            else:
                if key=='question_interaction_id' or card['kind']!='request_confirmation' or body.answers:raise ValueError('Cette carte n’attend pas une confirmation.')
                if body.action=='accept':
                    m.current_knowledge(job);folder=m.work(job)
                    if key=='launch_interaction_id':
                        if m.sha(folder/'execution/cadrage.json')!=job['plan_sha256'] or m.sha(folder/'execution/cadrage.md')!=job['plan_markdown_sha256'] or m.sha(folder/'inputs.json')!=job['inputs_sha256'] or not m.plan(job)['ready']:raise ValueError('Le cadrage a changé : nouvelle revue nécessaire.')
                    elif m.validate_result(job)['verdict']!='PASS' or m.sha(folder/'execution/livrable.md')!=job['reviewed_report_sha256']:raise ValueError('Le résultat ne correspond plus au contrôle.')
                    m.api('POST','/issues/'+iid+'/interactions/'+body.card_id+'/accept',{})
                else:
                    m.api('POST','/issues/'+iid+'/interactions/'+body.card_id+'/reject',{'reason':body.reason} if body.reason else {})
            observed=m.interaction(job,key)
            expected={'answer':'answered','accept':'accepted','reject':'rejected'}[body.action]
            if not observed or observed['status']!=expected or not observed.get('resolvedByUserId') or observed.get('resolvedByAgentId'):raise ValueError('La réponse n’est pas confirmée par Paperclip. Actualisez avant de réessayer.')
            if body.action=='reject':m.reconcile(job)
        if job['status']=='REPRISE_DEMANDEE':return {'message':'Refus enregistré : le travail reprend avec votre motif, et une leçon vous est proposée.'}
        return {'message':'Réponse enregistrée. La suite sera prise en charge automatiquement.' if body.action!='reject' else 'Demande de révision enregistrée. Adaptez la demande ci-dessous pour préparer une nouvelle version.'}
    except HTTPException:raise
    except ValueError as exc:raise HTTPException(409,str(exc))
    except (OSError,KeyError):raise HTTPException(503,'La décision n’est pas confirmée. Actualisez la mission avant de réessayer.')


def describe_command(command):
    """Une commande peut contenir un document entier : seule une description courte quitte le serveur."""
    text=re.sub(r"^\S*sh\s+-\w+\s+","",command.strip()).strip('\'"')
    written=re.search(r"(?:cat\s*>|>\s*|tee\s+)\s*([\w./-]+\.\w+)",text)
    if written:return 'Écrit '+Path(written.group(1)).name
    if re.search(r"\b(sed\s+-i|perl\s+-i|python3?\b|node\b)",text):return 'Modifie ou analyse un document'
    if re.match(r"(rg|grep)\b",text) or re.search(r"\brg\s+-",text):return 'Cherche dans les documents'
    read=re.match(r"(?:cat|sed\s+-n\s+\S+|head|tail|wc|nl)\s+(.*)",text)
    if read:
        names=[Path(n).name for n in re.findall(r"[\w./-]+\.\w+",read.group(1))]
        named=[n for n in names if not n.startswith('CTX-')]
        return 'Lit '+', '.join(named[:3])+(' et '+str(len(names)-len(named[:3]))+' autre(s)' if len(names)>len(named[:3]) else '') if named else 'Lit '+str(len(names) or 1)+' apport(s)'
    if re.match(r"(pwd|ls|find|tree)\b",text):return 'Explore le dossier de la mission'
    return 'Exécute une commande dans le dossier de la mission'


def run_activity(content,limit=40):
    """Messages et actions d'un run Codex, depuis son journal Paperclip. Aucune sortie de commande n'est reprise."""
    stdout=''
    for line in content.splitlines():
        try:
            record=json.loads(line)
            if record.get('stream')=='stdout':stdout+=record.get('chunk','')
        except (ValueError,AttributeError):continue
    items=[]
    for line in stdout.splitlines():
        try:event=json.loads(line)
        except ValueError:continue
        if not isinstance(event,dict):continue
        item=event.get('item') or {}
        kind,phase=item.get('type'),event.get('type')
        if phase=='item.completed' and kind=='agent_message' and item.get('text'):items.append({'kind':'message','text':item['text'][:1500]})
        elif phase=='item.completed' and kind=='reasoning' and item.get('text'):items.append({'kind':'reflexion','text':item['text'][:1500]})
        elif phase=='item.started' and kind=='command_execution':items.append({'kind':'action','text':describe_command(item.get('command',''))})
        elif phase=='item.started' and kind=='web_search':items.append({'kind':'action','text':'Recherche sur le web'})
    return items[-limit:]


@router.get('/atelier/api/agents/{aid}/activity',dependencies=[Depends(guard)])
def agent_activity(aid:str):
    m=manager()
    try:
        m.uuid(aid);cfg=m.config();agent=m.api('GET','/agents/'+aid)
        if agent.get('companyId')!=cfg['company_id']:raise HTTPException(404,'Agent introuvable.')
        runs=m.api('GET','/companies/'+cfg['company_id']+'/heartbeat-runs?agentId='+aid+'&limit=1&summary=true')
        if not runs:return {'run':None,'mission':None,'items':[]}
        run=runs[0];mission=None
        for path in sorted(m.JOBS.glob('*.json')):
            job=json.loads(path.read_text())
            if any(step.get('run_id')==run['id'] for step in job.get('steps',{}).values()):
                mission={'id':job['issue_id'],'identifier':job['identifier']};break
        log=m.api('GET','/heartbeat-runs/'+run['id']+'/log?limitBytes=400000')
        return {'run':{k:run.get(k) for k in ['id','status','startedAt','finishedAt']},'mission':mission,'items':run_activity(log.get('content',''))}
    except HTTPException:raise
    except (ValueError,OSError,urllib.error.HTTPError):raise HTTPException(503,'L’activité de cet agent n’est pas disponible pour le moment.')


@router.post('/atelier/api/missions/{iid}/close',dependencies=[Depends(guard)])
def close_mission(iid:str):
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance ; réessayez après sa remise en route.')
    try:
        with (m.PRIVATE/'dispatch.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise HTTPException(409,'Une transition est en cours. Réessayez dans quelques secondes.')
            issue=native_issue(iid);job=job_for(iid)
            if job and job['status'] in m.ACTIVE:raise ValueError('Une étape est en cours : attendez sa fin avant de fermer cette mission.')
            if issue['status'] in {'done','cancelled','canceled'}:raise ValueError('Cette mission est déjà close.')
            for child in m.api('GET','/companies/'+m.config()['company_id']+'/issues?parentId='+iid):
                if child['status'] not in {'done','cancelled','canceled'}:m.api('PATCH','/issues/'+child['id'],{'status':'cancelled'})
            m.api('PATCH','/issues/'+iid,{'status':'cancelled'})
            if job:
                job.update(status='DEFERRED_BY_USER',deferred_reason='Fermée depuis L’Atelier ; données conservées.');m.save(job)
        return {'message':'Mission fermée. Ses données restent conservées.'}
    except HTTPException:raise
    except ValueError as exc:raise HTTPException(409,str(exc))
    except (OSError,KeyError,urllib.error.HTTPError):raise HTTPException(503,'La fermeture n’est pas confirmée. Vérifiez la mission avant de réessayer.')


def preparing_dossiers(cfg):
    from coordination import assistant as a
    return a.preparing(cfg)


@router.get('/atelier/assistant',response_class=HTMLResponse)
@router.get('/atelier/mission',response_class=HTMLResponse)
def assistant_page(request:Request):
    return browser_page(request,'assistant.html')


@router.post('/atelier/api/assistant/{cid}/archive',dependencies=[Depends(guard)])
def archive_dossier(cid:str):
    from coordination import assistant as a
    try:a.archive(cid,manager().config());return {'message':'Brouillon retiré. Il reste conservé.'}
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.get('/atelier/bibliotheque',response_class=HTMLResponse)
def library_page(request:Request):
    return browser_page(request,'library.html')


@router.get('/atelier/api/library',dependencies=[Depends(guard)])
def library_data(context:str,dossier:str|None=None):
    from coordination import library
    return context_action(lambda _:library.data(context,manager().config(),dossier))


@router.get('/atelier/api/library/document',dependencies=[Depends(guard)])
def library_document(context:str,origin:Literal['catalogue','dossier','mission'],id:str,dossier:str|None=None):
    from coordination import library
    return context_action(lambda _:library.document(context,origin,id,manager().config(),dossier))


class AssistantConversation(BaseModel):
    model_config=ConfigDict(extra='forbid')
    context:str=Field(min_length=1,max_length=100)
    purpose:Literal['conversation','mission']='conversation'
    title:str|None=Field(default=None,min_length=1,max_length=120)


class AssistantMessage(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id:str=Field(min_length=36,max_length=36)
    text:str=Field(min_length=2,max_length=2000)


@router.get('/atelier/api/assistant',dependencies=[Depends(guard)])
def assistant_list():
    from coordination import assistant as a
    cfg=manager().config()
    return {'contexts':a.contexts(cfg),'conversations':a.listing(cfg)}


@router.post('/atelier/api/assistant',dependencies=[Depends(guard)])
def assistant_create(body:AssistantConversation):
    from coordination import assistant as a
    if manager().maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return a.create(body.context,manager().config(),body.purpose,body.title)
    except ValueError as exc:raise HTTPException(422,str(exc))


@router.get('/atelier/api/assistant/{cid}',dependencies=[Depends(guard)])
def assistant_detail(cid:str):
    from coordination import workspaces
    try:return workspaces.recover(cid,manager().config(),manager().PRIVATE/'ui-submissions')
    except ValueError as exc:raise HTTPException(404,str(exc))


@router.post('/atelier/api/assistant/{cid}',dependencies=[Depends(guard)])
def assistant_send(cid:str,body:AssistantMessage):
    from coordination import assistant as a
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return a.send(cid,body.request_id,body.text,m.config(),m.config)
    except a.Busy as exc:raise HTTPException(409,str(exc))
    except ValueError as exc:raise HTTPException(422,str(exc))


class MissionBrief(BaseModel):
    model_config=ConfigDict(extra='forbid')
    objective:str=Field(max_length=1200)
    deliverable:str=Field(max_length=600)
    scope:str=Field(max_length=1000)
    constraints:str=Field(max_length=1000)


class BriefEdit(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    brief:MissionBrief


class WorkspaceLaunch(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)


class ProfessionChoice(BaseModel):
    model_config=ConfigDict(extra='forbid')
    kind:Literal['general','seo-architecture','seo-audit']
    site_doc_id:str=Field(max_length=80)
    offer_doc_id:str=Field(max_length=80)


class ProfessionEdit(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    selection:ProfessionChoice


class ContextText(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    request_id:str=Field(min_length=36,max_length=36)
    title:str=Field(min_length=1,max_length=160)
    text:str=Field(min_length=1,max_length=80000)
    non_confidential:bool=False


class ContextLink(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    request_id:str=Field(min_length=36,max_length=36)
    title:str=Field(min_length=1,max_length=160)
    url:str=Field(min_length=1,max_length=1500)
    non_confidential:bool=False


class ContextToggle(BaseModel):
    model_config=ConfigDict(extra='forbid')
    revision:int=Field(ge=0)
    active:bool


def context_action(action,write=False):
    from coordination import context_inputs as ctx
    if write and manager().maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return action(ctx)
    except ctx.InputError as exc:raise HTTPException(exc.code,str(exc))
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.get('/atelier/api/assistant/{cid}/context',dependencies=[Depends(guard)])
def assistant_context(cid:str):
    return context_action(lambda ctx:ctx.view(cid,manager().config()))


@router.post('/atelier/api/assistant/{cid}/context/text',dependencies=[Depends(guard)])
def assistant_context_text(cid:str,body:ContextText):
    return context_action(lambda ctx:ctx.add(cid,body.revision,body.request_id,body.title+'.txt',body.text.encode(),manager().config(),body.non_confidential,'text'),True)


@router.post('/atelier/api/assistant/{cid}/context/link',dependencies=[Depends(guard)])
def assistant_context_link(cid:str,body:ContextLink):
    return context_action(lambda ctx:ctx.add(cid,body.revision,body.request_id,body.title,body.url.encode(),manager().config(),body.non_confidential,'link'),True)


@router.post('/atelier/api/assistant/{cid}/context/file',dependencies=[Depends(guard)],openapi_extra={
    'requestBody':{'required':True,'content':{'application/octet-stream':{'schema':{'type':'string','format':'binary'}}}},
    'responses':{'413':{'description':'Fichier supérieur à 8 Mio ou limite cumulée atteinte.'},'415':{'description':'Type du corps différent de application/octet-stream.'},'409':{'description':'Révision périmée, lecture occupée ou dossier déjà confié.'}}})
async def assistant_context_file(cid:str,request:Request,revision:int=Query(ge=0),request_id:str=Query(min_length=36,max_length=36),filename:str=Query(min_length=1,max_length=180),non_confidential:bool=False):
    from coordination import context_inputs as ctx
    from starlette.concurrency import run_in_threadpool
    context_action(lambda module:module.view(cid,manager().config()),True)
    if not non_confidential:raise HTTPException(422,'Confirmez que cet apport est non confidentiel et autorisé.')
    if request.headers.get('content-type','').split(';')[0]!='application/octet-stream':raise HTTPException(415,'Envoyez un fichier binaire.')
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>ctx.MAX_FILE:raise HTTPException(413,'Un fichier ne peut pas dépasser 8 Mio.')
        raw.extend(chunk)
    return await run_in_threadpool(context_action,lambda module:module.add(cid,revision,request_id,filename,bytes(raw),manager().config(),non_confidential),True)


@router.get('/atelier/api/assistant/{cid}/context/{did}',dependencies=[Depends(guard)])
def assistant_context_preview(cid:str,did:str):
    return context_action(lambda ctx:ctx.preview(cid,did,manager().config()))


@router.patch('/atelier/api/assistant/{cid}/context/{did}',dependencies=[Depends(guard)])
def assistant_context_toggle(cid:str,did:str,body:ContextToggle):
    return context_action(lambda ctx:ctx.toggle(cid,did,body.revision,body.active,manager().config()),True)


@router.get('/atelier/api/assistant/{cid}/requirements',dependencies=[Depends(guard)])
def assistant_requirements(cid:str):
    from coordination import professions
    try:return professions.view(cid,manager().config())
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.patch('/atelier/api/assistant/{cid}/requirements',dependencies=[Depends(guard)])
def assistant_requirements_edit(cid:str,body:ProfessionEdit):
    from coordination import professions
    if manager().maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return professions.edit(cid,body.revision,body.selection.model_dump(),manager().config())
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.patch('/atelier/api/assistant/{cid}/brief',dependencies=[Depends(guard)])
def assistant_brief(cid:str,body:BriefEdit):
    from coordination import workspaces
    if manager().maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return workspaces.edit(cid,body.revision,body.brief.model_dump(),manager().config())
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.post('/atelier/api/assistant/{cid}/launch',dependencies=[Depends(guard)])
def assistant_launch(cid:str,body:WorkspaceLaunch):
    from coordination import workspaces
    m=manager()
    if m.maintenance():raise HTTPException(503,'Le laboratoire est en maintenance.')
    try:return workspaces.launch(cid,body.revision,m.config(),lambda values:create(Submission(**values)),m.PRIVATE/'ui-submissions')
    except ValueError as exc:raise HTTPException(409,str(exc))
    except OSError:raise HTTPException(503,'Réception à vérifier. Actualisez le dossier ; aucun second dépôt automatique.')


@router.get('/atelier/api/assistant/{cid}/mission',dependencies=[Depends(guard)])
def assistant_mission(cid:str):
    from coordination import assistant as a
    try:
        conversation=a.detail(cid,manager().config())
        mission=(conversation.get('workspace') or {}).get('mission')
        if not mission:raise HTTPException(404,'Ce dossier n’a pas encore de mission liée.')
        result=detail(mission['id'])
        context=result.get('context') or manager().select_context({'title':result['title'],'description':result['description']},manager().config())
        if context!=conversation['context']:raise HTTPException(409,'Le contexte de la mission a changé. Vérifiez son périmètre dans Paperclip.')
        return result
    except ValueError as exc:raise HTTPException(404,str(exc))
