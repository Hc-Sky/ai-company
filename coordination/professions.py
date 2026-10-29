"""Bounded profession pilot: explicit selection, checked inputs, frozen instructions."""
import hashlib
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/'coordination/professions.json'
KINDS={'general','seo-architecture','seo-audit'}
MARKER=r'(?:^|\n)Dossier Atelier : ([0-9a-f-]{36})\s*\Z'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def registry():
    try:data=json.loads(REGISTRY.read_text())
    except (OSError,ValueError):raise ValueError('Le registre SEO est indisponible ; sa qualification est à vérifier.')
    if set(data)!={'version','id','name','role','profile','profile_sha256','upstream','upstream_sha256','qualification'} or data['id']!='seo-architecture' or data['role']!='WRITER' or data['version']!=1:
        raise ValueError('Registre métier invalide.')
    for key in ['profile','upstream']:
        path=ROOT/data[key]
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ROOT) or digest(path)!=data[key+'_sha256']:
            raise ValueError('Profil SEO modifié : qualification à reprendre.')
    return data

def stored(db,cid):
    row=db.execute('SELECT data FROM mission_inputs WHERE conversation=?',(cid,)).fetchone()
    return json.loads(row['data']) if row else {'kind':'general','site_doc_id':'','offer_doc_id':''}

def view(cid,cfg):
    from coordination import assistant as a
    from rag import catalogues
    with a.database() as db:
        conversation=dict(a.require_conversation(db,cid,cfg));selection=stored(db,cid)
        from coordination import workspaces
        workspace=workspaces.read(db,cid)
    if not workspace:raise ValueError('Organisez d’abord cet échange en fiche de mission.')
    from coordination import context_inputs
    _,rows=catalogues.load(ROOT,cfg,conversation['context'])
    rows=[*rows,*context_inputs.available_rows(cid,cfg)]
    sources=[{'id':r['doc_id'],'url':r.get('url'),'title':r.get('title'),'status':r.get('reading_status'),'date':r.get('retrieved_at') or r.get('observed_date'),'version':r['version']} for r in rows]
    ids={r['doc_id'] for r in rows};kind=selection['kind'];profile=registry() if kind!='general' else None
    checks=[]
    if kind!='general':
        for key,label,why in [('site_doc_id','Site et pages de référence','Comprendre les pages observées et éviter de les confondre avec des propositions.'),('offer_doc_id','Offres et produits','Rattacher les pages proposées à une offre documentée plutôt que l’inventer.')]:
            selected=selection.get(key,'')
            checks.append({'key':key,'label':label,'why':why,'status':'available' if selected in ids else 'unassigned' if ids else 'missing','source_id':selected})
        checks.append({'key':'scope','label':'Public et périmètre','why':'Adapter les intentions et les pages au résultat demandé.','status':'available' if len(workspace['brief']['scope'])>=5 else 'missing','source_id':None})
        if kind=='seo-audit':
            checks.extend([{'key':key,'label':label,'why':why,'status':'missing','source_id':None} for key,label,why in [
                ('crawl','Inventaire et crawl du site','Vérifier les pages, liens, erreurs et conditions de collecte.'),
                ('performance','Exports de performances datés','Étayer les constats sur les recherches et les pages ; ces fichiers ne sont pas encore importables dans ce pilote.')]])
    current_binding=catalogues.binding(cfg,conversation['context'])
    current_sources={r['doc_id']:{k:r[k] for k in ['version','sha256']} for r in rows}
    unchanged=kind=='general' or (selection.get('binding')==current_binding and selection.get('profile_sha256')==profile['profile_sha256'] and all(selection.get('sources',{}).get(d)==current_sources.get(d) for d in [selection.get('site_doc_id'),selection.get('offer_doc_id')]))
    ready=kind=='general' or (kind=='seo-architecture' and unchanged and all(c['status']=='available' for c in checks))
    return {'kind':kind,'selection':selection,'revision':workspace['revision'],'sources':sources,'checks':checks,'ready':ready,
            'binding_current':unchanged,'profession':({'id':profile['id'],'name':profile['name'],'role':'WRITER','qualification':profile['qualification'],'profile_sha256':profile['profile_sha256']} if profile else None),
            'limit':'L’audit technique complet nécessite une qualification et des données supplémentaires ; il n’est pas lançable dans ce pilote.' if kind=='seo-audit' else 'Le spécialiste vérifiera le contenu et les limites de lecture des documents désignés. Les images non analysées et les liens non consultés ne remplacent pas une source documentaire.'}

