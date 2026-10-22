"""Catalogue opérateur : choix documentaire, jamais attribution de permissions."""
import hashlib
import json
from pathlib import Path

CATALOGUE=Path(__file__).with_name('capabilities.json')
TEAM=['CMO','WRITER','QA']
SUPPORTED={'analyse','benchmark','contenu'}


def load():
    data=json.loads(CATALOGUE.read_text())
    if set(data)!={'version','capabilities'} or type(data['version']) is not int or data['version']<1:
        raise ValueError('Version du catalogue de capacités invalide')
    rows=data['capabilities']
    if not isinstance(rows,list) or not rows:raise ValueError('Catalogue vide')
    seen=set()
    for row in rows:
        if set(row)!={'id','name','status','description','team','writer_focus','qa_checks','evidence','limitations'}:
            raise ValueError('Capacité hors schéma')
        key=row['id']
        if not isinstance(key,str) or not key or key in seen:raise ValueError('Identifiant de capacité invalide')
        seen.add(key)
        if row['status'] not in {'active','planned'}:raise ValueError('Statut de capacité invalide')
        for field in ['name','description','writer_focus']:
            if not isinstance(row[field],str) or not row[field].strip():raise ValueError('Description de capacité invalide')
        for field in ['team','qa_checks','evidence','limitations']:
            if not isinstance(row[field],list) or any(not isinstance(x,str) or not x.strip() for x in row[field]):
                raise ValueError('Liste de capacité invalide')
        if row['status']=='active' and (key not in SUPPORTED or row['team']!=TEAM or not row['evidence'] or not row['qa_checks']):
            raise ValueError('Parcours non pris en charge par le superviseur')
        if row['status']=='planned' and row['team']:raise ValueError('Équipe non qualifiée')
    return data


def digest(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def bind(job,folder):
    data=load()
    (folder/'capacites.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    job['capabilities_binding']={'version':data['version'],'sha256':digest(data)}


def bound(job,folder):
    receipt=job.get('capabilities_binding')
    if receipt is None:return None  # Missions antérieures : contrat documentaire historique.
    data=load()
    if receipt!={'version':data['version'],'sha256':digest(data)}:
        raise ValueError('Catalogue de capacités modifié : nouveau cadrage nécessaire')
    path=folder/'capacites.json'
    if path.is_symlink() or digest(json.loads(path.read_text()))!=receipt['sha256']:
        raise ValueError('Catalogue de mission modifié')
    return data


def select(job,folder,key):
    data=bound(job,folder)
    if data is None:
        if key not in SUPPORTED:raise ValueError('Capacité absente du contrat historique')
        return None
    if key=='indisponible':return None
    row=next((r for r in data['capabilities'] if r['id']==key),None)
    if not row or row['status']!='active':raise ValueError('Capacité non activée : '+str(key))
    return row


def guidance(job,folder,role,key=None):
    data=bound(job,folder)
    if data is None:return ''
    if role=='CMO':
        return '\n## Capacités disponibles\nLire capacites.json. Choisir le type selon le résultat demandé, pas selon le nom du contexte. '+\
            'Les types actifs sont : '+', '.join(r['id']+' ('+r['description']+')' for r in data['capabilities'] if r['status']=='active')+'. '+\
            'Si le résultat demandé nécessite une capacité absente ou prévue, ne pas le remplacer silencieusement par du texte. '+\
            'Retourner type="indisponible", ready=false, team=[], source_ids=[], missing_information=[], et expliquer la limite dans summary et cadrage.md. '+\
            'Ne pas demander des identifiants ni poser des questions qui ne peuvent pas rendre cette capacité disponible. '+\
            'Une demande explicitement documentaire reste possible : texte pour diapositives, brouillon de mail ou analyse de code ne signifient pas fabrication ou envoi.\n'
    row=select(job,folder,key)
    if row is None:raise ValueError('Aucune équipe exécutable pour cette capacité')
    return '\n## Parcours sélectionné : '+row['name']+'\n'+(row['writer_focus'] if role=='WRITER' else 'Contrôler aussi : '+' ; '.join(row['qa_checks']))+'\n'


def overview():
    data=load()
    return {'version':data['version'],'capabilities':[{
        k:r[k] for k in ['id','name','status','description','team','limitations']
    } for r in data['capabilities']], 'publication_authorized':False}
