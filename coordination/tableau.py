"""Chiffres et vues du front, calculés uniquement depuis les dossiers de mission réels. Lecture seule, aucun modèle."""
from datetime import date,datetime,timedelta,timezone
from html import escape
import json
import re
from zoneinfo import ZoneInfo

from markupsafe import Markup

from coordination import graphiques,portal,visuels

PARIS=ZoneInfo('Europe/Paris')
ETAPES={'CMO':'Cadrage','WRITER':'Rédaction','RESEARCH':'Recherche','QA':'Contrôle','WRITER_REVISION':'Correction','QA_RECHECK':'Recontrôle'}
JOUR_LONG=['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche']


def quand(value):
    if not value:return None
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(PARIS)


def nom_etape(cle):
    if cle.startswith('WRITER_REPRISE'):return 'Reprise'
    if cle.startswith('QA_REPRISE'):return 'Recontrôle'
    return 'Cadrage' if cle.startswith('CMO') else ETAPES.get(cle,cle.replace('_',' ').capitalize())


def statut_etape(status):
    # Le superviseur écrit RUNNING pendant un run, Paperclip succeeded ou failed à la fin.
    return {'succeeded':'terminé','running':'en_cours','queued':'à_faire','failed':'échec','cancelled':'échec','timed_out':'échec'}.get(str(status or '').lower(),'à_faire')


def lire_job(iid):
    try:return portal.job_for(iid) or {}
    except (OSError,ValueError):return {}


def texte_propre(texte):
    """Texte brut d'un document Markdown, pour les vignettes."""
    lignes=[re.sub(r'[*_`#>|]+',' ',l).strip() for l in texte.splitlines() if l.strip() and not re.fullmatch(r'[\s|:-]+',l)]
    return re.sub(r'\s+',' ',' '.join(lignes)).strip()


def apercu(job):
    """Vignette : le document le plus avancé de la mission, jamais inventé."""
    if not job:return None
    for nom,genre in [('livrable.md','Livrable'),('cadrage.md','Cadrage')]:
        try:value=portal.artifact(job,nom)
        except (OSError,ValueError,KeyError):value=None
        if value:
            lignes=value['text'].splitlines()
            entete=next((l for l in lignes if l.startswith('#')),None)
            corps='\n'.join(l for l in lignes if l is not entete)
            images=visuels.affichables(job,portal.manager().work(job)) if job.get('visuels') and genre=='Livrable' else []
            return {'genre':genre,'titre':entete.lstrip('# ').strip()[:90] if entete else genre,'texte':texte_propre(corps)[:420],'image':images[0]['nom'] if images else None}
    return None


def fiche(row):
    job=lire_job(row['id']);usage=job.get('usage_summary') or {};etapes=[]
    for cle,step in job.get('steps',{}).items():
        etapes.append({'cle':cle,'nom':nom_etape(cle),'role':step.get('assigned_role'),'metier':step.get('metier'),'statut':statut_etape(step.get('status')),'debut':quand(step.get('startedAt')),'fin':quand(step.get('finishedAt')),'identifiant':step.get('identifier')})
    etapes.sort(key=lambda e:(e['debut'] or datetime.max.replace(tzinfo=timezone.utc)))
    dates=[e['fin'] or e['debut'] for e in etapes if e['fin'] or e['debut']]
    fin=max(dates) if dates else quand(row.get('updated_at'))
    entrees,cache=usage.get('input_tokens_known'),usage.get('cached_input_tokens_known')
    return {**row,'job':job,'type':(job.get('capability_selection') or {}).get('id'),'etapes':etapes,'fin':fin,'date':fin.strftime('%d/%m') if fin else '—',
            'tokens':usage.get('reported_tokens_known'),'sortie':usage.get('output_tokens_known'),'lancements':usage.get('agent_runs_or_reservations'),'duree_s':usage.get('agent_duration_seconds_known'),
            'cache':round(100*cache/entrees,1) if entrees and cache is not None else None,'mesure_complete':usage.get('usage_complete'),'stades':usage.get('stages') or [],
            'corrections':sum(e['cle'].startswith('WRITER_') for e in etapes),'reprises':job.get('reprises',[]),'base_tokens':(job.get('usage_base') or {}).get('tokens',0),'base_runs':(job.get('usage_base') or {}).get('runs',0)}


