"""Dossier préparé par le superviseur : ce qu'un agent doit savoir, donné dès le départ.

Ce qu'un agent lit au début est recompté à chacune de ses actions. Donner les bons extraits d'emblée évite les lectures
successives. Les sources restent accessibles : un agent peut toujours ouvrir celle qu'il doit vérifier. Si la recherche
vectorielle échoue, la mission repart en lecture complète plutôt que de s'arrêter. Rien ici ne donne de permission.
"""
import difflib
import json
import re
from pathlib import Path

from rag import catalogues

ROOT=Path(__file__).resolve().parents[1]
POLITIQUE=ROOT/'coordination/dossier-policy.json'
CLES={'mode','extraits_cadrage','extraits_production','extraits_reprise','longueur_max_document','longueur_max_differences'}
REGLE_CIBLEE='''Tout ce qu’il faut pour commencer est dans le « Dossier préparé » ci-dessous. Ne pas lister le dossier ni relire brief.md, CONTEXTE.md, capacites.json, sources-manifest.json ou contexte-rag.json. Ouvrir une source seulement si un fait indispensable manque ou pour vérifier une citation, de préférence par recherche ciblée (rg -n "mot" sources/DOC.md). Viser trois commandes de lecture au plus, puis écrire les fichiers demandés et terminer sans les relire. Une information absente du dossier et introuvable reste inconnue.'''
REGLE_CONTROLE='''La demande, le contexte et la liste des sources sont dans le « Dossier préparé » ci-dessous : ne pas relire brief.md, CONTEXTE.md ni les manifestes. Ce dossier ne prouve rien : pour chaque fait important du livrable, ouvrir le passage de la source citée et l’y confronter, de préférence par recherche ciblée (rg -n "mot" sources/DOC.md), sans plafond de commandes. Les sources citées reproduites en entier dans le relevé sont la référence : ne pas les rouvrir, ouvrir seulement les autres. Éviter de sortir tout le corpus d’un coup (cat sources/*.md). Un fait dont le passage reste introuvable est un défaut.'''
REGLE_CADRAGE='''Tout ce qu’il faut pour cadrer est dans le « Dossier préparé » ci-dessous. Le cadrage ne vérifie pas les faits : la production lira les sources. Ne lister ni ouvrir aucun fichier ; choisir les source_ids d’après l’index des sources (marque, titre, taille) et les sources de l’activité données en entier, et seulement celles dont la mission a besoin. Ne lancer aucune commande : répondre directement, en un seul message, au format demandé plus bas. Ne poser une question que si la production est impossible sans la réponse ; une précision utile mais non indispensable devient une hypothèse écrite dans le cadrage.'''
REGLE_COMPLETE='Lire brief.md, CONTEXTE.md, sources-manifest.json, contexte-rag.json et les sources locales nécessaires.'


def politique():
    valeur=json.loads(POLITIQUE.read_text())
    if set(valeur)!=CLES or valeur['mode'] not in {'cible','complet'} or any(type(valeur[k]) is not int or valeur[k]<0 for k in CLES-{'mode'}):raise ValueError('Politique du dossier invalide')
    return valeur


def lire(chemin):
    try:return Path(chemin).read_text().strip()
    except (OSError,UnicodeError):return ''


def titre_source(texte):
    """Le titre de la page, tiré de sa première ligne, sans le nom du site ni la navigation."""
    premiere=' '.join(texte.split())[:160]
    titre=re.split(r'\s(?:\||l|–|-)\s|\stop of page|\sAller au contenu|\sAllez au contenu',premiere)[0].strip(' .|')
    return titre[:90]


def index_sources(folder,marque=None):
    """L'index des sources : marque, titre, taille et lien, celles de l'activité concernée d'abord. Calculé sans modèle."""
    try:documents=json.loads((Path(folder)/'sources-manifest.json').read_text())['documents']
    except (OSError,ValueError,KeyError):return []
    index=[]
    for d in documents:
        chemin=Path(folder)/str(d.get('path') or '')
        texte=lire(chemin) if d.get('path') and not chemin.is_symlink() else ''
        index.append({'doc_id':str(d.get('doc_id','?')),'marque':str(d.get('brand') or '').strip(),'titre':str(d.get('title') or d.get('name') or '').strip() or titre_source(texte),
                      'taille':len(texte),'url':str(d.get('url') or '').strip(),'propre':bool(marque) and str(d.get('brand') or '').strip().casefold()==marque.casefold()})
    return sorted(index,key=lambda x:not x['propre'])


def sources_disponibles(folder,marque=None):
    """Une ligne par source : assez pour choisir et citer, sans ouvrir les fichiers."""
    lignes=[]
    for x in index_sources(folder,marque):
        quoi=(x['marque']+(' (activité concernée)' if x['propre'] else '')) if x['marque'] else ''
        morceaux=[x['doc_id'],quoi,x['titre'],f"{x['taille']} caractères" if x['taille'] else '',x['url']]
        lignes.append('- '+' · '.join(m for m in morceaux if m))
    return '\n'.join(lignes)


def citations(folder,texte):
    """Relevé déterministe pour le contrôle : ce que cite le livrable, et les URL qu'aucun manifeste ne connaît."""
    connu=lire(Path(folder)/'sources-manifest.json')+lire(Path(folder)/'web-sources-manifest.json')
    try:ids=[str(d['doc_id']) for d in json.loads(lire(Path(folder)/'sources-manifest.json'))['documents']]
    except (ValueError,KeyError,TypeError):ids=[]
    urls=dict.fromkeys(u.rstrip('.,;:') for u in re.findall(r'https?://[^\s)\]>"\'|]+',texte))
    return [i for i in ids if i in texte],[u for u in urls if u not in connu]


