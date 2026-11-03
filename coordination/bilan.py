"""Bilan de la semaine : le superviseur rassemble les faits, l'assistant local en tire ce qui a marché ou non.
Le bilan ne change rien tout seul : ses propositions restent à décider par un humain."""
from datetime import datetime,timedelta,timezone
import json
import re
import os
from pathlib import Path
import threading
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
DOSSIER=ROOT/'.runtime/bilans'
PARIS=ZoneInfo('Europe/Paris')
ARRETS={'REVIEW_REQUIRED','STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW'}
ATTENTE={'AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT','PLAN_REJECTED','RESULT_REJECTED'}
RUBRIQUES={'bien':'Ce qui a bien marché','pas_bien':'Ce qui a coincé','a_changer':'À faire cette semaine'}
SEUIL_TOKENS=300000  # Au-delà, une mission est jugée coûteuse (référentiel du 2 novembre 2026).
SCHEMA={'type':'object','properties':{'synthese':{'type':'string'}},'required':['synthese']}
SYSTEM=('Tu écris la synthèse d’une semaine de travail d’agents IA pour une petite entreprise : deux phrases en français simple, en JSON. '
        'Dis ce qu’il faut retenir et la priorité de la semaine, uniquement à partir des faits donnés, sans répéter les chiffres un par un ni rien inventer.')
_en_cours=threading.Lock()


def semaine_close(maintenant=None):
    """Le lundi de la dernière semaine terminée, heure de Paris."""
    jour=(maintenant or datetime.now(PARIS)).astimezone(PARIS).date()
    return jour-timedelta(days=jour.weekday()+7)


def bornes(lundi):
    debut=datetime(lundi.year,lundi.month,lundi.day,tzinfo=PARIS)
    return debut,debut+timedelta(days=7)


def _dans(moment,debut,fin):return moment is not None and debut<=moment<fin


def _mission(f):
    job=f.get('job') or {};verdict=job.get('qa_verdict') or {}
    return {'identifiant':f['identifier'],'titre':' '.join(str(f.get('title','')).split())[:110],'statut':f.get('label') or f['status'],'code':f['status'],
            'type':f.get('type'),'metier':(job.get('metier_selection') or {}).get('nom'),'tokens':f.get('tokens'),'duree_s':f.get('duree_s'),
            'corrections':f.get('corrections',0),'refus':[str(r.get('motif',''))[:300] for r in f.get('reprises') or []],
            'defauts':[str(x)[:300] for x in verdict.get('findings') or []][:4],'visuels':len((job.get('visuels') or {}).get('images',[])),
            'arret':str(job.get('error') or '')[:300] if f['status'] in ARRETS else ''}


def faits(liste,lecons,debut,fin):
    """Ce qui s'est passé pendant la semaine, sans interprétation."""
    def actives(f):return _dans(f.get('fin'),debut,fin) or any(_dans(e.get('debut'),debut,fin) or _dans(e.get('fin'),debut,fin) for e in f.get('etapes',[]))
    missions=[_mission(f) for f in liste if actives(f)]
    def moment(texte):
        try:return datetime.fromisoformat(texte)
        except (TypeError,ValueError):return None
    proposees=[l for l in lecons if _dans(moment(l.get('created_at')),debut,fin)]
    validees=[l for l in lecons if l.get('status')=='approved' and _dans(moment(l.get('decided_at')),debut,fin)]
    mesurees=[x['tokens'] for x in missions if x['tokens']]
    return {'missions':missions,'totaux':{'missions':len(missions),'validees':sum(x['code']=='APPROVED' for x in missions),
            'en_attente':sum(x['code'] in ATTENTE for x in missions),'arretees':sum(x['code'] in ARRETS for x in missions),
            'refus':sum(len(x['refus']) for x in missions),'corrections':sum(x['corrections'] for x in missions),
            'tokens':sum(mesurees),'tokens_moyens':round(sum(mesurees)/len(mesurees)) if mesurees else None,
            'minutes_agents':round(sum(x['duree_s'] or 0 for x in missions)/60,1),'visuels':sum(x['visuels'] for x in missions)},
            'lecons':{'proposees':len(proposees),'validees':[{'id':l['id'],'regle':str(l.get('rule',''))[:200]} for l in validees]}}