def fiches(rows):
    return sorted((fiche(r) for r in rows),key=lambda f:f['fin'] or datetime.min.replace(tzinfo=timezone.utc),reverse=True)


def bilan(liste,maintenant,lecons_retenues):
    lundi=(maintenant-timedelta(days=maintenant.weekday()+7)).date();fin=lundi+timedelta(days=7)
    dans=lambda d:d is not None and lundi<=d.date()<fin
    semaine=[f for f in liste if dans(f['fin'])]
    if not semaine:return None
    etapes=sum(dans(e['fin']) for f in liste for e in f['etapes'])
    echecs=sum(dans(e['fin']) and e['statut']=='échec' for f in liste for e in f['etapes'])
    meilleure=next((f for f in semaine if f['status']=='APPROVED'),None)
    return {'lundi':lundi,'dimanche':fin-timedelta(days=1),'validees':sum(f['status']=='APPROVED' for f in semaine),'tokens':sum(f['tokens'] or 0 for f in semaine),'etapes':etapes,'echecs':echecs,'lecons':lecons_retenues,'corrections':sum(f['corrections'] for f in semaine),'meilleure':meilleure}


def indicateurs(liste):
    mesurees=[f for f in liste if f['tokens']]
    finis=[f for f in liste if f['status'] in {'APPROVED','CLOSED','TECHNICAL_RECIPE_COMPLETE'}]
    jours=[(f['fin'].date()) for f in finis if f['fin']]
    courbe=[]
    if jours:
        premier=min(jours);total=(date.today()-premier).days
        courbe=[(premier+timedelta(days=i),sum(j<=premier+timedelta(days=i) for j in jours)) for i in range(total+1)]
    return {'terminees':len(finis),'courbe':graphiques.courbe_abonnes(courbe),'tokens_moyens':round(sum(f['tokens'] for f in mesurees)/len(mesurees)) if mesurees else None,
            'minutes_moyennes':sum(f['duree_s'] or 0 for f in mesurees)/len(mesurees)/60 if mesurees else None,'sans_correction':round(100*sum(not f['corrections'] for f in mesurees)/len(mesurees)) if mesurees else None,'mesurees':len(mesurees)}


def graphiques_accueil(liste):
    points=[{'date':f['date'],'type':f['type'],'tokens':f['tokens'],'minutes':round((f['duree_s'] or 0)/60,1)} for f in reversed(liste) if f['tokens']]
    types={}
    for f in liste:
        if f['tokens'] and f['type']:types.setdefault(f['type'],[]).append(f['tokens'])
    formats=[{'format':t,'valeur':round(sum(v)/len(v)),'posts':len(v)} for t,v in types.items()]
    return {'tokens':graphiques.colonnes_par_post(points,'tokens','tokens'),'minutes':graphiques.colonnes_par_post(points,'minutes','min'),'formats':graphiques.barres_par_format(formats),'legende':graphiques.legende_formats({p['type'] for p in points if p['type']}),'points':len(points)}


def etapes_regroupees(etapes):
    """Une pastille par étape : les reprises successives d'une même étape comptent pour une."""
    out=[]
    for e in etapes:
        if out and out[-1]['nom']==e['nom']:
            out[-1].update(statut=e['statut'],nombre=out[-1]['nombre']+1)
        else:out.append({'nom':e['nom'],'statut':e['statut'],'nombre':1,'titre':e['identifiant'] or ''})
    return out