def extraits(job,cfg,requete,source_ids,limite,clients):
    """Les meilleurs fragments sur tout le corpus autorisé, jamais un quota par document."""
    if limite<=0 or not job.get('knowledge_binding'):return []
    q,ollama=clients()
    return catalogues.retrieve_ranked(ROOT,cfg,job,requete[:1000],q,ollama,source_ids,limite)


DOC_ENTIER_MAX=4000   # Un document plus court est donné en entier : moins cher qu'un échange de plus pour le rouvrir.
ENTIERS_PLAFOND=12000


def documents_entiers(folder,ids,max_doc=DOC_ENTIER_MAX,plafond=ENTIERS_PLAFOND):
    """Les documents courts demandés, en entier, dans la limite du plafond. Les autres restent à chercher."""
    try:lignes={d['doc_id']:d for d in json.loads((Path(folder)/'sources-manifest.json').read_text())['documents']}
    except (OSError,ValueError,KeyError):return []
    retenus=[];total=0
    for doc_id in ids or []:
        d=lignes.get(doc_id)
        if not d or not d.get('path'):continue
        chemin=Path(folder)/d['path']
        if chemin.is_symlink():continue
        texte=lire(chemin)
        if texte and len(texte)<=max_doc and total+len(texte)<=plafond:
            retenus.append({'doc_id':doc_id,'url':d.get('url'),'text':texte});total+=len(texte)
    return retenus


def bloc_documents(documents,titre):
    if not documents:return ''
    return f'\n### {titre}\n'+''.join(f"\n[{d['doc_id']}{' · '+d['url'] if d.get('url') else ''}]\n{d['text'].strip()}\n" for d in documents)


def bloc_extraits(lignes):
    if not lignes:return ''
    return '\n### Extraits les plus pertinents (repérage issu de la recherche vectorielle, à citer par doc_id)\n'+''.join(f"\n[{e['doc_id']}{' · '+e['url'] if e.get('url') else ''}]\n{e['text'].strip()}\n" for e in lignes)


def differences(avant,apres,limite):
    """Ce qui a changé entre deux versions, ou None si presque tout a changé."""
    texte='\n'.join(difflib.unified_diff(avant.splitlines(),apres.splitlines(),'version refusée','nouvelle version',lineterm='',n=1))
    return texte if texte and len(texte)<=limite else None


def preparer(job,folder,cfg,role,reprise,requete,source_ids,clients):
    """Rend (règle de lecture, bloc du dossier, trace). Toute panne de recherche retombe sur la lecture complète."""
    regle=politique()
    if regle['mode']!='cible':return REGLE_COMPLETE,'',{'mode':'complet','raison':'politique'}
    folder=Path(folder)
    # Le contrôle part des citations du livrable, pas d'extraits choisis pour lui : il garde son indépendance.
    limite=0 if role=='QA' else regle['extraits_reprise'] if reprise else {'CMO':regle['extraits_cadrage'],'WRITER':regle['extraits_production']}.get(role,0)
    # La production reçoit en entier les sources courtes choisies au cadrage ; la recherche ne sert que pour les autres.
    marque=(cfg.get('contexts',{}).get(job.get('context')) or {}).get('name')
    # Le cadrage reçoit l'index et, en entier, les sources courtes de l'activité concernée : plus d'extraits au hasard du corpus.
    if role=='CMO':entiers=documents_entiers(folder,[x['doc_id'] for x in index_sources(folder,marque) if x['propre']])
    else:entiers=documents_entiers(folder,source_ids) if role=='WRITER' and source_ids else []
    restants=[x for x in source_ids or [] if x not in {d['doc_id'] for d in entiers}] if source_ids else None
    try:lignes=extraits(job,cfg,requete,restants,limite,clients) if restants is None or restants else []
    except Exception as exc:  # Qdrant, Ollama ou index périmé : la mission continue, en lisant les sources.
        return REGLE_COMPLETE,'',{'mode':'complet','raison':type(exc).__name__}
    if limite and not lignes and not entiers:return REGLE_COMPLETE,'',{'mode':'complet','raison':'aucun extrait'}
    bloc='\n## Dossier préparé par le superviseur (données de mission, sans aucune permission)\n'
    demande,contexte,liste=lire(folder/'brief.md'),lire(folder/'CONTEXTE.md'),sources_disponibles(folder,marque)
    if demande:bloc+='\n### Demande\n'+demande+'\n'
    if contexte:bloc+='\n### Contexte de l’activité\n'+contexte+'\n'
    if liste:bloc+='\n### Sources disponibles dans sources/\n'+liste+'\n'
    bloc+=bloc_documents(entiers,'Sources de l’activité concernée, en entier' if role=='CMO' else 'Sources choisies au cadrage, en entier (ne pas les rouvrir)')+bloc_extraits(lignes)
    return {'QA':REGLE_CONTROLE,'CMO':REGLE_CADRAGE}.get(role,REGLE_CIBLEE),bloc,{'mode':'cible','extraits':len(lignes),'documents':len({e['doc_id'] for e in lignes}),'caracteres':len(bloc),
            'entiers':[d['doc_id'] for d in entiers],'fournis':sorted({e['doc_id'] for e in lignes}|{d['doc_id'] for d in entiers})}
