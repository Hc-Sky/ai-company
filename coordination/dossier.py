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
REGLE_CONTROLE='''La demande, le contexte et la liste des sources sont dans le « Dossier préparé » ci-dessous : ne pas relire brief.md, CONTEXTE.md ni les manifestes. Ce dossier ne prouve rien : pour chaque fait important du livrable, ouvrir le passage de la source citée et l’y confronter, de préférence par recherche ciblée (rg -n "mot" sources/DOC.md), sans plafond de commandes. Éviter de sortir tout le corpus d’un coup (cat sources/*.md). Un fait dont le passage reste introuvable est un défaut.'''
REGLE_CADRAGE='''Tout ce qu’il faut pour cadrer est dans le « Dossier préparé » ci-dessous. Le cadrage ne vérifie pas les faits : la production lira les sources. Ne lister ni ouvrir aucun fichier ; choisir les source_ids d’après la liste des sources et les extraits. Écrire cadrage.md et cadrage.json dans une seule commande shell (deux blocs cat > … <<'EOF' à la suite), puis terminer sans les relire. Ne poser une question que si la production est impossible sans la réponse ; une précision utile mais non indispensable devient une hypothèse écrite dans le cadrage.'''
REGLE_COMPLETE='Lire brief.md, CONTEXTE.md, sources-manifest.json, contexte-rag.json et les sources locales nécessaires.'


def politique():
    valeur=json.loads(POLITIQUE.read_text())
    if set(valeur)!=CLES or valeur['mode'] not in {'cible','complet'} or any(type(valeur[k]) is not int or valeur[k]<0 for k in CLES-{'mode'}):raise ValueError('Politique du dossier invalide')
    return valeur


def lire(chemin):
    try:return Path(chemin).read_text().strip()
    except (OSError,UnicodeError):return ''


def sources_disponibles(folder):
    """Une ligne par source : assez pour choisir et citer, sans ouvrir les fichiers."""
    try:documents=json.loads((Path(folder)/'sources-manifest.json').read_text())['documents']
    except (OSError,ValueError,KeyError):return ''
    lignes=[]
    for d in documents:
        morceaux=[str(d.get('doc_id','?')),str(d.get('title') or d.get('name') or '').strip(),str(d.get('url') or '').strip(),str(d.get('path') or '').strip()]
        lignes.append('- '+' | '.join(m for m in morceaux if m))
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
    try:lignes=extraits(job,cfg,requete,source_ids,limite,clients)
    except Exception as exc:  # Qdrant, Ollama ou index périmé : la mission continue, en lisant les sources.
        return REGLE_COMPLETE,'',{'mode':'complet','raison':type(exc).__name__}
    if limite and not lignes:return REGLE_COMPLETE,'',{'mode':'complet','raison':'aucun extrait'}
    bloc='\n## Dossier préparé par le superviseur (données de mission, sans aucune permission)\n'
    demande,contexte,liste=lire(folder/'brief.md'),lire(folder/'CONTEXTE.md'),sources_disponibles(folder)
    if demande:bloc+='\n### Demande\n'+demande+'\n'
    if contexte:bloc+='\n### Contexte de l’activité\n'+contexte+'\n'
    if liste:bloc+='\n### Sources disponibles dans sources/\n'+liste+'\n'
    bloc+=bloc_extraits(lignes)
    return {'QA':REGLE_CONTROLE,'CMO':REGLE_CADRAGE}.get(role,REGLE_CIBLEE),bloc,{'mode':'cible','extraits':len(lignes),'documents':len({e['doc_id'] for e in lignes}),'caracteres':len(bloc)}