def semaine(liste,lundi):
    """Une carte par mission et par jour travaillé, avec ses étapes de la journée."""
    jours=[{'date':lundi+timedelta(days=i),'elements':[]} for i in range(7)]
    index={j['date']:j for j in jours}
    for f in liste:
        par_jour={}
        for e in f['etapes']:
            moment=e['debut'] or e['fin']
            if moment and moment.date() in index:par_jour.setdefault(moment.date(),[]).append(e)
        if f['fin'] and f['fin'].date() in index:par_jour.setdefault(f['fin'].date(),[])
        for jour,etapes in par_jour.items():
            moments=[m for e in etapes for m in (e['debut'],e['fin']) if m]
            index[jour]['elements'].append({'fiche':f,'debut':min(moments) if moments else f['fin'],'fin':max(moments) if moments else f['fin'],'etapes':etapes_regroupees(etapes),'dernier_jour':bool(f['fin'] and f['fin'].date()==jour)})
    for j in jours:j['elements'].sort(key=lambda x:x['debut'])
    return jours


def semaine_active(liste,aujourdhui):
    """Cette semaine si elle contient du travail ; sinon la dernière semaine où il y en a eu."""
    lundi=aujourdhui-timedelta(days=aujourdhui.weekday())
    dates=[d for f in liste for d in [f['fin'],*[e['debut'] for e in f['etapes']]] if d]
    if not dates or any(lundi<=d.date()<lundi+timedelta(days=7) for d in dates):return lundi
    dernier=max(dates).date()
    return dernier-timedelta(days=dernier.weekday())


def chaines(liste,limite=8):
    out=[]
    for f in liste[:limite]:
        etapes=etapes_regroupees(f['etapes'])
        decision={'AWAITING_LAUNCH':'à_valider','AWAITING_RESULT':'à_valider','AWAITING_INFORMATION':'à_valider','APPROVED':'validé','PLAN_REJECTED':'refusé','RESULT_REJECTED':'refusé'}.get(f['status'])
        if decision:etapes.append({'nom':'Vous','statut':decision,'titre':f['label'],'nombre':1})
        if f['status'] in {'STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW','REVIEW_REQUIRED'}:etapes.append({'nom':'Arrêtée','statut':'échec','titre':f['label'],'nombre':1})
        elif decision:etapes[-1]['nombre']=1
        out.append({'fiche':f,'etapes':etapes,'erreur':any(e['statut']=='échec' for e in etapes) or f['status'] in {'REVIEW_REQUIRED','STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW'}})
    return out


def role_compte(e):
    """Le rôle auquel une étape est comptée : un agent métier a ses propres chiffres, distincts de Rédaction."""
    if e.get('metier'):return 'metier:'+e['metier']
    return e['role'] or ('CMO' if e['cle'].startswith('CMO') else 'QA' if e['cle'].startswith('QA') else 'WRITER')


def jetons_par_role(liste):
    limite=datetime.now(timezone.utc)-timedelta(days=30);parts={};traitees={};echecs={}
    for f in liste:
        for e in f['etapes']:
            role=role_compte(e)
            if e['fin'] and e['fin']>=limite:
                traitees[role]=traitees.get(role,0)+1;echecs[role]=echecs.get(role,0)+(e['statut']=='échec')
        if f['fin'] and f['fin']>=limite:
            for s in f['stades']:
                cle=s.get('stage','')
                role=next((role_compte(e) for e in f['etapes'] if e['cle']==cle and e['role']),None) or ('CMO' if cle.startswith('CMO') else 'QA' if cle.startswith('QA') else 'WRITER')
                parts[role]=parts.get(role,0)+(s.get('input_tokens') or 0)+(s.get('output_tokens') or 0)
    total=sum(parts.values()) or 1
    return {r:round(100*v/total) for r,v in parts.items()},traitees,echecs