def resume_pour_analyse(donnees):
    lignes=[f"Totaux : {json.dumps(donnees['totaux'],ensure_ascii=False)}",f"Leçons proposées : {donnees['lecons']['proposees']}, validées : {len(donnees['lecons']['validees'])}"]
    for x in donnees['missions'][:30]:
        ligne=f"- {x['identifiant']} « {x['titre'][:80]} » : {x['statut']}, {x['tokens'] or '?'} tokens, {x['corrections']} correction(s)"
        if x['metier']:ligne+=f", métier {x['metier']}"
        if x['refus']:ligne+=' ; refus : '+' | '.join(r[:160] for r in x['refus'])
        if x['defauts']:ligne+=' ; défauts du contrôle : '+' | '.join(d[:160] for d in x['defauts'][:2])
        if x['arret']:ligne+=' ; arrêt : '+x['arret'][:160]
        lignes.append(ligne)
    return '\n'.join(lignes)[:12000]


def points(donnees,precedent,lecons_en_attente):
    """Ce qui a marché, ce qui a coincé et quoi faire : des règles fixes, vérifiables, sans modèle."""
    m=donnees['missions'];t=donnees['totaux'];bien,pas_bien,a_faire=[],[],[]
    nettes=[x['identifiant'] for x in m if x['code']=='APPROVED' and not x['corrections'] and not x['refus']]
    if nettes:bien.append('Validées du premier coup : '+', '.join(nettes)+'.')
    if t['visuels']:bien.append(f"{t['visuels']} visuel(s) produit(s).")
    if precedent and t['tokens'] and t['tokens']<precedent:bien.append(f"Moins de tokens que la semaine précédente : {_n(t['tokens'])} contre {_n(precedent)}.")
    for x in m:
        if x['code'] in ARRETS:
            pas_bien.append(f"{x['identifiant']} arrêtée"+(' : '+_court(x['arret']) if x['arret'] else (' : '+_court(x['defauts'][0]) if x['defauts'] else '.')))
            a_faire.append(f"Fermer ou relancer {x['identifiant']}.")
        for motif in x['refus']:pas_bien.append(f"{x['identifiant']} refusée : {_court(motif)}")
        if x['code']=='APPROVED' and x['corrections']:pas_bien.append(f"{x['identifiant']} validée après {x['corrections']} correction(s).")
        if x['code'] in ATTENTE:a_faire.append(f"Décider sur {x['identifiant']}, qui vous attend.")
    couteuses=sorted((x for x in m if (x['tokens'] or 0)>SEUIL_TOKENS),key=lambda x:-x['tokens'])
    if couteuses:
        pas_bien.append('Missions coûteuses (plus de '+_n(SEUIL_TOKENS)+' tokens) : '+', '.join(f"{x['identifiant']} ({_n(x['tokens'])})" for x in couteuses[:4])+'.')
        a_faire.append(f"Regarder pourquoi {couteuses[0]['identifiant']} a coûté {_n(couteuses[0]['tokens'])} tokens.")
    if lecons_en_attente:a_faire.append(f"Valider ou refuser {lecons_en_attente} leçon(s) proposée(s).")
    return {'bien':bien or ['Rien à signaler.'],'pas_bien':pas_bien or ['Rien à signaler.'],'a_changer':a_faire or ['Rien en attente.']}


def _n(nombre):return f'{nombre:,}'.replace(',',' ')


def _court(texte,limite=140):
    """Coupe à un mot entier, avec des points de suspension."""
    texte=' '.join(str(texte).split())
    return texte if len(texte)<=limite else texte[:limite].rsplit(' ',1)[0].rstrip(' ,;:')+'…'


def analyser(donnees,generate=None):
    """Deux phrases de l'assistant local, en plus des points fixes ; jamais à leur place."""
    if not donnees['missions']:return None
    if generate is None:
        from coordination.assistant import generate
    brut,_=generate([{'role':'system','content':SYSTEM},{'role':'user','content':resume_pour_analyse(donnees)}],schema=SCHEMA)
    phrases=re.split(r'(?<=[.!?])\s+',' '.join(str(json.loads(brut).get('synthese','')).split()))
    synthese=_court(' '.join(phrases[:2]),420)
    return {'synthese':synthese} if synthese else None


def chemin(lundi):return DOSSIER/(lundi.isoformat()+'.json')


def construire(lundi,liste,lecons,generate=None,maintenant=None):
    debut,fin=bornes(lundi);maintenant=maintenant or datetime.now(timezone.utc)
    donnees=faits(liste,lecons,debut,fin)
    try:analyse,erreur=analyser(donnees,generate),''
    except (OSError,ValueError,KeyError,TypeError) as exc:analyse,erreur=None,'Analyse de l’assistant local indisponible : '+str(exc)[:160]
    precedent=faits(liste,lecons,debut-timedelta(days=7),debut)['totaux']['tokens']
    rapport={'lundi':lundi.isoformat(),'dimanche':(lundi+timedelta(days=6)).isoformat(),'provisoire':maintenant<fin,'genere_le':maintenant.isoformat(),
             'precedent':{'tokens':precedent},**donnees,'points':points(donnees,precedent,sum(l.get('status')=='proposed' for l in lecons)),'analyse':analyse,'analyse_erreur':erreur}
    DOSSIER.mkdir(mode=0o700,parents=True,exist_ok=True)
    provisoire=chemin(lundi).with_suffix('.tmp');provisoire.write_text(json.dumps(rapport,ensure_ascii=False,indent=1));os.chmod(provisoire,0o600);os.replace(provisoire,chemin(lundi))
    chemin(lundi).with_suffix('.pdf').unlink(missing_ok=True)
    return rapport