def edit(cid,revision,selection,cfg):
    from coordination import assistant as a
    from rag import catalogues
    from coordination import workspaces
    if set(selection)!={'kind','site_doc_id','offer_doc_id'} or selection['kind'] not in KINDS or any(not isinstance(v,str) or len(v)>80 for v in selection.values()):
        raise ValueError('Choix de métier ou de sources invalide.')
    with a.database() as db:conversation=dict(a.require_conversation(db,cid,cfg))
    from coordination import context_inputs
    _,rows=catalogues.load(ROOT,cfg,conversation['context']);rows=[*rows,*context_inputs.available_rows(cid,cfg)]
    profile=registry() if selection['kind']!='general' else None;ids={r['doc_id'] for r in rows}
    for key in ['site_doc_id','offer_doc_id']:
        if selection[key] and selection[key] not in ids:raise ValueError('Source absente du contexte autorisé.')
    data={**selection,'binding':catalogues.binding(cfg,conversation['context']),'profile_sha256':profile['profile_sha256'] if profile else None,
          'sources':{r['doc_id']:{k:r[k] for k in ['version','sha256']} for r in rows if r['doc_id'] in [selection['site_doc_id'],selection['offer_doc_id']]}}
    with a.database() as db:
        a.require_conversation(db,cid,cfg)
        changed=db.execute("UPDATE mission_drafts SET revision=revision+1 WHERE conversation=? AND revision=? AND status='draft'",(cid,revision)).rowcount
        if changed!=1:raise ValueError('Le dossier a changé ou son cadrage est déjà confié. Actualisez avant de modifier les données.')
        db.execute('INSERT INTO mission_inputs VALUES(?,?) ON CONFLICT(conversation) DO UPDATE SET data=excluded.data',(cid,json.dumps(data,ensure_ascii=False)))
    return view(cid,cfg)

def check(cid,cfg):
    from coordination import assistant as a
    with a.database() as db:
        a.require_conversation(db,cid,cfg);choice=stored(db,cid)
    if choice['kind']=='general':return None
    report=view(cid,cfg)
    if not report['ready']:raise ValueError('Les entrées SEO sont à compléter, à actualiser ou hors du périmètre qualifié. Consultez les données nécessaires.')
    return report

def capture(job,folder,description,cfg):
    from coordination import assistant as a
    from coordination import workspaces
    match=re.search(MARKER,description)
    cid=a.identifier(match.group(1)) if match else workspaces.linked_conversation(job['issue_id'],cfg)
    if not cid:return
    with a.database() as db:
        conversation=a.require_conversation(db,cid,cfg)
        from coordination import workspaces
        workspace=workspaces.read(db,cid)
    if conversation['context']!=job['context'] or not workspace or workspace['status']!='linked' or workspace['mission']['id']!=job['issue_id']:
        raise ValueError('Le rattachement du métier à cette mission n’est pas confirmé. Aucun profil implicite.')
    report=check(cid,cfg)
    if not report:return
    profile=registry();snapshot={'conversation':cid,'revision':workspace['revision'],'selection':report['selection'],'profile':profile}
    path=folder/'preparation-metier.json';path.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n')
    target=folder/'profils/SEO_ARCHITECT.md';target.write_bytes((ROOT/profile['profile']).read_bytes())
    job['profession_binding']={'id':profile['id'],'snapshot_sha256':digest(path),'profile_sha256':profile['profile_sha256']}

def validate_bound(job,folder):
    receipt=job.get('profession_binding')
    if not receipt:return None
    path=folder/'preparation-metier.json';profile=registry()
    if path.is_symlink() or digest(path)!=receipt['snapshot_sha256'] or receipt['id']!=profile['id']:
        raise ValueError('Préparation métier modifiée.')
    data=json.loads(path.read_text());target=folder/'profils/SEO_ARCHITECT.md'
    if data['selection']['kind']!='seo-architecture' or data['selection']['binding']!=job.get('knowledge_binding'):
        raise ValueError('Contexte ou périmètre métier remplacé.')
    if data['profile']!=profile or target.is_symlink() or digest(target)!=receipt['profile_sha256'] or receipt['profile_sha256']!=profile['profile_sha256']:
        raise ValueError('Profil métier remplacé : nouveau cadrage nécessaire.')
    rows={r['doc_id']:r for r in json.loads((folder/'sources-manifest.json').read_text())['documents']}
    for doc,expected in data['selection']['sources'].items():
        if doc not in rows or any(rows[doc][k]!=expected[k] for k in ['version','sha256']):raise ValueError('Source métier remplacée.')
    return data

def intake_ready(issue,cfg,receipts):
    """Wait for a local confirmed receipt before allowing the native worker."""
    match=re.search(MARKER,issue.get('description') or '')
    if not match:return True
    from coordination import workspaces
    try:
        conversation=workspaces.recover(match.group(1),cfg,receipts)
    except ValueError:return True  # capture will reject an invalid binding, visibly.
    return not (conversation.get('workspace') or {}).get('status') in {'sending','uncertain'}

def guidance(job,folder,role):
    data=validate_bound(job,folder)
    if not data:return ''
    selected=data['selection']
    common='\n## Préparation métier confirmée\nLire preparation-metier.json. Mission SEO d’architecture documentaire. Sources désignées : '+selected['site_doc_id']+' et '+selected['offer_doc_id']+'. Vérifier leur contenu et leurs dates ; leur sélection ne garantit pas leur exhaustivité.\n'
    if role=='CMO':return common+'Choisir type="analyse" et l’équipe documentaire existante. Si un audit technique complet est demandé, signaler la limite ; ne pas le déclarer réalisé. Poser les questions indispensables sur les sources, sans demander des données déjà disponibles.\n'
    if role=='WRITER':return common+(folder/'profils/SEO_ARCHITECT.md').read_text()
    return common+'Contrôler la cohérence des pages, les intentions hypothétiques, les citations et les inconnues. Refuser les mesures non étayées et les promesses d’audit complet.\n'