def duree(secondes):
    if secondes is None:return '—'
    minutes=int(secondes//60)
    return f'{minutes} min {int(secondes%60):02d} s' if minutes else f'{int(secondes)} s'


TABLE=re.compile(r'^\s*\|.*\|\s*$')


def enrichir(ligne):
    ligne=escape(ligne,quote=False)
    ligne=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',ligne)
    ligne=re.sub(r'`([^`]+)`',r'<code>\1</code>',ligne)
    # Seuls les liens web deviennent cliquables ; ils s'ouvrent hors de l'interface.
    return re.sub(r'\[([^\]]+)\]\((https?://[^\s)"<>]+)\)',r'<a href="\2" target="_blank" rel="noopener noreferrer" hx-boost="false">\1</a>',ligne)


def markdown(texte):
    """Rendu lisible et sûr : tout est échappé, seuls titres, listes, tableaux et gras sont reconstruits."""
    sortie=[];lignes=texte.splitlines();i=0
    while i<len(lignes):
        ligne=lignes[i]
        if TABLE.match(ligne):
            bloc=[]
            while i<len(lignes) and TABLE.match(lignes[i]):bloc.append(lignes[i]);i+=1
            # « \| » est une barre écrite dans une cellule (un title « Page | Marque »), pas une séparation de colonnes.
            rangs=[[c.strip().replace('\x00','|') for c in l.replace('\\|','\x00').strip().strip('|').split('|')] for l in bloc if not re.fullmatch(r'[\s|:-]+',l)]
            sortie.append('<div class="doc-tableau"><table>'+''.join('<tr>'+''.join(f"<{'th' if n==0 else 'td'}>{enrichir(c)}</{'th' if n==0 else 'td'}>" for c in r)+'</tr>' for n,r in enumerate(rangs))+'</table></div>')
            continue
        titre=re.match(r'^(#{1,4})\s+(.*)',ligne)
        if titre:sortie.append(f'<h{min(len(titre.group(1))+2,6)}>{enrichir(titre.group(2))}</h{min(len(titre.group(1))+2,6)}>')
        elif re.match(r'^\s*[-*]\s+',ligne):
            bloc=[]
            while i<len(lignes) and re.match(r'^\s*[-*]\s+',lignes[i]):bloc.append(re.sub(r'^\s*[-*]\s+','',lignes[i]));i+=1
            sortie.append('<ul>'+''.join(f'<li>{enrichir(b)}</li>' for b in bloc)+'</ul>');continue
        elif ligne.strip():sortie.append(f'<p>{enrichir(ligne)}</p>')
        i+=1
    return Markup(''.join(sortie))


def sans_contexte(description):
    """Le texte de la demande, sans la ligne technique d'activité déjà affichée à côté."""
    return re.sub(r'^\s*(?:Contexte|Entreprise)\s*:[^\n]*\n*','',description or '',flags=re.I)


def raison(texte):
    """Message d'arrêt lisible : ni nom d'exception, ni jargon de superviseur."""
    texte=re.sub(r'^\s*\w+(?:Blocked|Error)\s*:\s*','',texte or '')
    if re.search(r'seuil de tokens',texte,re.I):return 'Plafond de tokens atteint : le dernier contrôle qualité n’a pas été lancé. Ce brouillon n’est pas entièrement contrôlé.'
    return texte


MINIMUM=datetime.min.replace(tzinfo=timezone.utc)


def etat_groupe(etapes,prefixes):
    groupe=[e for e in etapes if e['cle'].startswith(prefixes)]
    return groupe


def parcours(fiche):
    """Où en est la mission, du dépôt au résultat validé. Lu dans son dossier, jamais estimé."""
    status=fiche['status'];etapes=fiche['etapes']
    cadrage=etat_groupe(etapes,('CMO',));production=etat_groupe(etapes,('WRITER','RESEARCH'));controle=etat_groupe(etapes,('QA',))
    recherche=any(e['role']=='RESEARCH' for e in production)
    noms=['Reçue','Cadrage','Votre accord','Recherche' if recherche else 'Production','Contrôle','Votre accord','Terminée']
    position,etat={'QUEUED':(0,'en_cours'),'FRAMING':(1,'en_cours'),'AWAITING_INFORMATION':(1,'attente'),'NEEDS_INFORMATION':(1,'attente'),'AWAITING_LAUNCH':(2,'attente'),'PLAN_REJECTED':(2,'refuse'),'AWAITING_RESULT':(5,'attente'),'RESULT_REJECTED':(5,'refuse'),'CAPABILITY_UNAVAILABLE':(1,'echec'),'SOURCE_UNAVAILABLE':(1,'echec')}.get(status,(None,None))
    if status=='EXECUTING':
        # L'étape la plus récente décide : une reprise repasse par la production après un contrôle.
        dernier=(production+controle) and max(production+controle,key=lambda e:(e.get('debut') or MINIMUM))
        dans_controle=bool(dernier) and (dernier['cle'].startswith('QA')==(dernier['statut']!='terminé'))
        position=4 if dans_controle else 3;etat='en_cours'
    elif status=='REPRISE_DEMANDEE':
        position=1 if ((fiche.get('reprises') or [{}])[-1]).get('phase')=='reframe' else 3;etat='en_cours'
    elif status in {'APPROVED','TECHNICAL_RECIPE_COMPLETE','CLOSED'}:position,etat=6,'fait'
    elif position is None:
        # Mission arrêtée ou fermée : on s'arrête à la dernière étape réellement commencée.
        position=4 if controle else 3 if production else 1 if cadrage else 0;etat='echec'
    return [{'nom':nom,'etat':'fait' if i<position else etat if i==position else 'futur'} for i,nom in enumerate(noms)]


def action_courante(items):
    derniere=next((i for i in reversed(items) if i.get('kind') in {'action','message'}),None)
    if not derniere:return ''
    phrase=re.split(r'(?<=[.!?:])\s',derniere['text'])[0]
    return phrase if len(phrase)<=110 else phrase[:109]+'…'


def fil(liste,lecons,limite=10):
    """Journal des vrais événements : étapes des agents, décisions enregistrées, leçons."""
    lignes=[]
    for f in liste:
        for e in f['etapes']:
            if e['debut']:lignes.append({'quand':e['debut'],'texte':e['nom']+' démarre','ton':'actif','fiche':f})
            if e['fin'] and e['statut']=='terminé':lignes.append({'quand':e['fin'],'texte':e['nom']+' terminé','ton':'ok','fiche':f})
            elif e['fin'] and e['statut']=='échec':lignes.append({'quand':e['fin'],'texte':e['nom']+' en échec','ton':'erreur','fiche':f})
        accepte=quand(f['job'].get('human_accepted_at'))
        if accepte:lignes.append({'quand':accepte,'texte':'Résultat validé par vous','ton':'ok','fiche':f})
    for l in lecons:
        if l.get('created_at'):lignes.append({'quand':quand(l['created_at']),'texte':'Leçon proposée' if l['origin']!='manual' else 'Leçon donnée par vous','ton':'attente','lien':'/lecons','identifiant':l.get('identifier')})
        if l.get('decided_at') and l['status']=='approved' and l['origin']!='manual':lignes.append({'quand':quand(l['decided_at']),'texte':'Leçon validée par vous','ton':'ok','lien':'/lecons','identifiant':l.get('identifier')})
    lignes.sort(key=lambda x:x['quand'],reverse=True)
    return lignes[:limite]


def court(valeur):
    """Grand nombre lisible d'un coup d'œil : 384 629 devient 385 k."""
    if valeur is None:return '—'
    if valeur>=1000000:return f'{valeur/1000000:.2f}'.rstrip('0').rstrip('.').replace('.',',')+' M'
    if valeur>=1000:return f'{round(valeur/1000)} k'
    return str(valeur)
