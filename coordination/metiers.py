"""Métiers embauchés : un agent Paperclip dédié et une méthode, au siège WRITER, jamais un accès, un outil ou une délégation."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRE=ROOT/'coordination/metiers.json'
CHAMPS={'id','nom','statut','types','quand','profil','profil_sha256','amont','controles','limites'}
STATUTS={'en_qualification','actif'}
TYPES={'analyse','contenu'}
AGENTS={'relation-client':'Relation client IA','propositions':'Propositions IA','contenus':'Contenus IA','studio-visuel':'Studio visuel IA','seo':'SEO IA'}  # Noms des agents Paperclip.
PLAFOND_PROFIL=2600  # Le profil est relu à chaque appel du producteur : il reste court.


def _empreinte(chemin):return hashlib.sha256(Path(chemin).read_bytes()).hexdigest()


def _fichier(relatif,attendu):
    chemin=ROOT/relatif
    if chemin.is_symlink() or not chemin.is_file() or not chemin.resolve().is_relative_to(ROOT) or _empreinte(chemin)!=attendu:
        raise ValueError('Métier modifié : qualification à reprendre.')
    return chemin


def charger():
    donnees=json.loads(REGISTRE.read_text())
    if set(donnees)!={'version','siege','metiers'} or donnees['siege']!='WRITER' or not donnees['metiers']:raise ValueError('Registre des métiers invalide.')
    vus=set()
    for ligne in donnees['metiers']:
        if set(ligne)!=CHAMPS or ligne['id'] in vus or ligne['statut'] not in STATUTS or not ligne['types'] or not set(ligne['types'])<=TYPES or not ligne['controles'] or not ligne['limites'] or not ligne['amont']:
            raise ValueError('Métier hors schéma.')
        vus.add(ligne['id'])
        if _fichier(ligne['profil'],ligne['profil_sha256']).stat().st_size>PLAFOND_PROFIL:raise ValueError('Profil de métier trop long.')
        for amont in ligne['amont']:_fichier(amont['chemin'],amont['sha256'])
    return donnees


def lier(job,dossier):
    """Fige le registre et les profils dans la mission : une mission garde le métier qu'on lui a présenté."""
    donnees=charger();(dossier/'profils/metiers').mkdir()
    for ligne in donnees['metiers']:(dossier/'profils/metiers'/(ligne['id']+'.md')).write_bytes((ROOT/ligne['profil']).read_bytes())
    (dossier/'metiers.json').write_text(json.dumps(donnees,ensure_ascii=False,indent=2)+'\n')
    job['metiers_binding']={'sha256':_empreinte(dossier/'metiers.json')}


def lies(job,dossier):
    recu=job.get('metiers_binding')
    if recu is None:return None  # Missions antérieures, sans métier.
    chemin=dossier/'metiers.json'
    if chemin.is_symlink() or _empreinte(chemin)!=recu['sha256']:raise ValueError('Métiers de la mission modifiés.')
    donnees=json.loads(chemin.read_text())
    for ligne in donnees['metiers']:
        profil=dossier/'profils/metiers'/(ligne['id']+'.md')
        if profil.is_symlink() or _empreinte(profil)!=ligne['profil_sha256']:raise ValueError('Profil de métier modifié dans la mission.')
    return donnees


def choisi(job,dossier,cadrage):
    """Le métier retenu par le cadrage, ou None. Tout choix hors du registre figé est refusé."""
    valeur=cadrage.get('metier','')
    if valeur=='':return None
    donnees=lies(job,dossier)
    ligne=next((l for l in donnees['metiers'] if l['id']==valeur),None) if donnees and isinstance(valeur,str) else None
    if not ligne:raise ValueError('Métier hors du registre de la mission.')
    if job.get('profession_binding') or cadrage['type'] not in ligne['types'] or 'WRITER' not in cadrage['team']:raise ValueError('Métier incompatible avec ce parcours.')
    return ligne


def consignes(job,dossier,role,cadrage=None):
    donnees=lies(job,dossier)
    if not donnees:return ''
    if role=='CMO':
        if job.get('profession_binding'):return ''
        return '\n## Métiers disponibles\nChamp metier du cadrage : l’identifiant du métier si la demande correspond clairement, sinon "". Un métier change la méthode du producteur, pas ses droits ; il n’élargit jamais ce qu’une mission peut faire.\n'+\
            ''.join('- '+l['id']+' (types '+', '.join(l['types'])+') : '+l['quand']+'\n' for l in donnees['metiers'])
    ligne=choisi(job,dossier,cadrage) if cadrage else None
    if not ligne:return ''
    if role=='WRITER':return '\n## Métier retenu au cadrage\n'+(dossier/'profils/metiers'/(ligne['id']+'.md')).read_text()
    if role=='QA':return '\n## Métier retenu au cadrage : '+ligne['nom']+'\nContrôler aussi : '+' ; '.join(ligne['controles'])+'.\n'
    return ''


def agent_id(cle,agents):
    """L'agent du métier s'il est approuvé et en pause. Sinon None : la méthode reste portée par l'agent WRITER de base."""
    return next((a['id'] for a in agents if a['name']==AGENTS.get(cle) and a['status']=='paused' and a['adapterType']=='codex_local'),None)


def statuts():
    """Statut de chaque agent métier, par nom Paperclip."""
    return {AGENTS[l['id']]:l['statut'] for l in apercu() if l['id'] in AGENTS}


def selection(ligne):
    return {'id':ligne['id'],'nom':ligne['nom'],'statut':ligne['statut'],'limites':ligne['limites']} if ligne else None


def libelle(ligne):
    return 'Métier : '+ligne['nom']+(' (en qualification)' if ligne['statut']=='en_qualification' else '')+', porté par le rôle WRITER. Limites : '+' ; '.join(ligne['limites'])+'.'


def apercu():
    try:donnees=charger()
    except (OSError,ValueError):return []
    return [{k:l[k] for k in ['id','nom','statut','quand','limites']} for l in donnees['metiers']]
