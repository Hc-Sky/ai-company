"""Front repris de noctua (gabarits Jinja2, HTMX, style.css), alimenté par le back de L'Atelier.

Chaque page lit les fonctions du portail et les dossiers de mission ; chaque formulaire repasse par leurs contrôles
serveur. Paperclip reste la source des missions et des validations, le superviseur reste seul à lancer les agents.
"""
from datetime import date,datetime,timedelta,timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import time
import urllib.request
from urllib.parse import parse_qs,urlencode
from uuid import UUID,uuid4,uuid5
from zoneinfo import ZoneInfo

from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import JSONResponse, FileResponse,RedirectResponse,Response
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool

from coordination import bilan as bilans,graphiques,lessons,metiers,pdf,portal,quota_codex,tableau,usage,visuels

ROOT=Path(__file__).resolve().parents[1]
STATIC=ROOT/'front/statique'
COOKIE='atelier_front'
PARIS=ZoneInfo('Europe/Paris')
router=APIRouter()
templates=Jinja2Templates(directory=str(ROOT/'front/gabarits'))
from coordination import rendus as _rendus
templates.env.globals.update(decouper=_rendus.decouper,places=_rendus.places)
ENTETES={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'same-origin',
         # Comme noctua : styles en ligne permis pour les variables CSS des gabarits et les styles injectés par HTMX.
         'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"}
EXTENSIONS={'.css','.js','.woff2','.png','.txt'}
ATTENTION={'AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT','PLAN_REJECTED','RESULT_REJECTED','REVIEW_REQUIRED','SOURCE_UNAVAILABLE','CAPABILITY_UNAVAILABLE','STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW','NEEDS_INFORMATION'}
ACTIFS={'FRAMING','EXECUTING','QUEUED','REPRISE_DEMANDEE'}
FINIS={'APPROVED','TECHNICAL_RECIPE_COMPLETE','CLOSED'}
CLOS=FINIS|{'CANCELLED','DEFERRED_BY_USER'}
# Rôle fonctionnel affiché, comme dans noctua ; le nom technique Paperclip reste visible en info-bulle.
EQUIPE={'CMO IA':('CMO','Cadre chaque demande et choisit l’équipe',0,'sparkle'),'Content Writer IA':('Rédaction','Produit analyses et contenus',1,'pencil-simple-line'),
        'Recherche concurrentielle IA':('Recherche','Compare et documente les benchmarks',1,'loupe'),'QA et Brand Reviewer':('Contrôle qualité','Vérifie faits, sources et leçons',3,'check-circle'),
        'Relation client IA':('Relation client','Brouillons de réponse, plaintes, préparation d’arrivée',2,'tray'),'Propositions IA':('Propositions','Propositions écrites pour un client précis',2,'list'),'Contenus IA':('Contenus','Calendrier éditorial, textes de posts, briefs visuels',2,'image-square'),'Studio visuel IA':('Studio visuel','Schémas, comparatifs et graphiques en image',2,'images'),'SEO IA':('SEO','Architecture du site, cocon, plan éditorial',2,'loupe')}
ROLES={'CMO IA':'CMO','Content Writer IA':'WRITER','Recherche concurrentielle IA':'RESEARCH','QA et Brand Reviewer':'QA','Relation client IA':'metier:relation-client','Propositions IA':'metier:propositions','Contenus IA':'metier:contenus','Studio visuel IA':'metier:studio-visuel','SEO IA':'metier:seo'}
# Présent dans Paperclip et dans le bureau, sans rôle dans le parcours de mission : fiche seulement.
HORS_PARCOURS={'CEO IA':('CEO','Hors du parcours de mission pour l’instant',0,'pyramide')}
PRENOMS={'CEO IA':'Alex','CMO IA':'Léa','Content Writer IA':'Iris','Recherche concurrentielle IA':'Noé','QA et Brand Reviewer':'Sam','Relation client IA':'Maya','Propositions IA':'Tom','Contenus IA':'Zoé','Studio visuel IA':'Lou','SEO IA':'Nina'}
NIVEAUX=['Décide','Produit','Métiers','Contrôle et apprend']
LIMITE_PIECES=12
QUOTA_SEUIL=90  # % d'une fenêtre Codex à partir duquel la jauge passe en alerte
ROLES_SAISIE={k:v for k,v in lessons.ROLES.items() if k!='QA'}


def date_fr(value):
    if not value:return '—'
    moment=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
    return moment.astimezone(PARIS).strftime('%d/%m/%Y %H:%M')


def reprise(horodatage):
    """Heure de remise à zéro d'une fenêtre Codex, lisible : « à 19:16 » le jour même, sinon « le 11/11 à 17:54 »."""
    if not horodatage:return ''
    moment=datetime.fromtimestamp(horodatage,PARIS)
    return ('à ' if moment.date()==datetime.now(PARIS).date() else moment.strftime('le %d/%m à '))+moment.strftime('%H:%M')


def depuis(value):
    if not value:return '—'
    moment=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
    minutes=int((datetime.now(timezone.utc)-moment).total_seconds()//60)
    if minutes<1:return 'à l’instant'
    if minutes<60:return f'il y a {minutes} min'
    if minutes<2880:return f'il y a {minutes//60} h'
    return 'le '+date_fr(moment)


templates.env.filters.update(date_fr=date_fr,depuis=depuis,reprise=reprise,markdown=tableau.markdown,duree=tableau.duree,sans_contexte=tableau.sans_contexte,raison=tableau.raison)
templates.env.globals.update(nombre=graphiques.nombre)
def surligner(texte,mot):
    """Le texte échappé, avec le mot en cause dans <mark> (première occurrence)."""
    from markupsafe import Markup,escape
    t,m=str(escape(texte or '')),str(escape(mot or ''))
    return Markup(t.replace(m,'<mark>'+m+'</mark>',1) if m else t)
templates.env.filters['surligner']=surligner


def prechauffer_apercu():
    """Après un changement du site, construit l'aperçu en arrière-plan (environ 4 s) : l'éditeur l'ouvre ensuite sans attendre."""
    import threading
    def travail():
        try:
            from coordination import apercu_site,plan_site
            apercu_site.assurer_plan(apercu_site.cle_plan('actuel',plan_site.export()))
        except Exception:pass  # l'éditeur le construira à l'ouverture, comme avant
    threading.Thread(target=travail,daemon=True).start()


def publication_site(attendre=False):
    """Barre de publication du Site (en-tête de ses pages) ; vide plutôt qu'une page en erreur. Le rendu d'une page n'attend
    jamais GitHub : l'état de la reconstruction est relu en arrière-plan (la barre le relit seule pendant un envoi)."""
    from coordination import site_pilotage
    try:return site_pilotage.publication(attendre=attendre)
    except Exception:return {'nombre':0,'changements':[],'autres':0,'depuis':None,'adresse':site_pilotage.STAGING,'controle':None,'ci':None}


templates.env.globals['publication_site']=publication_site
def plateaux_3d_a_valider():
    from coordination import chaine3d
    return chaine3d.a_valider()
templates.env.globals['plateaux_3d_a_valider']=plateaux_3d_a_valider
templates.env.tests['contient']=lambda suite,valeur:valeur in (suite or ())  # selectattr("liste", "contient", x)


def hote(request):
    from coordination import acces
    origin=acces.origine(request)  # https sur le nom public du tunnel (serveur, derrière Cloudflare Access), http en local
    if origin not in acces.origines():raise HTTPException(403,'Interface réservée à ce Mac.')
    return origin


def session(request):
    now=time.time()
    for key in list(portal.SESSIONS):
        if portal.SESSIONS[key]<now:portal.SESSIONS.pop(key,None)
    token=request.cookies.get(COOKIE)
    if token not in portal.SESSIONS:
        if len(portal.SESSIONS)>=128:portal.SESSIONS.pop(next(iter(portal.SESSIONS)))
        token=secrets.token_hex(32)
    portal.SESSIONS[token]=now+28800
    return token


def garde(request:Request):
    """Formulaire venu de cette interface : hôte, origine et session vérifiés. Cookie SameSite=Strict."""
    origin=hote(request)
    token=request.cookies.get(COOKIE,'')
    if request.headers.get('origin')!=origin:raise HTTPException(403,'Action attendue depuis cette interface.')
    if not token or portal.SESSIONS.get(token,0)<time.time():raise HTTPException(403,'Rechargez la page pour reprendre votre session.')


def garde_lecture(request:Request):
    """Données de la page ouverte : hôte et session vérifiés, jamais depuis une autre origine."""
    origin=hote(request);token=request.cookies.get(COOKIE,'')
    if request.headers.get('origin') not in (None,origin):raise HTTPException(403,'Origine du navigateur refusée.')
    if not token or portal.SESSIONS.get(token,0)<time.time():raise HTTPException(403,'Rechargez la page pour reprendre votre session.')


def instantane():
    """État réel, ou état vide avec une erreur lisible si Paperclip ne répond pas."""
    try:return portal.snapshot(),None
    except HTTPException as exc:return {'missions':[],'agents':[],'contexts':[],'drafts':[],'capabilities':{'capabilities':[]},'office':{'members':[],'events':[]},'maintenance':False,'lessons_pending':0},exc.detail


def plafonds():
    try:return usage.policy()
    except (OSError,ValueError):return {}


def tous(data):return [m for m in data['missions'] if not m['technical']]


def travail(data):
    """Le travail vivant : ni recettes techniques, ni missions annulées ou écartées (elles restent dans l'historique)."""
    return [m for m in tous(data) if m['status'] not in {'CANCELLED','DEFERRED_BY_USER'}]


def agence_a_valider():
    from coordination import agence_seo
    return agence_seo.nombre_a_valider() if agence_seo.cerveau.BASE.is_file() else 0


def rapport_seo_a_lire():
    try:
        from coordination import agence_rapports,cerveau
        return agence_rapports.a_lire() if cerveau.BASE.is_file() else 0
    except Exception:return 0


def bandeau(data,etat_erreur,liste):
    missions=travail(data)
    # Comme noctua : ce qui limite vraiment le travail, ce sont les fenêtres 5 h et semaine de l'abonnement Codex.
    return {'nb_a_valider':sum(m['status'] in ATTENTION for m in missions)+agence_a_valider(),'nb_lecons':data.get('lessons_pending',0),'nb_rapport':1 if bilans.a_consulter() else 0,'nb_actifs':sum(m['status'] in ACTIFS for m in missions),
            'en_ligne':etat_erreur is None,'maintenance':data.get('maintenance',False),'disque_go':shutil.disk_usage(ROOT).free/1073741824,
            'quota':quota_codex.actuel(),'quota_seuil':QUOTA_SEUIL,'nb_rapport_seo':rapport_seo_a_lire()}


def rendre(request,gabarit,actif,etat_erreur=None,data=None,liste=None,**contexte):
    origine=hote(request)
    token=session(request)
    if data is None:data,etat_erreur=instantane()
    if liste is None:liste=tableau.fiches(travail(data))
    query=request.query_params
    contexte.update(request=request,actif=actif,bandeau=bandeau(data,etat_erreur,liste),etat_erreur=etat_erreur,info=query.get('info','')[:300],erreur=query.get('erreur','')[:400],contextes=data.get('contexts',[]))
    response=templates.TemplateResponse(request,gabarit,contexte)
    response.set_cookie(COOKIE,token,max_age=28800,httponly=True,samesite='strict',path='/',secure=origine.startswith('https://'))
    response.headers.update(ENTETES)
    return response


def retour(chemin,info=None,erreur=None):
    query={k:v for k,v in (('info',info),('erreur',erreur)) if v}
    # Une adresse qui porte déjà des paramètres (?etape=fin) les garde : le message s'ajoute avec &.
    return RedirectResponse(chemin+(('&' if '?' in chemin else '?')+urlencode(query) if query else ''),status_code=303)


async def champs(request):
    return parse_qs((await request.body()).decode('utf-8',errors='replace'),keep_blank_values=True)


def un(valeurs,nom,defaut=''):return valeurs.get(nom,[defaut])[0]


@router.get('/statique/{chemin:path}')
def statique(chemin:str):
    base=STATIC.resolve();fichier=(base/chemin).resolve()
    if base not in fichier.parents or fichier.suffix not in EXTENSIONS or not fichier.is_file():raise HTTPException(404)
    return FileResponse(fichier,headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})


def sante(en_ligne):
    sauvegardes=[p for p in (ROOT/'backups').glob('lab-*') if any(p.iterdir())] if (ROOT/'backups').is_dir() else []
    derniere=max((p.stat().st_mtime for p in sauvegardes),default=None)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:11434/api/tags',timeout=.4):ollama=True
    except OSError:ollama=False
    return {'paperclip':en_ligne,'ollama':ollama,'sauvegarde':datetime.fromtimestamp(derniere,timezone.utc) if derniere else None}


@router.get('/')
def accueil(request:Request):
    """Comme noctua : le site et le SEO d'abord (Search Console, pages, agence SEO) ; le fonctionnement de l'Atelier est dans /coulisses."""
    data,erreur=instantane();liste=tableau.fiches(travail(data));db=portal.lessons_db()
    maintenant=datetime.now(PARIS);seo=None;erreur_seo=None;g={}
    try:
        from coordination import accueil_seo
        seo=accueil_seo.donnees()
    except Exception as exc:erreur_seo=type(exc).__name__+' : '+str(exc)[:200]  # le SEO ne doit jamais empêcher d'ouvrir l'Atelier
    if seo and seo['search_console']['branchee']:
        series=seo['search_console']['series']
        g={'impressions':graphiques.colonnes_par_jour(series,'impressions','impressions'),'clics':graphiques.colonnes_par_jour(series,'clics','clics'),
           'courbe':graphiques.courbe([(p['jour'],p['impressions']) for p in series],'impressions'),
           'requetes':graphiques.barres_classees([{'nom':r['requete'],'valeur':r['impressions'],'clics':r['clics'],'position':graphiques.nombre(r['position'],1),'detail':r['route']}
                                                  for r in seo['search_console']['requetes']],'Impressions par recherche','impressions',6,(('clics','Clics'),('position','Position')),'Recherche')}
    return rendre(request,'accueil.html','/',rapport_nouveau=bilans.a_consulter(),etat_erreur=erreur,data=data,liste=liste,maintenant=maintenant,seo=seo,erreur_seo=erreur_seo,g=g,
                  a_valider=[f for f in liste if f['status'] in ATTENTION],lecons=lessons.listing(db,'proposed'),sante=sante(erreur is None))


@router.get('/coulisses')
def coulisses(request:Request):
    """L'ancien accueil : le fonctionnement de l'Atelier (missions, tokens, temps des agents, activité), pour qui veut suivre la machine."""
    data,erreur=instantane();rows=travail(data);liste=tableau.fiches(rows);db=portal.lessons_db()
    maintenant=datetime.now(PARIS);actives=lessons.listing(db,'approved')
    limite=(maintenant-timedelta(days=maintenant.weekday()+7)).isoformat()
    a_decider=[f for f in liste if f['status'] in ATTENTION]
    valides=[f for f in liste if f['status']=='APPROVED']
    star=valides[0] if valides else None
    etats=etats_agents(data,liste)
    return rendre(request,'coulisses.html','/coulisses',rapport_nouveau=bilans.a_consulter(),etat_erreur=erreur,data=data,liste=liste,maintenant=maintenant,a_valider=[{**f,'apercu':tableau.apercu(f['job'])} for f in a_decider],en_cours=[f for f in liste if f['status'] in ACTIFS],
                  lecons=lessons.listing(db,'proposed'),nb_lecons_actives=len(actives),activite=tableau.fil(liste,[*lessons.listing(db,'proposed'),*actives]),agents=[e for e in etats if e['etat']!='repos'],
                  bilan=tableau.bilan(liste,maintenant,sum((l.get('decided_at') or '')>=limite for l in actives)),kpi=tableau.indicateurs(liste),g=tableau.graphiques_accueil(liste),
                  star=star,star_apercu=tableau.apercu(star['job']) if star else None,
                  prochaines=[{**f,'apercu':tableau.apercu(f['job'])} for f in sorted(liste,key=lambda f:(f['status'] not in ATTENTION,f['status'] not in ACTIFS))[:4]],
                  sante=sante(erreur is None),brouillons=data.get('drafts',[]))


@router.get('/a-valider')
def a_valider(request:Request):
    data,erreur=instantane();liste=tableau.fiches(travail(data));cartes=[]
    for f in liste:
        if f['status'] not in ATTENTION:continue
        try:detail=portal.detail(f['id'])
        except HTTPException:detail=dict(f,documents={},card=None,description='')
        document=next((detail['documents'][n] for n in ('livrable.md','cadrage.md') if detail.get('documents',{}).get(n)),None)
        cartes.append({'d':detail,'f':f,'document':document})
    agence,erreur_agence=[],None
    try:
        from coordination import agence_seo
        if agence_seo.cerveau.BASE.is_file():agence=agence_seo.a_valider()
    except Exception as exc:erreur_agence=type(exc).__name__+' : '+str(exc)[:200]
    return rendre(request,'a_valider.html','/a-valider',etat_erreur=erreur,data=data,liste=liste,cartes=cartes,decisions=any(c['d'].get('card') for c in cartes),agence=agence,erreur_agence=erreur_agence)


@router.post('/missions/{iid}/decision',dependencies=[Depends(garde)])
async def decider(iid:str,request:Request):
    valeurs=await champs(request);action=un(valeurs,'action');motif=un(valeurs,'motif').strip()
    if action=='reject' and not motif:return retour('/missions/'+iid if un(valeurs,'retour')=='/missions/'+iid else '/a-valider',erreur='Le motif du refus est obligatoire : il sert à tirer une leçon.')
    reponses=[]
    for nom,contenu in valeurs.items():
        if nom.startswith('texte-') and contenu[0].strip():reponses.append(portal.Answer(questionId=nom[6:],otherText=contenu[0].strip()))
        elif nom.startswith('choix-') and contenu[0]:reponses.append(portal.Answer(questionId=nom[6:],optionIds=[contenu[0]]))
    try:
        corps=portal.Decision(card_id=un(valeurs,'card_id'),version=int(un(valeurs,'version','0')),brief_sha256=un(valeurs,'brief_sha256'),action=action,answers=reponses,reason=motif)
        resultat=portal.decision(iid,corps)
    except HTTPException as exc:return retour('/missions/'+iid if un(valeurs,'retour')=='/missions/'+iid else '/a-valider',erreur=str(exc.detail))
    except ValueError:return retour('/a-valider',erreur='Formulaire périmé : actualisez la page.')
    cible=un(valeurs,'retour');cible=cible if cible in {'/a-valider','/missions/'+iid} else '/a-valider'
    return retour(cible,info=resultat['message'])


def page_calendrier(request,semaine_demandee):
    data,erreur=instantane();liste=tableau.fiches(travail(data));aujourdhui=datetime.now(PARIS).date()
    cette_semaine=aujourdhui-timedelta(days=aujourdhui.weekday())
    try:lundi=date.fromisoformat(semaine_demandee) if semaine_demandee else None
    except ValueError:lundi=None
    if lundi:lundi-=timedelta(days=lundi.weekday())
    else:lundi=tableau.semaine_active(liste,aujourdhui)
    jours=tableau.semaine(liste,lundi)
    try:
        from coordination import agence_seo
        agence=agence_seo.calendrier(lundi) if agence_seo.cerveau.BASE.is_file() else {}
    except Exception:agence={}  # l'agence ne doit jamais empêcher d'afficher les missions
    for j in jours:j['agence']=agence.get(j['date'],[])
    try:strategie=agence_seo.strategie(lundi) if agence_seo.cerveau.BASE.is_file() else None
    except Exception:strategie=None
    return rendre(request,'calendrier.html','/calendrier',etat_erreur=erreur,data=data,liste=liste,jours=jours,lundi=lundi,aujourdhui=aujourdhui,cette_semaine=cette_semaine,strategie=strategie,
                  precedente=lundi-timedelta(days=7),suivante=lundi+timedelta(days=7),en_cours=[f for f in liste if f['status'] in ACTIFS],brouillons=data.get('drafts',[]))


@router.get('/calendrier')
def calendrier(request:Request,semaine:str=''):return page_calendrier(request,semaine)


@router.get('/missions')
def missions(request:Request):return retour('/calendrier')


@router.get('/missions/{iid}')
def mission(request:Request,iid:str):
    """La mission en direct : son avancement, l'action réelle de l'agent, et la décision quand elle vous attend."""
    try:detail=portal.detail(iid)
    except HTTPException as exc:return retour('/calendrier',erreur=str(exc.detail))
    data,erreur=instantane();fiche=tableau.fiche({k:detail[k] for k in ('id','identifier','title','status','label','version','context','team','updated_at','paperclip_url','technical')})
    attente=detail['status'] in {'AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT'}
    vivant=detail['status'] in ACTIFS or (attente and not detail.get('card'))
    return rendre(request,'mission.html','/calendrier',pdf_etat=pdf.etat(fiche['job']),etat_erreur=erreur,data=data,detail=detail,fiche=fiche,etapes_parcours=tableau.parcours(fiche),vivant=vivant,direct=suivi_direct(detail,data),clos=detail['status'] in CLOS,actif_mission=detail['status'] in {'FRAMING','EXECUTING'})


def job_pdf(iid):
    job=tableau.lire_job(iid)
    if not pdf.etat(job):raise HTTPException(404,'Aucun PDF possible pour cette mission.')
    return job


@router.post('/missions/{iid}/pdf',dependencies=[Depends(garde)])
def fabriquer_pdf(iid:str):
    job=job_pdf(iid);marque=(portal.manager().config()['contexts'].get(job.get('context')) or {}).get('name') or 'L’Atelier'
    try:titre=str(portal.manager().api('GET','/issues/'+job['issue_id']).get('title') or '')
    except (OSError,ValueError,KeyError,AttributeError):titre=''
    try:recu=pdf.fabriquer(job,marque,titre)
    except ValueError as exc:return retour('/missions/'+iid,erreur=str(exc))
    return retour('/missions/'+iid,info='PDF prêt : '+str(recu['pages'])+' page(s). Rien n’a été envoyé.')


@router.get('/missions/{iid}/pdf',dependencies=[Depends(garde_lecture)])
def telecharger_pdf(iid:str):
    job=job_pdf(iid)
    if not pdf.etat(job)['pret']:raise HTTPException(404,'PDF pas encore fabriqué.')
    return FileResponse(pdf.chemin(job),media_type='application/pdf',filename=pdf.nom_fichier(job),headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.get('/missions/{iid}/visuels/{nom}',dependencies=[Depends(garde_lecture)])
def visuel_mission(iid:str,nom:str):
    job=tableau.lire_job(iid);chemin=visuels.chemin_image(job,portal.manager().work(job),nom) if job else None
    if not chemin:raise HTTPException(404,'Visuel introuvable.')
    return FileResponse(chemin,media_type='image/png',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


def suivi_direct(detail,data):
    """Ce qui se passe maintenant, d'après les runs vivants de Paperclip. Rien n'est inventé entre deux étapes."""
    iid=detail['id'];status=detail['status']
    if detail.get('card'):return None
    for membre in data['office']['members']:
        if any(x.get('id')==iid for x in membre.get('missions',[])):
            agent=next((a for a in data['agents'] if a['id']==membre['agent_id']),None)
            nom=EQUIPE.get(agent['name'],(agent['name'],))[0] if agent else 'Un agent'
            try:action=tableau.action_courante(portal.agent_activity(membre['agent_id'])['items'])
            except HTTPException:action=''
            return {'titre':nom+(' travaille sur votre demande' if membre.get('running') else ' va commencer'),'action':action,'agent_id':membre['agent_id'],'precision':None}
    if status=='REPRISE_DEMANDEE':
        motif=(detail.get('reprises') or [{}])[-1].get('motif','')
        return {'titre':'Votre refus est enregistré : le travail va reprendre','action':'Votre motif : '+motif if motif else '','agent_id':None,'precision':'Le superviseur relance l’équipe dans la minute.'}
    if status=='QUEUED':return {'titre':'Demande reçue','action':'','agent_id':None,'precision':'Le superviseur la prend en charge dans la minute.'}
    if status in {'FRAMING','EXECUTING'}:return {'titre':'Le superviseur prépare l’étape suivante','action':'','agent_id':None,'precision':'L’agent suivant démarre dans quelques instants.'}
    if status in {'AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT'}:return {'titre':'Votre réponse est enregistrée','action':'','agent_id':None,'precision':'La suite démarre dans la minute.'}
    return None


@router.get('/direct',dependencies=[Depends(garde_lecture)])
def direct():
    """Ce que le navigateur doit signaler : décisions attendues, leçons à valider, missions en cours."""
    data,erreur=instantane();attentes=[]
    quoi={'AWAITING_INFORMATION':'une question vous attend','AWAITING_LAUNCH':'le cadrage attend votre accord','AWAITING_RESULT':'le résultat attend votre accord','RESULT_REJECTED':'refusée : à relancer ou à fermer','PLAN_REJECTED':'refusée : à relancer ou à fermer'}
    for m in travail(data):
        if m['status'] in ATTENTION:attentes.append({'cle':m['id']+':'+m['status']+':'+str(m.get('version')),'mission':m['id'],'identifiant':m['identifier'],'texte':quoi.get(m['status'],'à vérifier'),'lien':'/missions/'+m['id']})
    nouveau=bilans.a_consulter()
    if nouveau:attentes.append({'cle':'rapport:'+nouveau['lundi'],'mission':None,'identifiant':'Rapport','texte':'nouveau rapport de la semaine à consulter','lien':'/bilan/'+nouveau['lundi']+'/parcours'})
    nb_nina=0
    try:
        from coordination import nina
        n=nina.activite(1);nb_nina=1 if n['en_cours_id'] else 0
        for r in n['recentes']:attentes.append({'cle':'nina:'+r['id'],'mission':None,'identifiant':'Nina','texte':'a répondu à : '+r['question'][:70] if r['statut']=='fait' else 'n’a pas pu répondre : '+r['question'][:60],'lien':'/nina/'+r['id']})
    except Exception:pass  # le suivi de Nina ne doit jamais casser le bandeau des missions
    try:
        from coordination import agence_seo
        if agence_seo.cerveau.BASE.is_file():
            with agence_seo.connecter() as db:
                for s in db.execute("SELECT id, route, maj_le FROM agence_sujet WHERE statut='a_valider'"):
                    attentes.append({'cle':'agence:'+s['id']+':'+s['maj_le'],'mission':None,'identifiant':'Agence SEO','texte':'page à valider : '+s['route'],'lien':'/a-valider#agence-'+s['id']})
    except Exception:pass  # l'agence ne doit jamais casser le bandeau des missions
    lecons=data.get('lessons_pending',0)
    if lecons:attentes.append({'cle':'lecons:'+str(lecons),'mission':None,'identifiant':'Leçons','texte':'une leçon attend votre validation' if lecons==1 else str(lecons)+' leçons attendent votre validation','lien':'/lecons'})
    return {'en_ligne':erreur is None,'attentes':attentes,'nb_a_valider':sum(m['status'] in ATTENTION for m in travail(data))+agence_a_valider(),'nb_lecons':lecons,'nb_actifs':sum(m['status'] in ACTIFS for m in travail(data)),'nb_rapport':1 if nouveau else 0,'nb_nina':nb_nina}


@router.post('/missions/{iid}/reprendre',dependencies=[Depends(garde)])
async def relancer(iid:str,request:Request):
    valeurs=await champs(request)
    try:return retour('/missions/'+iid,info=portal.reprendre(iid,un(valeurs,'motif'))['message'])
    except HTTPException as exc:return retour('/missions/'+iid,erreur=str(exc.detail))


@router.post('/missions/{iid}/fermer',dependencies=[Depends(garde)])
def fermer(iid:str):
    try:return retour('/a-valider',info=portal.close_mission(iid)['message'])
    except HTTPException as exc:return retour('/missions/'+iid,erreur=str(exc.detail))


@router.get('/livrables')
def livrables(request:Request,filtre:str='tous'):
    data,erreur=instantane();liste=tableau.fiches(travail(data));cases=[]
    for f in liste:
        vignette=tableau.apercu(f['job'])
        if vignette:cases.append({'fiche':f,'apercu':vignette,'attente':f['status'] in ATTENTION})
    cases.sort(key=lambda c:not c['attente'])
    comptes={'tous':len(cases),'attente':sum(c['attente'] for c in cases),'valides':sum(c['fiche']['status']=='APPROVED' for c in cases)}
    filtre=filtre if filtre in comptes else 'tous'
    visibles=[c for c in cases if filtre=='tous' or (filtre=='attente' and c['attente']) or (filtre=='valides' and c['fiche']['status']=='APPROVED')]
    return rendre(request,'livrables.html','/livrables',etat_erreur=erreur,data=data,liste=liste,cases=visibles,comptes=comptes,filtre=filtre)


def etats_agents(data,liste=None,tous=False):
    liste=tableau.fiches(travail(data)) if liste is None else liste
    membres={m['agent_id']:m for m in data['office']['members']}
    parts,traitees,echecs=tableau.jetons_par_role(liste);etats=[];statuts=metiers.statuts()
    # Seuls les agents du parcours de mission figurent ici ; le CEO Paperclip n'y joue aucun rôle.
    connus={**EQUIPE,**(HORS_PARCOURS if tous else {})}
    for agent in (a for a in data['agents'] if a['name'] in connus):
        nom,role_texte,niveau,icone=connus[agent['name']]
        role=ROLES.get(agent['name']);membre=membres.get(agent['id'],{})
        if membre.get('running'):etat='actif'
        elif membre.get('queued') or membre.get('requests'):etat='attente'
        else:etat='repos'
        fait=traitees.get(role,0)
        cible=(membre.get('missions') or [{}])[0].get('title') if etat=='actif' else None
        demande=(membre.get('requests') or [{}])[0].get('title') if membre.get('requests') else None
        derniere=max((e['fin'] for f in liste for e in f['etapes'] if e['fin'] and role==tableau.role_compte(e)),default=None)
        if agent['name']=='SEO IA':  # Nina répond aussi hors mission, directement depuis Demander : ses réponses comptent
            from coordination import nina
            n=nina.activite()
            if n['en_cours'] and etat=='repos':etat='actif';cible='Répond à : '+n['en_cours']
            fait+=n['faites'];derniere=max(filter(None,[derniere,n['derniere']]),default=None)
        etats.append({'id':agent['id'],'nom':nom,'prenom':PRENOMS.get(agent['name']),'role':role_texte,'niveau':niveau,'icone':icone,'etat':etat,'cible':cible,'demande':demande,'requetes':membre.get('requests',[]),
                      'traitees':fait,'reussite':round(100*(fait-echecs.get(role,0))/fait) if fait else None,'part':parts.get(role),'dernier':derniere,'modele':'Codex','technique':agent['name'],'qualification':statuts.get(agent['name'])=='en_qualification'})
    return etats


def centres(nombre):
    """Abscisses des liaisons : chaque carte occupe 25 % de la largeur, moins au-delà de 4 cartes (la rangée ne dépasse jamais 100 %)."""
    part=min(25,100/max(nombre,1))
    return [50-nombre*part/2+part*(i+.5) for i in range(nombre)]


@router.get('/agents')
def agents(request:Request,vue:str='bureau',agent:str='',mission:str=''):return page_agents(request,None,vue,agent,mission)


@router.get('/agents/etat',dependencies=[Depends(garde_lecture)])
def etat_bureau():
    """État réel lu par le bureau Pixel Agents toutes les cinq secondes."""
    return portal.snapshot()


@router.get('/agents/{aid}')
def agent(request:Request,aid:str,vue:str='bureau'):return page_agents(request,aid,vue)


@router.get('/agents/{aid}/activite',dependencies=[Depends(garde_lecture)])
def activite_agent(aid:str):return portal.agent_activity(aid)


def page_agents(request,choisi,vue='bureau',agent_suivi='',mission_suivie=''):
    data,erreur=instantane();liste=tableau.fiches(travail(data));etats=etats_agents(data,liste);activite=None
    fiches=etats_agents(data,liste,tous=True)
    if choisi and not any(e['id']==choisi for e in fiches):return retour('/agents')
    if choisi and next(e for e in fiches if e['id']==choisi)['technique'] in HORS_PARCOURS:activite={'items':[],'run':None,'mission':None}
    elif choisi:
        try:activite=portal.agent_activity(choisi)
        except HTTPException as exc:activite={'erreur':exc.detail,'items':[],'run':None,'mission':None}
    db=portal.lessons_db();proposees=lessons.listing(db,'proposed')
    erreurs={'id':None,'lien':'/lecons','automatique':True,'nom':'Leçons','role':'Analyse chaque refus et propose une leçon','niveau':3,'icone':'warning-circle','etat':'actif' if any(l['suggestion']=='pending' for l in proposees) else 'attente' if proposees else 'repos','cible':None,'demande':(str(len(proposees))+' leçon(s) à valider') if proposees else None,'requetes':[],'traitees':len(lessons.listing(db,'approved'))+len(proposees),'reussite':None,'part':None,'dernier':None,'modele':'Codex','technique':'Codex isolé (ni réseau ni fichiers)'}
    derniers=bilans.disponibles()
    bilan_agent={'id':None,'lien':'/bilan','automatique':True,'nom':'Analyste','role':'Analyse la semaine chaque dimanche à 19 h','niveau':3,'icone':'clock-counter-clockwise','etat':'actif' if bilans.en_preparation() else 'repos','cible':None,'demande':None,'requetes':[],'traitees':len(derniers),'reussite':None,'part':None,'dernier':None,'modele':'Codex','technique':'Analyste hebdomadaire, appel Codex isolé'}
    etages=[{'nom':nom,'agents':[e for e in [*etats,erreurs,bilan_agent] if e['niveau']==i]} for i,nom in enumerate(NIVEAUX)]
    equipe={nom:{'role':ligne[0],'prenom':PRENOMS.get(nom)} for nom,ligne in {**EQUIPE,**HORS_PARCOURS}.items()}
    return rendre(request,'agents.html','/agents',equipe=equipe,etat_erreur=erreur,data=data,liste=liste,etages=[e for e in etages if e['agents']],etats=etats,choisi=next((e for e in fiches if e['id']==choisi),None),activite=activite,centres=centres,chaines=tableau.chaines(liste),vue='organisation' if vue=='organisation' else 'bureau',sans_boost=True,agent_suivi=agent_suivi if any(e['id']==agent_suivi for e in fiches) else '',mission_suivie=next((f for f in liste if f['id']==mission_suivie),None))


def _lundi(valeur):
    try:return date.fromisoformat(valeur) if valeur else None
    except ValueError:return None


# Les vues du cerveau, rangées là où elles servent (demande de l'utilisateur du 17 novembre 2026) : le Cerveau SEO montre
# l'architecture ; la production de Nina va dans l'Agence SEO ; l'ancien site dans « Site » ; le technique dans Réglages.
ADRESSES_VUE={'graphe':'/cerveau','reseau':'/cerveau?vue=reseau','redaction':'/agence/redaction','contenus':'/agence/contenus',
              'site':'/site/bascule','controles':'/reglages/cerveau','vecteurs':'/reglages/cerveau?vue=vecteurs','evaluation':'/reglages/cerveau?vue=evaluation'}
ESPACES={
    'cerveau':{'titre':'Cerveau SEO','sous_titre':"L'architecture du site à construire : ses pages, leurs liens et leurs mots-clés.",'actif':'/cerveau',
               'onglets':[('graphe','Arborescence','/cerveau'),('reseau','Réseau','/cerveau?vue=reseau')]},
    'agence':{'titre':'Agence SEO','sous_titre':"Ce que l'équipe produit : le cycle de la semaine, les balises et les textes écrits par Nina.",'actif':'/agence',
              'onglets':[('semaine','La semaine','/agence'),('redaction','Balises','/agence/redaction'),('contenus','Textes','/agence/contenus')]},
    'ancien':{'titre':'Ancien site','sous_titre':"labelle-table.com aujourd'hui : ce que Google en voit, et les redirections à prévoir pour la bascule.",'actif':'/site/ancien-site','onglets':[]},
    'coulisses':{'titre':'Coulisses du cerveau','sous_titre':"Pour vérifier la machine : contrôles des données, carte des vecteurs, évaluation de Nina.",'actif':'/reglages',
                 'onglets':[('controles','Contrôles','/reglages/cerveau'),('vecteurs','Carte des vecteurs','/reglages/cerveau?vue=vecteurs'),('evaluation','Évaluation de Nina','/reglages/cerveau?vue=evaluation')]},
}
ESPACE_DE={'graphe':'cerveau','reseau':'cerveau','redaction':'agence','contenus':'agence','site':'ancien','controles':'coulisses','vecteurs':'coulisses','evaluation':'coulisses'}


def adresse_vue(vue,serie=''):
    a=ADRESSES_VUE[vue]
    return a+(('&' if '?' in a else '?')+urlencode({'serie':serie}) if serie else '')


def vue_cerveau(request,vue,serie=''):
    """Une vue du cerveau dans son espace (titre, onglets, entrée du menu)."""
    from coordination import evaluation_nina,visualisation
    try:controles=visualisation.controles();erreur_cerveau=None
    except Exception as exc:controles=[];erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    arbre=evaluation=site=redaction=contenus=None
    if vue=='graphe':
        try:arbre=visualisation.arbre()
        except Exception as exc:erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    if vue=='evaluation':
        try:evaluation=evaluation_nina.vue(serie or None)
        except (OSError,ValueError) as exc:erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    if vue=='site':
        from coordination import site_actuel
        try:site=site_actuel.rapport()
        except Exception as exc:erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    if vue=='redaction':
        from coordination import redaction_seo
        try:redaction=redaction_seo.vue()
        except Exception as exc:erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    if vue=='contenus':
        from coordination import contenus_seo
        try:contenus=contenus_seo.vue()
        except Exception as exc:erreur_cerveau=type(exc).__name__+' : '+str(exc)[:200]
    espace=ESPACES[ESPACE_DE[vue]]
    return rendre(request,'cerveau.html',espace['actif'],controles=controles,erreur_cerveau=erreur_cerveau,vue=vue,arbre=arbre,evaluation=evaluation,site=site,redaction=redaction,
                  contenus=contenus,espace=espace,nom_espace=ESPACE_DE[vue],carre=bool(controles) and all(c['etat']!='attention' for c in controles))


@router.get('/cerveau')
def page_cerveau(request:Request,vue:str='graphe',serie:str=''):
    """Le cerveau SEO : l'architecture du site (arborescence, réseau). Les autres vues, rangées ailleurs, y sont redirigées."""
    if vue=='agence':return RedirectResponse('/agence',status_code=303)  # l'agence a sa page depuis le 10 novembre
    if vue in ADRESSES_VUE and ESPACE_DE[vue]!='cerveau':return RedirectResponse(adresse_vue(vue,serie),status_code=303)  # anciennes adresses
    return vue_cerveau(request,vue if vue in ('graphe','reseau') else 'graphe')


@router.get('/agence/redaction')
def page_agence_redaction(request:Request):return vue_cerveau(request,'redaction')


@router.get('/agence/contenus')
def page_agence_contenus(request:Request):return vue_cerveau(request,'contenus')


@router.get('/site/bascule')
async def page_bascule(request:Request):
    """Remplacer l'ancien site par le nouveau : ce qui reste, le jour J, le suivi (coordination/bascule.py)."""
    from coordination import bascule
    try:etat,erreur=await run_in_threadpool(bascule.etat),None
    except Exception as exc:etat,erreur=None,type(exc).__name__+' : '+str(exc)[:200]
    return rendre(request,'bascule.html','/site/bascule',bascule=etat,erreur_bascule=erreur)


@router.get('/site/ancien-site')
def page_ancien_site(request:Request):return RedirectResponse('/site/bascule',status_code=303)  # devenue « Bascule » le 23 novembre 2026


@router.get('/reglages/cerveau')
def page_coulisses_cerveau(request:Request,vue:str='controles',serie:str=''):
    return vue_cerveau(request,vue if vue in ('controles','vecteurs','evaluation') else 'controles',serie)


@router.post('/cerveau/evaluation/{serie}/{ident}',dependencies=[Depends(garde)])
async def valider_reponse_nina(request:Request,serie:str,ident:str):
    """Votre verdict sur une réponse de Nina : il s'ajoute à la proposition, sans l'effacer."""
    from coordination import evaluation_nina
    valeurs=await champs(request);ident=ident.upper()
    if not ident.isalnum() or len(ident)>4:raise HTTPException(404)
    retour_page=adresse_vue('evaluation',serie)+f'#q-{ident}'
    try:evaluation_nina.valider(serie,ident,un(valeurs,'verdict'),un(valeurs,'remarque'))
    except (OSError,ValueError) as exc:return retour(adresse_vue('evaluation',serie),erreur=str(exc)[:300])
    return RedirectResponse(retour_page,status_code=303)


@router.post('/cerveau/redaction/lancer',dependencies=[Depends(garde)])
def lancer_redaction():
    """Nina rédige le prochain lot de pages (un appel Codex isolé) ; rien n'est décidé sans votre validation."""
    from coordination import redaction_seo
    try:redaction_seo.lancer()
    except ValueError as exc:return retour('/agence/redaction',erreur=str(exc)[:300])
    return RedirectResponse('/agence/redaction',status_code=303)


@router.post('/cerveau/redaction/page',dependencies=[Depends(garde)])
async def decider_redaction(request:Request):
    """Valider votre version d'une page (elle devient décision du cerveau) ou la refuser avec un motif (Nina la reprend)."""
    from coordination import redaction_seo
    valeurs=await champs(request);route=un(valeurs,'route');action=un(valeurs,'action')
    ancre='#p-'+''.join(c if c.isalnum() else '-' for c in route).strip('-')
    try:
        if action=='valider':redaction_seo.valider(route,un(valeurs,'h1'),un(valeurs,'title'),un(valeurs,'description'))
        elif action=='refuser':redaction_seo.refuser(route,un(valeurs,'remarque'))
        else:raise ValueError('Action inconnue.')
    except ValueError as exc:return retour('/agence/redaction'+ancre,erreur=str(exc)[:300])
    return RedirectResponse('/agence/redaction'+ancre,status_code=303)


@router.post('/cerveau/contenus/lancer',dependencies=[Depends(garde)])
def lancer_contenus():
    """Nina écrit les textes du prochain lot de pages (un appel Codex isolé) ; rien n'est décidé sans votre validation."""
    from coordination import contenus_seo
    try:contenus_seo.lancer()
    except ValueError as exc:return retour('/agence/contenus',erreur=str(exc)[:300])
    return RedirectResponse('/agence/contenus',status_code=303)


@router.post('/cerveau/contenus/page',dependencies=[Depends(garde)])
async def decider_contenu(request:Request):
    """Valider votre version des textes d'une page, ou la refuser avec un motif (Nina la reprend)."""
    from coordination import contenus_seo, redaction_seo
    valeurs=await champs(request);route=un(valeurs,'route');action=un(valeurs,'action')
    ancre='#p-'+redaction_seo.ancre(route)
    try:
        if action=='valider':
            titres=valeurs.get('titre',[]);textes=valeurs.get('texte',[])
            contenu={'chapo':' '.join(un(valeurs,'chapo').split()),'textes':[{'titre':a,'texte':b.replace('\r\n','\n').strip()} for a,b in zip(titres,textes)],
                     'faq':contenus_seo.lire_faq(un(valeurs,'faq'))}
            contenus_seo.valider(route,contenu)
        elif action=='refuser':contenus_seo.refuser(route,un(valeurs,'remarque'))
        else:raise ValueError('Action inconnue.')
    except ValueError as exc:return retour('/agence/contenus'+ancre,erreur=str(exc)[:300])
    return RedirectResponse('/agence/contenus'+ancre,status_code=303)


@router.post('/cerveau/contenus/groupe',dependencies=[Depends(garde)])
async def valider_contenus_groupe(request:Request):
    """Validation groupée des pages secondaires sans alerte (hors échantillon à relire)."""
    from coordination import contenus_seo
    valeurs=await champs(request)
    try:n=contenus_seo.valider_groupe(valeurs.get('route',[]))
    except ValueError as exc:return retour('/agence/contenus',erreur=str(exc)[:300])
    return retour('/agence/contenus',info=f'{n} page(s) validée(s) en groupe. Exportez le plan pour les voir sur le site.')


@router.post('/cerveau/contenus/exporter',dependencies=[Depends(garde)])
def exporter_plan_contenus():
    """Comme l'export de l'onglet Rédaction, avec retour sur l'onglet Contenus."""
    from coordination import plan_site
    try:bilan=plan_site.ecrire()
    except (OSError,ValueError) as exc:return retour('/agence/contenus',erreur='Export impossible : '+str(exc)[:200])
    n=sum(1 for p in plan_site.export()['pages'] if p.get('contenu'))
    return retour('/agence/contenus',info=f"Plan exporté vers {bilan['fichier']} : textes de {n} page(s). Rien n'est poussé ni publié.")


@router.post('/cerveau/redaction/exporter',dependencies=[Depends(garde)])
def exporter_plan_redaction():
    """Réécrit seo/plan.json dans le dépôt du site, avec les décisions validées ; rien n'est poussé ni publié."""
    from coordination import plan_site
    try:bilan=plan_site.ecrire()
    except (OSError,ValueError) as exc:return retour('/agence/redaction',erreur='Export impossible : '+str(exc)[:200])
    return retour('/agence/redaction',info=f"Plan exporté vers {bilan['fichier']} : {bilan['au_lancement']-bilan['sans_title']} title et {bilan['au_lancement']-bilan['sans_description']} descriptions sur {bilan['au_lancement']} pages. Rien n'est poussé ni publié.")


@router.get('/site')
def page_site(request:Request,onglet:str='pages',type:str=''):
    """Back-office du site : pages (publier, retirer, rouvrir, modifier), plateaux du catalogue, mise en ligne."""
    from coordination import site_pilotage
    site=erreur_site=None
    try:site=site_pilotage.vue()
    except Exception as exc:erreur_site=exc.__class__.__name__+' : '+str(exc)[:200]  # `type` est ici le paramètre de la requête
    onglet={'a_completer':'a_corriger'}.get(onglet,onglet)  # ancienne adresse
    onglet=onglet if onglet in {'publiees','a_corriger','non_publiees','plateaux','fusionnees'} else 'publiees'
    type_probleme=type if type in site_pilotage.TYPES_PROBLEME else ''
    return rendre(request,'site.html','/site',site=site,erreur_site=erreur_site,page_site=None,onglet=onglet,nouvelle=None,corrections=None,
                  type_probleme=type_probleme,types_probleme=site_pilotage.TYPES_PROBLEME)


@router.get('/site/photo/{pid}.webp')
def photo_plateau_site(request:Request,pid:str):
    from coordination import site_pilotage
    garde_lecture(request)
    f=site_pilotage.photo(pid)
    if not f:raise HTTPException(404)
    return FileResponse(f,media_type='image/webp' if f.suffix=='.webp' else 'image/jpeg',headers={'Cache-Control':'no-cache'})


@router.get('/site/page')
def page_site_edition_visuelle(request:Request,route:str='/'):
    """Éditeur centré sur la page : on clique sur ce qu'on veut changer, un panneau l'ouvre, la page change en direct."""
    return page_site_edition(request,route,gabarit='site_editer.html')


@router.get('/site/page/formulaire')
def page_site_formulaire(request:Request,route:str='/'):
    """L'ancien éditeur en formulaire (toute la page d'un coup), gardé pour les longues réécritures."""
    return page_site_edition(request,route)


def page_site_edition(request:Request,route:str='/',gabarit:str='site.html'):
    from coordination import site_pilotage
    from coordination import apercu_site,plan_site
    try:p=site_pilotage.page(route)
    except ValueError as exc:return retour('/site',erreur=str(exc))
    plan=plan_site.export()
    for x in plan['pages']:  # une page non publiée s'affiche quand même dans son propre aperçu
        if x['route']==p['route']:x.update(au_lancement=True,publication='lancement')
    p['apercu']=apercu_site.cle_plan('actuel',plan)
    extras={}
    if gabarit=='site_editer.html':  # navigation entre pages et plateaux modifiables sur la page
        extras['toutes_pages']=[{'route':x['route'],'titre':x['titre'],'etat':x['etat']} for _n,l in site_pilotage.vue()['groupes'] for x in l]
        extras['produits']=[{k:x.get(k) for k in ('id','nom','prix_ttc','quantite','convives','composition','en_ligne')} for x in site_pilotage.produits()]
    return rendre(request,gabarit,'/site',site=None,erreur_site=None,page_site=p,onglet='publiees',nouvelle=None,corrections=None,**extras)


@router.get('/site/nouvelle')
def page_site_nouvelle(request:Request,genre:str='page'):
    from coordination import site_pilotage
    try:parents=site_pilotage.parents_possibles()
    except Exception as exc:return retour('/site',erreur=type(exc).__name__+' : '+str(exc)[:200])
    return rendre(request,'site.html','/site',site=None,erreur_site=None,page_site=None,onglet='publiees',nouvelle={'genre':'article' if genre=='article' else 'page','parents':parents},corrections=None)


@router.post('/site/nouvelle',dependencies=[Depends(garde)])
async def creer_page_site(request:Request):
    from coordination import site_pilotage
    valeurs=await champs(request);genre=un(valeurs,'genre')
    try:route=await run_in_threadpool(site_pilotage.creer_page,'article' if genre=='article' else 'page',un(valeurs,'titre'),un(valeurs,'parent'),un(valeurs,'mot_cle'))
    except (OSError,ValueError) as exc:return retour('/site/nouvelle?'+urlencode({'genre':genre}),erreur=str(exc)[:300])
    return retour('/site/page?'+urlencode({'route':route}),info='Page créée, non publiée : écrivez-la, puis publiez-la depuis la liste.')


@router.post('/site/produit/{pid}/photo',dependencies=[Depends(garde)])
async def changer_photo_site(request:Request,pid:str):
    from coordination import site_pilotage
    formulaire=await request.form();fichier=formulaire.get('photo')
    if not fichier or not getattr(fichier,'filename',''):return retour('/site?onglet=plateaux',erreur='Choisissez une photo.')
    contenu=await fichier.read()
    try:await run_in_threadpool(site_pilotage.changer_photo,pid,fichier.filename,contenu)
    except (OSError,ValueError) as exc:return retour('/site?onglet=plateaux',erreur=str(exc)[:300])
    return retour('/site?onglet=plateaux',info='Photo enregistrée : le relief 3D se recalcule en arrière-plan (quelques minutes), le site garde l’ancienne d’ici là.')


@router.get('/site/historique')
def historique_site(request:Request,route:str='',famille:str='',limite:int=150):
    """Historique des modifications du site : chaque changement, son avant et son après, et le retour à l'état d'avant."""
    from coordination import historique_site as h
    jours=pages=[];total=0;erreur_site=None
    try:
        jours,total=h.liste(route or None,famille or None,max(50,min(limite,2000)));pages=h.pages_concernees()
    except Exception as exc:erreur_site=type(exc).__name__+' : '+str(exc)[:200]
    return rendre(request,'site_historique.html','/site',jours=jours,total=total,pages=pages,route=route,famille=famille,limite=limite,familles=h.FAMILLES,erreur_site=erreur_site)


@router.post('/site/historique/retablir',dependencies=[Depends(garde)])
async def retablir_historique(request:Request):
    from coordination import historique_site as h
    valeurs=await champs(request);ici=un(valeurs,'retour') if un(valeurs,'retour').startswith('/site') else '/site/historique'
    try:r=await run_in_threadpool(h.retablir,int(un(valeurs,'id','0')))
    except (OSError,ValueError) as exc:return retour(ici,erreur=str(exc)[:300])
    return retour(ici,info=f"Version d'avant rétablie ({h.CHAMPS.get(r['genre'],r['genre'])}, {r['cle']}). Le site local est à jour ; ce retour figure lui aussi dans l'historique.")


@router.get('/site/corrections')
def page_site_corrections(request:Request):
    from coordination import site_pilotage
    return rendre(request,'site.html','/site',site=None,erreur_site=None,page_site=None,onglet='a_corriger',nouvelle=None,corrections=site_pilotage.corrections())


@router.post('/site/corrections/preparer',dependencies=[Depends(garde)])
async def preparer_corrections_site():
    from coordination import site_pilotage
    props=await run_in_threadpool(site_pilotage.preparer_corrections)
    return retour('/site/corrections',info=f'{len(props)} page(s) : relisez l’avant / après, puis validez. Rien n’est encore modifié.')


@router.post('/site/corrections/valider',dependencies=[Depends(garde)])
async def valider_corrections_site(request:Request):
    from coordination import site_pilotage
    valeurs=await champs(request)
    try:faites,ignorees=await run_in_threadpool(site_pilotage.valider_corrections,valeurs.get('route',[]))
    except (OSError,ValueError) as exc:return retour('/site/corrections',erreur=str(exc)[:300])
    message=f'{len(faites)} page(s) corrigée(s).'+(f' {len(ignorees)} ignorée(s) : modifiées depuis la proposition.' if ignorees else '')
    return retour('/site/corrections',info=message)


APERCU_ENTETES={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'SAMEORIGIN','Referrer-Policy':'same-origin',
    # Page de l'aperçu : rendue dans un cadre isolé (sandbox), sans script ; polices et images du site permises.
    'Content-Security-Policy':"sandbox; default-src 'self'; script-src 'none'; style-src 'self' 'unsafe-inline' https://use.typekit.net https://p.typekit.net https://fonts.googleapis.com; font-src 'self' data: https://use.typekit.net https://fonts.gstatic.com; img-src 'self' data: https:; frame-ancestors 'self'"}


# Aperçus du back-office : sans script, mais lisibles par le portail (même origine) pour caler les deux cadres ensemble.
APERCU_SITE_ENTETES={**APERCU_ENTETES,'Content-Security-Policy':APERCU_ENTETES['Content-Security-Policy'].replace('sandbox;','sandbox allow-same-origin;')}
# L'accueil a besoin de son script (seuil, plateaux en 3D) : il tourne dans un cadre à origine opaque, sans accès au portail
# (ni cookies, ni pages de l'Atelier) ; ses fichiers lui sont donc servis avec CORS ouvert (ce sont des fichiers publics du site).
APERCU_SCRIPT_ENTETES={**APERCU_ENTETES,'Access-Control-Allow-Origin':'*','Content-Security-Policy':APERCU_ENTETES['Content-Security-Policy'].replace('sandbox;','sandbox allow-scripts;').replace("script-src 'none'","script-src 'self' 'unsafe-inline'")}


@router.get('/site/apercu/{cle}/{chemin:path}')
def apercu_site_plan(request:Request,cle:str,chemin:str='',scripts:int=0):
    """Le site construit avec un plan (avant ou après des corrections), servi page par page dans les cadres de comparaison.
    « scripts=1 » (accueil) : page animée dans un cadre à origine opaque ; les fichiers sont alors servis avec CORS."""
    from coordination import apercu_site
    hote(request)
    entetes=APERCU_SCRIPT_ENTETES if scripts or request.headers.get('origin')=='null' else APERCU_SITE_ENTETES
    try:apercu_site.assurer_plan(cle)
    except ValueError as exc:return Response('<p>'+str(exc)[:400].replace('<','&lt;')+'</p>',status_code=409,media_type='text/html',headers=entetes)
    trouve=apercu_site.fichier_plan(cle,chemin)
    if not trouve:raise HTTPException(404)
    cible,est_html=trouve
    if est_html:
        page=apercu_site.html_plan(cle,cible)
        if entetes is APERCU_SCRIPT_ENTETES:  # accueil animé : le relais de l'éditeur (consignes du portail seulement)
            relais='<script>window.LBT_PARENT='+json.dumps(hote(request))+';</script><script>'+(STATIC/'apercu-pont.js').read_text()+'</script>'
            page=page.replace('</body>',relais+'</body>',1) if '</body>' in page else page+relais
        return Response(page,media_type='text/html',headers=entetes)
    return FileResponse(cible,headers=entetes)


@router.get('/site/corrections/comparer')
def comparer_correction_site(request:Request,route:str='/'):
    from coordination import site_pilotage
    try:avant,apres=site_pilotage.apercu_corrections()
    except ValueError as exc:return retour('/site/corrections',erreur=str(exc))
    d=site_pilotage.corrections();prop=next((p for p in d['pages'] if p['route']==route),None)
    if not prop:return retour('/site/corrections',erreur='Page sans correction en attente.')
    autres=[p['route'] for p in d['pages']];i=autres.index(route)
    liste=site_pilotage.changements(prop)
    return rendre(request,'site_comparer.html','/site',prop=prop,avant=avant,apres=apres,changements=liste,precedente=autres[i-1] if i else None,suivante=autres[i+1] if i+1<len(autres) else None,rang=i+1,total=len(autres))


@router.post('/site/page/nina',dependencies=[Depends(garde)])
async def nina_page_site(request:Request):
    """« Demander à Nina » dans l'éditeur : une proposition de textes, rien d'écrit (l'éditeur remplit, l'utilisateur enregistre)."""
    from coordination import contenus_seo
    valeurs=await champs(request);route=un(valeurs,'route')
    actuel={'chapo':un(valeurs,'chapo'),'textes':[{'titre':t,'texte':x} for t,x in zip(valeurs.get('bloc',[]),valeurs.get('texte',[]))],
            'faq':contenus_seo.lire_faq(un(valeurs,'faq'))}
    try:r=await run_in_threadpool(contenus_seo.proposer_page,route,un(valeurs,'demande'),un(valeurs,'portee','vides'),actuel)
    except ValueError as exc:return JSONResponse({'erreur':str(exc)[:300]},status_code=400)
    except Exception as exc:return JSONResponse({'erreur':'Nina n’a pas pu répondre ('+type(exc).__name__+'). Réessayez dans un moment.'},status_code=502)
    r.pop('usage',None);return JSONResponse(r,headers={'Cache-Control':'no-store'})


@router.post('/site/page',dependencies=[Depends(garde)])
async def enregistrer_page_site(request:Request):
    from coordination import site_pilotage
    valeurs=await champs(request);route=un(valeurs,'route')
    donnees={k:un(valeurs,k) for k in ('titre','h1','title','description','chapo','faq')}
    donnees.update(bloc=valeurs.get('bloc',[]),texte=valeurs.get('texte',[]))
    ici=('/site/page/formulaire?' if un(valeurs,'_formulaire') else '/site/page?')+urlencode({'route':route})
    try:await run_in_threadpool(site_pilotage.enregistrer_page,route,donnees)
    except (OSError,ValueError) as exc:return retour(ici,erreur=str(exc)[:300])
    prechauffer_apercu()
    return retour(ici,info='Enregistré. Le site local est à jour.')


@router.post('/site/{action}',dependencies=[Depends(garde)])
async def action_page_site(request:Request,action:str):
    from coordination import site_pilotage
    if action not in {'publier','retirer','rouvrir'}:raise HTTPException(404)
    valeurs=await champs(request);route=un(valeurs,'route')
    en_place='application/json' in request.headers.get('accept','')  # interrupteur de la liste : bascule sans recharger
    try:await run_in_threadpool(getattr(site_pilotage,action),route)
    except (OSError,ValueError) as exc:
        if en_place:return JSONResponse({'erreur':str(exc)[:300]},status_code=400)
        return retour('/site',erreur=str(exc)[:300])
    prechauffer_apercu()
    if en_place:return JSONResponse(await run_in_threadpool(site_pilotage.etat_page,route),headers={'Cache-Control':'no-store'})
    message={'publier':'Page publiée','retirer':'Page masquée','rouvrir':'Page rouverte'}[action]
    return retour(un(valeurs,'retour') if un(valeurs,'retour').startswith('/site') else '/site',info=f'{message} : {route}.')


@router.post('/site/produit/{pid}',dependencies=[Depends(garde)])
async def enregistrer_produit_site(request:Request,pid:str):
    from coordination import site_pilotage
    valeurs=await champs(request)
    donnees={k:un(valeurs,k) for k in ('nom','prix_ttc','quantite','convives','composition','en_ligne')}
    try:await run_in_threadpool(site_pilotage.enregistrer_produit,pid,donnees)
    except (OSError,ValueError) as exc:return retour('/site?onglet=plateaux',erreur=str(exc)[:300])
    return retour('/site?onglet=plateaux',info=f"Plateau enregistré : {donnees['nom'] or pid}.")


@router.post('/site-mise-en-ligne',dependencies=[Depends(garde)])
async def mettre_en_ligne_site(request:Request):
    """Envoi sur le staging (vérification, Supabase, reconstruction). En JSON pour la barre de publication, sinon redirection."""
    from coordination import site_pilotage
    en_place='application/json' in request.headers.get('accept','')
    try:r=await run_in_threadpool(site_pilotage.mettre_en_ligne)
    except Exception as exc:
        texte='Envoi impossible : '+type(exc).__name__+' : '+str(exc)[:250]
        return JSONResponse({'ok':False,'erreur':texte},status_code=500) if en_place else retour('/site',erreur=texte)
    if en_place:
        r['publication']=await run_in_threadpool(publication_site,True);return JSONResponse(r,headers={'Cache-Control':'no-store'})
    if r['ok']:return retour('/site',info=f"Site vérifié ({r['pages']} pages publiées, aucune erreur) et envoyé : le staging se reconstruit (2 à 3 min).")
    return retour('/site',erreur='La vérification a trouvé des erreurs : rien n’est parti (détail dans « Staging »).')


@router.get('/site/publication',dependencies=[Depends(garde_lecture)])
async def etat_publication_site():
    """État de la barre de publication, relu pendant la reconstruction du staging."""
    return JSONResponse(await run_in_threadpool(publication_site,True),headers={'Cache-Control':'no-store'})


@router.get('/agence')
def page_agence(request:Request):
    """L'agence SEO : le cycle de la semaine, ce qui attend la nuit, les rapports, les pages et les passages des agents."""
    from coordination import agence_seo
    agence=erreur_agence=None
    try:agence=agence_seo.vue() if agence_seo.cerveau.BASE.is_file() else None
    except Exception as exc:erreur_agence=type(exc).__name__+' : '+str(exc)[:200]
    return rendre(request,'agence.html','/agence',agence=agence,erreur_agence=erreur_agence,espace=ESPACES['agence'],vue='semaine')


@router.post('/agence/lancer',dependencies=[Depends(garde)])
async def lancer_agence(request:Request):
    """« Préparer la semaine maintenant », comme noctua : ouvre tout de suite le cycle de la semaine qui vient (sinon le dimanche
    à 19 h). L'analyse part au prochain battement ; veille, planning et rédaction attendent la nuit."""
    from coordination import agence_seo
    cible=un(await champs(request),'retour')
    cible=cible if cible in {'/calendrier','/agence'} else '/agence'
    semaine=agence_seo.ouvrir_cycle()
    if not semaine:return retour(cible,erreur='La semaine qui vient est déjà préparée ou en préparation.')
    return retour(cible,info="Semaine en préparation : l'analyse des statistiques part maintenant ; veille, planning et rédaction tournent cette nuit. Les pages arriveront dans « À valider ».")


@router.get('/corbeille')
def page_corbeille(request:Request):
    """Comme noctua : les versions refusées, corrigées par le relecteur ou écartées, supprimées 24 h après analyse."""
    from coordination import cerveau,corbeille
    return rendre(request,'corbeille.html','/reglages',elements=corbeille.elements() if cerveau.BASE.is_file() else [],seuil_disque=corbeille.SEUIL_DISQUE_GO)


@router.post('/corbeille/{ident}/restaurer',dependencies=[Depends(garde)])
def restaurer_corbeille(ident:str):
    """La version revient dans « À valider », telle quelle (la validation Paperclip est rouverte au prochain battement)."""
    from coordination import agence_seo,agence_superviseur,corbeille
    try:sid=corbeille.restaurer(ident)
    except ValueError as exc:return retour('/corbeille',erreur=str(exc)[:200])
    s=agence_seo.sujet(sid)
    if s['issue_id']:
        try:agence_superviseur.api('PATCH','/issues/'+s['issue_id'],{'status':'in_progress','comment':'Version restaurée depuis la corbeille : elle revient à la validation.'})
        except Exception:pass  # le suivi Paperclip ne doit pas empêcher la restauration
    return retour('/a-valider',info='Version restaurée : elle est de retour dans « À valider ».')


@router.post('/corbeille/{ident}/supprimer',dependencies=[Depends(garde)])
def supprimer_corbeille(ident:str):
    from coordination import corbeille
    try:corbeille.supprimer(ident)
    except ValueError as exc:return retour('/corbeille',erreur=str(exc)[:200])
    return retour('/corbeille',info='Élément supprimé définitivement.')


@router.get('/agence/vignette/{ident}.png')
def vignette_agence(request:Request,ident:str):
    """La vignette d'une page de l'agence (capture de son aperçu réel), comme les visuels des posts dans le calendrier de noctua."""
    from coordination import apercu_site
    hote(request)
    try:image=apercu_site.vignette(ident)
    except (ValueError,OSError):raise HTTPException(404)
    return FileResponse(image,media_type='image/png',headers={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'})


@router.post('/agence/sujet/{ident}',dependencies=[Depends(garde)])
async def decider_agence(request:Request,ident:str):
    """Votre décision sur une page de l'agence : d'abord la validation native Paperclip, puis le cerveau."""
    from coordination import agence_superviseur
    valeurs=await champs(request);action=un(valeurs,'action')
    publier=un(valeurs,'publier_le').strip()
    try:
        if publier:publier=datetime.fromisoformat(publier).replace(tzinfo=PARIS).isoformat()
        message=await run_in_threadpool(agence_superviseur.decider,ident,action,un(valeurs,'motif'),publier or None)
    except (ValueError,OSError,KeyError) as exc:return retour('/a-valider#agence-'+ident,erreur=str(exc)[:300])
    return retour('/a-valider',info=message)


@router.post('/agence/sujet/{ident}/modifier',dependencies=[Depends(garde)])
async def modifier_agence(request:Request,ident:str):
    """« Demander une modification », comme dans noctua : pas un refus ; une nouvelle version, cette nuit ou tout de suite."""
    from coordination import agence_superviseur
    valeurs=await champs(request)
    try:message=await run_in_threadpool(agence_superviseur.modifier,ident,un(valeurs,'consignes'),un(valeurs,'portee','texte'),un(valeurs,'tout_de_suite')=='oui',un(valeurs,'en_regle')=='oui')
    except (ValueError,OSError,KeyError) as exc:return retour('/a-valider#agence-'+ident,erreur=str(exc)[:300])
    return retour('/a-valider',info=message)



@router.get('/agence/apercu/{ident}/{chemin:path}')
def apercu_agence(request:Request,ident:str,chemin:str=''):
    """La page telle qu'elle sera en ligne, construite par le vrai site (Astro) avec la proposition de l'agence."""
    from coordination import apercu_site
    hote(request)
    try:apercu_site.assurer(ident)
    except ValueError as exc:return Response('<p>'+str(exc)[:400].replace('<','&lt;')+'</p>',status_code=409,media_type='text/html',headers=APERCU_ENTETES)
    trouve=apercu_site.fichier(ident,chemin)
    if not trouve:raise HTTPException(404)
    cible,est_html=trouve
    if est_html:return Response(apercu_site.html(ident,cible),media_type='text/html',headers=APERCU_ENTETES)
    return FileResponse(cible,headers=APERCU_ENTETES)


@router.get('/cerveau/graphe.json')
def cerveau_graphe():
    from coordination import visualisation
    return JSONResponse(visualisation.graphe(),headers={'Cache-Control':'no-store'})


@router.get('/cerveau/vecteurs.json')
def cerveau_vecteurs():
    """La carte demande une vectorisation des pages : gardée en mémoire tant que l'index ne change pas."""
    from coordination import visualisation
    return JSONResponse(visualisation.carte_en_cache(),headers={'Cache-Control':'no-store'})


@router.get('/cerveau/page.json')
def cerveau_page(route:str):
    from coordination import outils_seo
    plan=outils_seo.plan_page(route)
    if 'erreur' in plan:return JSONResponse(plan,status_code=404)
    return JSONResponse({'page':plan['page'],'mots_cles':plan['mots_cles'][:20],'enfants':plan['enfants'][:20],'liens_sortants':plan['nombre_liens_sortants'],
                         'liens_entrants':plan['nombre_liens_entrants'],'gabarit':(plan['gabarit'] or {}).get('nom'),'site_actuel':plan['site_actuel']},headers={'Cache-Control':'no-store'})


@router.post('/cerveau/obsidian',dependencies=[Depends(garde)])
def cerveau_obsidian():
    from coordination import obsidian
    try:bilan=obsidian.exporter()
    except (OSError,ValueError) as exc:return retour('/cerveau',erreur='Export Obsidian impossible : '+str(exc)[:200])
    return retour('/cerveau',info=f"Coffre Obsidian prêt : {bilan['notes']} notes dans {bilan['dossier']}. Ouvrez ce dossier comme coffre dans Obsidian.")


@router.get('/nina')
def page_nina():
    """Ancienne adresse : les questions à Nina sont l'onglet « Question rapide » de Demander."""
    return RedirectResponse('/demande',status_code=307)


@router.post('/nina',dependencies=[Depends(garde)])
async def demander_nina(request:Request):
    from coordination import nina
    valeurs=await champs(request)
    try:ident=nina.demander(un(valeurs,'question'))
    except ValueError as exc:return retour('/demande',erreur=str(exc))
    return retour('/nina/'+ident)


def echange_nina(ident):
    from coordination import nina
    nina.reprendre_interrompues();e=nina.echange(ident)
    if not e:raise HTTPException(404,'Question introuvable.')
    return nina,e


@router.get('/nina/{ident}')
def page_question_nina(request:Request,ident:str):
    """Une question à Nina comme une mission : son avancement en direct, puis la réponse, son cheminement et vos actions."""
    try:nina,e=echange_nina(ident)
    except HTTPException:return retour('/demande',erreur='Question introuvable.')
    return rendre(request,'nina.html','/demande',e=e,etapes=nina.parcours(e),direct=nina.en_direct(e),outils=nina.outils_utilises(e),avis=nina.AVIS,phase_ms=int(time.time()*1000)%4800)


@router.get('/nina/{ident}/markdown',dependencies=[Depends(garde_lecture)])
def telecharger_nina(ident:str):
    nina,e=echange_nina(ident)
    if e['statut']!='fait':raise HTTPException(404,'Réponse pas encore prête.')
    return Response(nina.markdown(e),media_type='text/markdown; charset=utf-8',headers={'Content-Disposition':f'attachment; filename="nina-{e["debut"][:10]}-{e["id"]}.md"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.post('/nina/{ident}/garder',dependencies=[Depends(garde)])
async def garder_nina(request:Request,ident:str):
    from coordination import nina
    valeurs=await champs(request);oui=un(valeurs,'garder')=='oui'
    try:nina.garder(ident,oui)
    except ValueError as exc:return retour('/demande',erreur=str(exc))
    return retour('/nina/'+ident,info='Réponse gardée : elle reste en tête de vos questions.' if oui else 'Réponse retirée des réponses gardées.')


@router.post('/nina/{ident}/avis',dependencies=[Depends(garde)])
async def avis_nina(request:Request,ident:str):
    from coordination import nina
    valeurs=await champs(request)
    try:nina.donner_avis(ident,un(valeurs,'avis'),un(valeurs,'remarque'))
    except ValueError as exc:return retour('/nina/'+ident,erreur=str(exc))
    return retour('/nina/'+ident,info='Avis enregistré. Il reste une trace : il ne modifie ni le cerveau ni les consignes de Nina.')


@router.post('/nina/{ident}/reposer',dependencies=[Depends(garde)])
def reposer_nina(ident:str):
    try:nina,e=echange_nina(ident);nouvelle=nina.demander(e['question'])
    except HTTPException:return retour('/demande',erreur='Question introuvable.')
    except ValueError as exc:return retour('/nina/'+ident,erreur=str(exc))
    return retour('/nina/'+nouvelle)


@router.get('/rapport')
def page_rapport(request:Request,semaine:str=''):
    """Le rapport de la semaine de l'agence SEO, comme celui de noctua : l'analyste et la veille, semaine par semaine."""
    from coordination import agence_rapports
    disponibles=[];analyse=veille=None;choisie='';retenues={}
    from coordination import cerveau
    if cerveau.BASE.is_file():
        disponibles=agence_rapports.semaines()
        choisie=semaine if semaine in disponibles else (disponibles[0] if disponibles else '')
        if choisie:
            analyse=agence_rapports.rapport(choisie,'analyse');veille=agence_rapports.rapport(choisie,'veille');retenues=agence_rapports.retenues(choisie)
            agence_rapports.marquer_lu(choisie)
    return rendre(request,'rapport.html','/rapport',semaines=disponibles,choisie=choisie,analyse=analyse,veille=veille,retenues=retenues,
                  lecture=agence_rapports.lecture(analyse) if analyse else None)


@router.post('/rapport/{semaine}/retenir',dependencies=[Depends(garde)])
async def retenir_recommandation(request:Request,semaine:str):
    """Retenir une recommandation de l'analyste : Nina l'applique en priorité au prochain planning."""
    from coordination import agence_rapports
    try:
        retenue=agence_rapports.retenir(semaine,int(un(await champs(request),'indice','-1')))
    except ValueError as exc:return retour('/rapport?semaine='+semaine[:10],erreur=str(exc)[:200])
    return retour('/rapport?semaine='+semaine[:10],info='Recommandation retenue : Nina l’appliquera au prochain planning.' if retenue else 'Recommandation retirée du prochain planning.')


@router.get('/bilan')
def page_bilan(request:Request,semaine:str=''):
    """Le bilan de la semaine : les faits, puis l'analyse par Codex. Rien ne change sans vous."""
    disponibles=bilans.disponibles();choisie=_lundi(semaine) or (date.fromisoformat(disponibles[0]) if disponibles else None)
    rapport=bilans.lire(choisie) if choisie else None;avant,apres=bilans.parties(rapport) if rapport else ('','')
    return rendre(request,'bilan.html','/bilan',rapport=rapport,avant=avant,apres=apres,recos=((rapport or {}).get('analyse') or {}).get('recommandations') or [],disponibles=disponibles,choisie=choisie.isoformat() if choisie else '',
                  en_cours=bilans.semaine_close()+timedelta(days=7),preparation=bilans.en_preparation())


@router.post('/bilan',dependencies=[Depends(garde)])
async def preparer_bilan(request:Request):
    valeurs=await champs(request);lundi=_lundi(un(valeurs,'semaine'))
    if not lundi or lundi.weekday()!=0 or lundi>bilans.semaine_close()+timedelta(days=7):return retour('/bilan',erreur='Semaine invalide.')
    bilans.demarrer(lundi,forcer=True)
    return retour('/bilan',info='Bilan en préparation : il apparaît dans moins d’une minute.')


@router.post('/bilan/{semaine}/adopter',dependencies=[Depends(garde)])
async def adopter_recommandation(request:Request,semaine:str):
    valeurs=await champs(request);lundi=_lundi(semaine)
    try:numero=bilans.adopter(lundi,int(un(valeurs,'rang') or -1),portal.lessons_db()) if lundi else None
    except ValueError as exc:return retour('/bilan',erreur=str(exc))
    if numero is None:return retour('/bilan',erreur='Rapport introuvable.')
    return retour('/bilan',info=f'Recommandation adoptée : leçon {numero}, appliquée dès la prochaine mission. Vous pouvez la retirer dans Leçons.')


@router.get('/bilan/{semaine}/parcours')
def parcours_bilan(request:Request,semaine:str,etape:str='semaine'):
    """Le rapport du lundi, étape par étape : chiffres, graphiques, puis vos décisions."""
    lundi=_lundi(semaine);rapport=bilans.lire(lundi) if lundi else None
    if not rapport:return retour('/bilan',erreur='Rapport introuvable.')
    noms=[e[0] for e in bilans.ETAPES]
    if etape not in [*noms,'fin']:etape='semaine'
    bilans.marquer_vu(lundi)
    rang=noms.index(etape) if etape in noms else len(noms)
    return rendre(request,'parcours.html','/bilan',rapport=rapport,p=bilans.parcours(bilans.lire(lundi)),etape=etape,rang=rang,noms=noms,semaine=semaine)


@router.post('/bilan/{semaine}/decisions',dependencies=[Depends(garde)])
async def decisions_bilan(request:Request,semaine:str):
    valeurs=await champs(request);lundi=_lundi(semaine)
    try:rangs=[int(v) for v in valeurs.get('rang',[])]
    except ValueError:return retour(f'/bilan/{semaine}/parcours?etape=decisions',erreur='Choix invalide.')
    try:numeros=bilans.adopter_plusieurs(lundi,rangs,portal.lessons_db()) if lundi else []
    except ValueError as exc:return retour(f'/bilan/{semaine}/parcours?etape=decisions',erreur=str(exc))
    return retour(f'/bilan/{semaine}/parcours?etape=fin',info=(f'{len(numeros)} recommandation(s) adoptée(s) : elles s’appliquent dès la prochaine mission.' if numeros else 'Aucune recommandation adoptée cette semaine.'))


@router.get('/bilan/{semaine}.pdf',dependencies=[Depends(garde_lecture)])
def pdf_bilan(semaine:str):
    lundi=_lundi(semaine);rapport=bilans.lire(lundi) if lundi else None
    if not rapport:raise HTTPException(404,'Bilan introuvable.')
    fichier=bilans.chemin(lundi).with_suffix('.pdf')
    if not fichier.is_file():
        try:pdf.imprimer(pdf._html(bilans.markdown(rapport),'L’Atelier',0),fichier);pdf.controler(fichier);os.chmod(fichier,0o600)
        except ValueError as exc:fichier.unlink(missing_ok=True);raise HTTPException(503,str(exc))
    return FileResponse(fichier,media_type='application/pdf',filename='bilan-'+semaine+'.pdf',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


def _couts():
    from coordination import couts
    try:return couts.resume()
    except Exception:return None


def _sante(request):
    """Santé du dépôt du site (cache de 10 minutes, « Actualiser » le relit) et visites GA4."""
    from coordination import sante_site
    try:depot=sante_site.depot(rafraichir=request.query_params.get('rafraichir')=='1')
    except Exception as exc:depot={'erreurs':[type(exc).__name__+' : '+str(exc)[:160]],'github':None,'local':None}
    try:visites=sante_site.analytics()
    except Exception:visites={'branche':False,'donnees':False}
    return depot,visites


@router.get('/statistiques')
def statistiques(request:Request):
    """Comme la page de noctua, pour le site : Search Console, opportunités, effet des pages publiées, coût de l'agence."""
    stats=None;g={}
    try:
        from coordination import accueil_seo
        if accueil_seo.cerveau.BASE.is_file():stats=accueil_seo.statistiques()
    except Exception:stats=None
    if stats and stats['search_console']['branchee']:
        series=stats['search_console']['series']
        g={'impressions':graphiques.colonnes_par_jour(series,'impressions','impressions'),'clics':graphiques.colonnes_par_jour(series,'clics','clics'),
           'courbe':graphiques.courbe([(p['jour'],p['impressions']) for p in series],'impressions')}
        ligne=lambda nom,r:{'nom':nom,'valeur':r['impressions'],'clics':r['clics'],'position':graphiques.nombre(r['position'],1)}
        cols=(('clics','Clics'),('position','Position'))
        g['requetes']=graphiques.barres_classees([ligne(r['requete'],r) for r in stats['requetes']],'Impressions par recherche','impressions',10,cols,'Recherche')
        g['pages']=graphiques.barres_classees([ligne(r['route'],r) for r in stats['pages']],'Impressions par page','impressions',10,cols,'Page')
        mq=stats.get('marque') or {}
        g['marque']=graphiques.barre_segmentee([{'nom':'Recherches du nom « La Belle Table »','valeur':mq.get('marque',0)},{'nom':'Autres recherches','valeur':mq.get('hors_marque',0)}],'Impressions par type de recherche','impressions')
    if stats:
        ag=stats['agence'];noms={'analyse':'Analyse','veille':'Veille','planning':'Planning','rebrief':'Brief revu','redaction':'Rédaction','relecture':'Relecture'}
        g['cout']=graphiques.barre_segmentee([{'nom':noms.get(e['nom'],e['nom']),'valeur':e['tokens']} for e in ag['par_etape']],'Tokens par étape','tokens')
        g['cout_pages']=graphiques.barres_classees([{'nom':s['titre'],'valeur':s['tokens'],'statut':s['libelle'],'corrections':s['corrections']+s['reprises']} for s in ag['par_page']],
                                                   'Tokens par page','tokens',10,(('corrections','Reprises'),),'Page')
    depot,visites=_sante(request)
    return rendre(request,'statistiques.html','/statistiques',couts=_couts(),depot=depot,visites=visites,stats=stats,g=g)


@router.get('/coulisses/statistiques')
def statistiques_missions(request:Request):
    """Coulisses : ce que coûte et ce que donne chaque mission."""
    data,erreur=instantane();liste=tableau.fiches(tous(data));mesurees=[f for f in liste if f['tokens']]
    politique=plafonds()
    return rendre(request,'statistiques_missions.html','/coulisses',etat_erreur=erreur,data=data,liste=liste,lignes=liste,kpi=tableau.indicateurs(liste),politique=politique,
                  total_tokens=sum(f['tokens'] for f in mesurees),total_lancements=sum(f['lancements'] or 0 for f in mesurees),total_duree=sum(f['duree_s'] or 0 for f in mesurees),total_corrections=sum(f['corrections'] for f in liste),nb_mesurees=len(mesurees))


@router.get('/lecons')
def page_lecons(request:Request):
    db=portal.lessons_db();lessons.start_suggestions(db)
    proposees=lessons.listing(db,'proposed')
    return rendre(request,'lecons.html','/lecons',proposees=proposees,actives=lessons.listing(db,'approved'),roles=ROLES_SAISIE,tous_roles=lessons.ROLES,en_attente=any(l['suggestion']=='pending' for l in proposees))


def champs_lecon(valeurs):
    return un(valeurs,'regle'),[r for r in valeurs.get('roles',[]) if r in lessons.ROLES],un(valeurs,'contexte','all')


def action_lecon(action):
    if portal.manager().maintenance():return retour('/lecons',erreur='Le laboratoire est en maintenance.')
    try:return retour('/lecons',info=action())
    except lessons.LessonError as exc:return retour('/lecons',erreur=str(exc))


def verifier_portee(contexte):
    if contexte!='all' and contexte not in portal.manager().config()['contexts']:raise lessons.LessonError('Activité inconnue.')


@router.post('/lecons',dependencies=[Depends(garde)])
async def creer_lecon(request:Request):
    valeurs=await champs(request);regle,roles,contexte=champs_lecon(valeurs)
    def faire():
        verifier_portee(contexte);lessons.add_manual(portal.lessons_db(),un(valeurs,'erreur')[:1000],regle,roles,contexte);return 'Leçon enregistrée : elle s’applique dès la prochaine étape de mission.'
    return action_lecon(faire)


@router.post('/lecons/{lid}/valider',dependencies=[Depends(garde)])
async def valider_lecon(lid:int,request:Request):
    valeurs=await champs(request);regle,roles,contexte=champs_lecon(valeurs)
    def faire():
        verifier_portee(contexte);lessons.approve(portal.lessons_db(),lid,regle,roles,contexte);return 'Leçon validée : elle s’applique dès la prochaine étape de mission.'
    return action_lecon(faire)


@router.post('/lecons/{lid}/refuser',dependencies=[Depends(garde)])
async def refuser_lecon(lid:int,request:Request):
    valeurs=await champs(request)
    return action_lecon(lambda:(lessons.reject(portal.lessons_db(),lid,un(valeurs,'commentaire')[:600]),'Leçon refusée.')[1])


@router.post('/lecons/{lid}/retirer',dependencies=[Depends(garde)])
def retirer_lecon(lid:int):
    return action_lecon(lambda:(lessons.retire(portal.lessons_db(),lid),'Leçon retirée.')[1])


def page_demande(request,request_id,valeurs,erreurs=None,type='mission'):
    """Une seule page pour demander : question rapide à Nina (par défaut) ou travail confié à l'équipe (mission)."""
    echanges=[]
    if type=='question':
        from coordination import nina
        nina.reprendre_interrompues();echanges=nina.echanges()
    return rendre(request,'demande.html','/demande',request_id=request_id,valeurs=valeurs,erreurs=erreurs,type=type,
                  echanges=echanges,en_cours=any(e['statut']=='en_cours' for e in echanges))


@router.get('/demande')
def demande(request:Request,type:str='question'):return page_demande(request,str(uuid4()),{},type='mission' if type=='mission' else 'question')


@router.get('/brief')
def ancien_brief():return RedirectResponse('/demande',status_code=307)


def deposer_pieces(rid,texte,contexte,pieces,cfg,creer):
    """Demande avec fichiers : un dossier, ses apports contrôlés, puis le lancement habituel. Rejouable sans doublon."""
    from coordination import assistant as a,context_inputs as ctx,workspaces as w
    m=portal.manager();dossier=UUID(rid)
    recus=m.PRIVATE/'ui-submissions';recus.mkdir(mode=0o700,parents=True,exist_ok=True);recu=recus/(rid+'-dossier.json')
    if recu.is_file():cid=json.loads(recu.read_text())['dossier']
    else:
        titre=' '.join(texte.split())[:120]
        cid=a.create(contexte,cfg,'mission',titre)['id'];recu.write_text(json.dumps({'dossier':cid}));recu.chmod(0o600)
    espace=a.detail(cid,cfg)['workspace']
    if espace['status']=='draft' and not espace['brief']['objective']:
        # Le cadrage déduira le résultat et le périmètre : la demande reste libre.
        w.edit(cid,espace['revision'],{'objective':texte,'deliverable':'À déduire de la demande au cadrage.','scope':'À déduire de la demande au cadrage.','constraints':''},cfg)
    for rang,(nom,contenu) in enumerate(pieces):
        ctx.add(cid,a.detail(cid,cfg)['workspace']['revision'],str(uuid5(dossier,str(rang)+':'+nom)),nom,contenu,cfg,True)
    return w.launch(cid,a.detail(cid,cfg)['workspace']['revision'],cfg,creer,recus)['workspace']['mission']


@router.post('/demande',dependencies=[Depends(garde)])
async def deposer(request:Request):
    """Une demande libre : le cadrage en déduit le travail, l'activité et l'équipe, et pose ses questions si besoin."""
    from coordination import context_inputs as ctx
    formulaire=await request.form(max_files=LIMITE_PIECES+1,max_fields=8)
    texte=str(formulaire.get('description') or '').strip();contexte=str(formulaire.get('contexte') or '')
    memoire={'description':texte,'contexte':contexte};rid=str(formulaire.get('request_id') or uuid4())
    pieces=[]
    for f in formulaire.getlist('pieces'):
        if isinstance(f,str) or not f.filename:continue
        contenu=await f.read(ctx.MAX_FILE+1)
        if len(contenu)>ctx.MAX_FILE:return page_demande(request,rid,memoire,f'{f.filename} dépasse 8 Mio.')
        pieces.append((f.filename,contenu))
    probleme=None
    if len(texte)<15:probleme='Décrivez ce que vous voulez en une phrase ou plus (15 caractères au moins).'
    elif pieces:
        cfg=portal.manager().config();activites=[k for k,v in cfg['contexts'].items() if v.get('enabled',True)]
        if not contexte and len(activites)==1:contexte=activites[0]
        if not contexte:probleme='Pour joindre des fichiers, choisissez l’activité : les pièces restent rangées dans son dossier.'
        elif contexte not in activites:probleme='Cette activité n’est pas disponible.'
        elif formulaire.get('non_confidentiel')!='oui':probleme='Confirmez que ces fichiers sont non confidentiels et autorisés.'
        elif len(pieces)>LIMITE_PIECES:probleme=f'{LIMITE_PIECES} fichiers au plus par demande.'
        elif len(texte)>1200:probleme='Avec des fichiers joints, la demande est limitée à 1 200 caractères.'
    if probleme:return page_demande(request,rid,memoire,probleme)
    try:
        if pieces:
            resultat=await run_in_threadpool(deposer_pieces,rid,texte,contexte,pieces,cfg,lambda valeurs:portal.create(portal.Submission(**valeurs)))
        else:
            resultat=portal.create(portal.Submission(request_id=rid,description=texte,context=contexte or None))
    except HTTPException as exc:return page_demande(request,rid,memoire,str(exc.detail))
    except (ValueError,OSError) as exc:return page_demande(request,rid,memoire,str(exc) or 'Le dépôt n’est pas confirmé. Vérifiez la liste des missions avant de réessayer.')
    return retour('/missions/'+resultat['id'],info=resultat.get('message') or 'Demande reçue. Le cadrage démarrera automatiquement.')


@router.get('/recherche')
def recherche(request:Request,q:str=''):
    m=portal.manager();data,erreur=instantane();liste=tableau.fiches(tous(data));mots=[w for w in m.normalized(q).split() if w];resultats=[]
    if mots and len(q.strip())>=2:
        for f in liste:
            cible=m.normalized(f['title']+' '+f['identifier'])
            if all(w in cible for w in mots):resultats.append({'genre':'mission','fiche':f,'apercu':tableau.apercu(f['job'])})
        for statut in ('approved','proposed'):
            for l in lessons.listing(portal.lessons_db(),statut):
                if all(w in m.normalized((l['rule'] or '')+' '+l['error']) for w in mots):resultats.append({'genre':'lecon','lecon':l})
    return rendre(request,'recherche.html','/recherche',etat_erreur=erreur,data=data,liste=liste,q=q,resultats=resultats,trop_court=bool(q.strip()) and len(q.strip())<2,cherche=bool(mots))


@router.get('/bibliotheque')
def bibliotheque(request:Request,contexte:str=''):
    from coordination import context_inputs,library
    data,erreur=instantane();cfg=portal.manager().config()
    disponibles=data.get('contexts') or [{'id':k,'name':v['name']} for k,v in cfg['contexts'].items() if v.get('enabled',True)]
    choisi=contexte if any(c['id']==contexte for c in disponibles) else (disponibles[0]['id'] if disponibles else '')
    rayons=[];probleme=None
    if choisi:
        try:
            documents=library.data(choisi,cfg)['documents']
            for titre,origine,aide in [('Reçu de vous','dossier','Pièces apportées dans vos dossiers.'),('Rendu par les agents','mission','Cadrages, livrables et contrôles.'),('Mémoire','catalogue','Catalogue autorisé de cette activité. Il ne se remplit pas seul.')]:
                rayons.append({'titre':titre,'aide':aide,'documents':[d for d in documents if d.get('origin')==origine]})
        except (context_inputs.InputError,OSError,ValueError) as exc:probleme=str(exc)
    return rendre(request,'bibliotheque.html','/reglages',etat_erreur=erreur,data=data,rayons=rayons,choisi=choisi,disponibles=disponibles,probleme=probleme)


@router.get('/historique')
def historique(request:Request):
    data,erreur=instantane();liste=tableau.fiches(tous(data))
    return rendre(request,'historique.html','/reglages',etat_erreur=erreur,data=data,liste=liste,lignes=liste)


@router.get('/reglages')
def reglages(request:Request):
    from coordination import google_seo
    data,erreur=instantane()
    try:google=google_seo.etat()
    except (OSError,ValueError) as exc:google={'configure':False,'derniere_erreur':str(exc)[:200]}
    historique=[m for m in tous(data) if m['status'] in CLOS]
    from coordination import cerveau,corbeille
    return rendre(request,'reglages.html','/reglages',etat_erreur=erreur,data=data,google=google,nb_historique=len(historique),nb_corbeille=corbeille.nombre() if cerveau.BASE.is_file() else 0)


@router.post('/quota/actualiser',dependencies=[Depends(garde)])
async def quota_actualiser(request:Request):
    valeurs=await champs(request);cible=un(valeurs,'retour','/')
    if not cible.startswith('/') or cible.startswith('//'):cible='/'
    etat=await run_in_threadpool(quota_codex.actualiser)
    return retour(cible,erreur='Limites Codex non relues : '+etat['erreur'] if etat.get('erreur') else None)


# Dépôt 3D : page à part, sans la navigation de l'Atelier (le labo l'ouvre sur iPhone ou iPad, derrière Cloudflare Access ;
# un compte du labo ne voit qu'elle, voir acces.py). Les vidéos arrivent par morceaux de 8 Mo, contrôlées sur le Mac.
@router.get('/depot3d')
def depot3d_page(request:Request,depot:str=''):
    from coordination import depot3d,site_pilotage
    origine=hote(request);token=session(request)
    try:plateaux=[{'id':p['id'],'nom':p['nom']} for p in site_pilotage.produits()]
    except Exception:plateaux=[]
    courant=None
    if depot:
        try:courant=depot3d.resume(depot3d.lire(depot))
        except (OSError,ValueError):courant=None
    from coordination import chaine3d
    try:en_3d={d.name for d in chaine3d.MODELES.iterdir() if (d/'version.json').is_file()}
    except OSError:en_3d=set()
    response=templates.TemplateResponse(request,'depot3d.html',{'plateaux':plateaux,'depots':depot3d.lister(),'courant':courant,
        'tours':depot3d.TOURS,'morceau':depot3d.MORCEAU,'longueurs':json.dumps(depot3d.longueurs_connues()),'en_3d':en_3d,
        'duree_min':depot3d.DUREE_MIN,'duree_max':depot3d.DUREE_MAX,'cote_min':depot3d.COTE_MIN})
    response.set_cookie(COOKIE,token,max_age=28800,httponly=True,samesite='strict',path='/',secure=origine.startswith('https://'))
    response.headers.update(ENTETES)
    # aperçu de la vidéo choisie, lue localement sur le téléphone (blob:), avant tout envoi
    response.headers['Content-Security-Policy']=ENTETES['Content-Security-Policy'].replace("default-src 'self';","default-src 'self'; media-src 'self' blob:;")
    return response


@router.post('/depot3d/nouveau',dependencies=[Depends(garde)])
async def depot3d_nouveau(request:Request):
    from coordination import depot3d,site_pilotage
    valeurs=await champs(request);pid=un(valeurs,'plateau')
    plateaux={p['id']:p['nom'] for p in await run_in_threadpool(site_pilotage.produits)}
    if pid not in plateaux:return JSONResponse({'erreur':'Choisissez un plateau de la liste.'},400,headers=ENTETES)
    try:longueur=depot3d.longueur_cm(un(valeurs,'longueur'))
    except ValueError as exc:return JSONResponse({'erreur':str(exc)},400,headers=ENTETES)
    depot=await run_in_threadpool(depot3d.creer,pid,plateaux[pid],getattr(request.state,'utilisateur',None) or 'Mac',longueur)
    return JSONResponse(depot3d.resume(depot),headers=ENTETES)


@router.put('/depot3d/{did}/{tour}',dependencies=[Depends(garde)])
async def depot3d_morceau(request:Request,did:str,tour:str,decalage:int,taille:int,nom:str):
    from coordination import depot3d
    if int(request.headers.get('content-length') or 0)>depot3d.MORCEAU:return JSONResponse({'erreur':'Morceau trop gros.'},413,headers=ENTETES)
    octets=bytearray()
    async for bloc in request.stream():
        octets+=bloc
        if len(octets)>depot3d.MORCEAU:return JSONResponse({'erreur':'Morceau trop gros.'},413,headers=ENTETES)
    try:depot=await run_in_threadpool(depot3d.recevoir,did,tour,decalage,bytes(octets),taille,nom)
    except depot3d.Decalage as exc:return JSONResponse({'erreur':str(exc),'recu':exc.recu},409,headers=ENTETES)
    except (OSError,ValueError) as exc:return JSONResponse({'erreur':str(exc)[:300]},400,headers=ENTETES)
    return JSONResponse(depot3d.resume(depot),headers=ENTETES)


@router.get('/depot3d/{did}',dependencies=[Depends(garde_lecture)])
def depot3d_etat(did:str):
    from coordination import depot3d
    try:return JSONResponse(depot3d.resume(depot3d.lire(did)),headers=ENTETES)
    except (OSError,ValueError):return JSONResponse({'erreur':'Dépôt inconnu.'},404,headers=ENTETES)


# Plateaux en 3D : chaîne automatique (chaine3d.py) et validation par l'utilisateur ; rien ne part vers le site d'ici.
@router.get('/images-erp')
def images_erp_page(request:Request):
    from coordination import images_erp
    return rendre(request,'images_erp.html','/images-erp',v=images_erp.vue())


@router.get('/images-erp/image/{image_id}',dependencies=[Depends(garde_lecture)])
def images_erp_fichier(image_id:int):
    from coordination import images_erp
    try:chemin=images_erp.fichier(image_id)
    except (OSError,ValueError):raise HTTPException(404)
    return FileResponse(chemin,media_type='image/webp',headers={'Cache-Control':'max-age=86400','X-Content-Type-Options':'nosniff'})


@router.post('/api/images-erp')
async def images_erp_hook(request:Request):
    """Appel de l'ERP (contrat : docs/IMAGES_ERP.md) : jeton partagé, pas de session ; l'image est générée à côté."""
    import hmac
    from coordination import images_erp
    cfg=images_erp.config();secret=cfg.get('IMAGES_HOOK_SECRET','')
    fourni=request.headers.get('authorization','').removeprefix('Bearer ').strip()
    if not secret or not hmac.compare_digest(fourni.encode(),secret.encode()):
        return JSONResponse({'erreur':'Jeton absent ou invalide (en-tête Authorization: Bearer …).'},401,headers=ENTETES)
    corps=await request.body()
    if len(corps)>16_000:return JSONResponse({'erreur':'Corps trop long.'},413,headers=ENTETES)
    try:donnees=json.loads(corps or b'null')
    except ValueError:return JSONResponse({'erreur':'Corps JSON illisible.'},400,headers=ENTETES)
    try:r=await run_in_threadpool(images_erp.recevoir,donnees,cfg)
    except ValueError as exc:return JSONResponse({'erreur':str(exc)},400,headers=ENTETES)
    return JSONResponse(r,202 if r['statut']=='en_cours' else 200,headers=ENTETES)


@router.post('/images-erp/passage',dependencies=[Depends(garde)])
def images_erp_passage():
    from coordination import images_erp
    images_erp.lancer_en_arriere_plan('rattrapage')
    return retour('/images-erp',info='Rattrapage lancé : l’ERP est lu une fois, les images manquantes arrivent dans quelques minutes.')


@router.post('/images-erp/{source}/{erp_id}/{action}',dependencies=[Depends(garde)])
def images_erp_action(source:str,erp_id:int,action:str):
    from coordination import images_erp
    try:
        if action=='regenerer':images_erp.regenerer(source,erp_id);info='Image redemandée : elle sera refaite au prochain passage.'
        elif action=='ignorer':images_erp.ignorer(source,erp_id,True);info='Article ignoré : aucune image ne sera générée.'
        elif action=='reprendre':images_erp.ignorer(source,erp_id,False);info='Article repris.'
        else:raise HTTPException(404)
    except ValueError as exc:return retour('/images-erp',erreur=str(exc))
    return retour('/images-erp',info=info)


@router.get('/site/3d')
def site_3d(request:Request):
    from coordination import chaine3d
    return rendre(request,'site_3d.html','/site',depots=chaine3d.vue())


@router.get('/site/3d/direct',dependencies=[Depends(garde_lecture)])
def site_3d_direct():
    from coordination import chaine3d
    return JSONResponse(chaine3d.direct(),headers=ENTETES)


@router.get('/site/3d/{did}/photo/{rang}',dependencies=[Depends(garde_lecture)])
def site_3d_vignette(did:str,rang:int,taille:str='petite'):
    from coordination import chaine3d
    try:chemin=chaine3d.vignette(did,rang,taille)
    except (OSError,ValueError,subprocess.SubprocessError):raise HTTPException(404)
    return FileResponse(chemin,media_type='image/jpeg',headers={'Cache-Control':'max-age=3600','X-Content-Type-Options':'nosniff'})


@router.get('/site/3d/{did}/{nom}',dependencies=[Depends(garde_lecture)])
def site_3d_fichier(did:str,nom:str,telecharger:bool=False,ar:bool=False):
    from coordination import chaine3d
    try:chemin=chaine3d.fichier(did,nom)
    except (OSError,ValueError):raise HTTPException(404)
    types={'.png':'image/png','.glb':'model/gltf-binary','.usdz':'model/vnd.usdz+zip'}
    entetes={'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'}
    if (telecharger or chemin.suffix!='.png') and not ar:  # modèles en pièce jointe (sauf ?ar=1 : AR Quick Look de l'iPhone) ; rendus affichés sauf demande
        plateau=did.split('_',1)[-1]  # ex. le-duo-charcuteries-fromages.usdz, le-duo-charcuteries-fromages-yacht-dessus.png
        entetes['Content-Disposition']=f'attachment; filename="{plateau}{chemin.suffix if nom.startswith("plateau.") else "-"+nom}"'
    return FileResponse(chemin,media_type=types[chemin.suffix],headers=entetes)


@router.post('/site/3d/{did}/{action}',dependencies=[Depends(garde)])
async def site_3d_action(request:Request,did:str,action:str):
    from coordination import chaine3d
    par=getattr(request.state,'utilisateur',None) or 'Mac'
    if action=='angle':  # visionneuse : appel en arrière-plan, réponse JSON
        valeurs=await champs(request)
        try:etat=await run_in_threadpool(chaine3d.demander_angle,did,un(valeurs,'ambiance'),un(valeurs,'angle'))
        except (OSError,ValueError) as exc:return JSONResponse({'erreur':str(exc)[:300]},400,headers=ENTETES)
        return JSONResponse({'etat':etat},headers=ENTETES)
    try:
        if action=='valider':
            await run_in_threadpool(chaine3d.valider,did,par);info='Validé : modèle et rendus rangés dans Scans 3D/modeles/.'
        elif action=='refuser':
            await run_in_threadpool(chaine3d.refuser,did,un(await champs(request),'motif'),par);info='Refusé : le labo voit le motif sur le Dépôt 3D.'
        elif action=='relancer':
            await run_in_threadpool(chaine3d.demarrer,did);info='Calcul lancé : une dizaine de minutes, la page se met à jour seule.'
        else:raise HTTPException(404)
    except (OSError,ValueError) as exc:return retour('/site/3d',erreur=str(exc)[:300])
    return retour('/site/3d',info=info)