def lire(lundi):
    try:return json.loads(chemin(lundi).read_text())
    except (OSError,ValueError):return None


def disponibles():
    return sorted((p.stem for p in DOSSIER.glob('*.json')),reverse=True) if DOSSIER.is_dir() else []


def en_preparation():return _en_cours.locked()


def demarrer(lundi=None,forcer=False,sources=None):
    """Prépare un bilan en arrière-plan, un seul à la fois. Sans forcer, seulement la dernière semaine close, une fois."""
    lundi=lundi or semaine_close()
    if (not forcer and chemin(lundi).exists()) or not _en_cours.acquire(blocking=False):return False
    def travail():
        try:
            liste,lecons=(sources or _sources)()
            construire(lundi,liste,lecons)
        except Exception:pass  # Paperclip ou Ollama absents : le prochain passage réessaie.
        finally:_en_cours.release()
    threading.Thread(target=travail,daemon=True,name='bilan-semaine').start()
    return True


def _sources():
    from coordination import lessons,portal,tableau
    donnees=portal.snapshot();liste=tableau.fiches([x for x in donnees['missions'] if not x['technical']])
    db=portal.lessons_db();return liste,[*lessons.listing(db,'proposed'),*lessons.listing(db,'approved')]


def markdown(rapport):
    t=rapport['totaux'];lignes=[f"# Bilan de la semaine du {_jour(rapport['lundi'])} au {_jour(rapport['dimanche'])}",'']
    if rapport.get('provisoire'):lignes+=['**Semaine en cours : bilan provisoire.**','']
    lignes+=['## Les chiffres','',f"| Missions | Validées | En attente | Arrêtées | Refus | Corrections | Visuels |",'|---|---|---|---|---|---|---|',
             f"| {t['missions']} | {t['validees']} | {t['en_attente']} | {t['arretees']} | {t['refus']} | {t['corrections']} | {t['visuels']} |",'',
             f"Tokens : {_n(t['tokens'])}"+(f", soit {_n(t['tokens_moyens'])} par mission mesurée" if t['tokens_moyens'] else '')+f". Semaine précédente : {_n(rapport['precedent']['tokens'])}. Temps des agents : {round(t['minutes_agents'])} min.",'']
    if (rapport.get('analyse') or {}).get('synthese'):lignes+=['## En bref','',rapport['analyse']['synthese'],'','Synthèse de l’assistant local, à partir des faits ci-dessous.','']
    elif rapport.get('analyse_erreur'):lignes+=[rapport['analyse_erreur'],'']
    if rapport.get('points') and rapport['missions']:
        for cle,titre in RUBRIQUES.items():lignes+=[f'## {titre}','',*('- '+p for p in rapport['points'][cle]),'']
    if rapport['missions']:
        lignes+=['## Les missions','','| Mission | Statut | Métier | Tokens |','|---|---|---|---|']
        lignes+=[f"| {x['identifiant']} · {x['titre'][:60]} | {x['statut']} | {x['metier'] or '—'} | {x['tokens'] or '—'} |" for x in rapport['missions']]
        lignes.append('')
        coince=[x for x in rapport['missions'] if x['refus'] or x['defauts'] or x['arret']]
        if coince:
            lignes+=['## Refus, défauts et arrêts','']
            for x in coince:
                for r in x['refus']:lignes.append(f"- {x['identifiant']}, votre refus : {r}")
                for d in x['defauts']:lignes.append(f"- {x['identifiant']}, contrôle qualité : {d}")
                if x['arret']:lignes.append(f"- {x['identifiant']}, arrêt : {x['arret']}")
            lignes.append('')
    else:lignes+=['Aucune mission cette semaine.','']
    l=rapport['lecons'];lignes+=['## Leçons','',f"{l['proposees']} proposée(s), {len(l['validees'])} validée(s)."]+[f"- Leçon {v['id']} : {v['regle']}" for v in l['validees']]
    return '\n'.join(lignes)


def _jour(iso):return datetime.fromisoformat(iso).strftime('%d/%m/%Y')
