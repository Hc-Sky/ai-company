"""Read-only visual library over existing authorised catalogues and dossier receipts."""
import json
import re
from pathlib import Path

from coordination import assistant as a,context_inputs as ctx,professions as p,workspaces as w
from rag import catalogues

ROOT=Path(__file__).resolve().parents[1]

def scope(context,cfg,dossier=None):
    if context not in {c['id'] for c in a.contexts(cfg)}:raise ctx.InputError('Activité non autorisée.',404)
    manifest,original=catalogues.load(ROOT,cfg,context)
    if dossier:
        with a.database() as db:
            conv,workspace=ctx.authorize(db,dossier,cfg)
            if conv['context']!=context:raise ctx.InputError('Ce dossier n’appartient pas à cette activité.',404)
    return manifest,original

def catalog_document(row,manifest,context):
    path=Path(manifest).parent/row['path'];raw=path.read_bytes()
    if len(raw)>150000 or ctx.sha(raw)!=row['sha256']:raise ctx.InputError('Source remplacée ou trop volumineuse.',409)
    text=raw.decode();heading=re.search(r'^#\s+(.+)',text,re.M)
    first=next((line.strip() for line in text.splitlines() if line.strip()),row['doc_id'])
    title=row.get('title') or (heading.group(1) if heading else first)
    return {'key':'source:'+context+':'+row['doc_id'],'id':row['doc_id'],'name':title[:120],
            'origin':'catalogue','context':context,'dossier':None,'extension':'WEB' if row.get('url') else 'MD',
            'created':row.get('retrieved_at') or row.get('observed_date'),'version':row['version'],'sha256':row['sha256'],
            'characters':len(text),'status':'ready','active':True,'url':row.get('url'),'snippet':text[:320],
            'reason':'Document du catalogue autorisé, observation datée. Son contenu reste à apprécier selon la mission.'},text

def data(context,cfg,dossier=None):
    manifest,original=scope(context,cfg,dossier)
    documents=[catalog_document(row,manifest,context)[0] for row in original]
    with a.database() as db:
        convs=[dict(r) for r in db.execute('SELECT c.* FROM conversations c JOIN mission_drafts d ON c.id=d.conversation WHERE c.id NOT IN (SELECT conversation FROM conversation_archive) AND c.context=? ORDER BY c.created DESC LIMIT 101',(context,))]
        truncated=len(convs)>100;convs=convs[:100]
        if dossier and not any(c['id']==dossier for c in convs):convs.append(dict(a.require_conversation(db,dossier,cfg)))
        dossiers=[];relations=[];batches=[]
        root='context:'+context;catalog='catalogue:'+context
        relations.append({'source':root,'target':catalog,'type':'catalogue','label':'Sources disponibles dans cette activité'})
        for doc in documents:relations.append({'source':catalog,'target':doc['key'],'type':'available','label':'Disponible dans le catalogue autorisé'})
        for conv in convs:
            cid=conv['id'];workspace=w.read(db,cid)
            dossiers.append({'id':cid,'title':conv['title'],'status':workspace['status'],'mission':workspace['mission']})
            if dossier and cid!=dossier:continue
            own=ctx.rows(db,cid);receipts={r['id']:json.loads(r['receipt']) for r in db.execute('SELECT id,receipt FROM context_batches WHERE conversation=?',(cid,))}
            selected=p.stored(db,cid);dossier_key='dossier:'+cid
            if own or selected.get('site_doc_id') or selected.get('offer_doc_id'):relations.append({'source':root,'target':dossier_key,'type':'dossier','label':'Dossier de cette activité'})
            for doc in own:
                batch=next((r for r in receipts.values() if any(e['id']==doc['id'] for e in r['entries'])),None)
                batch_name=batch['name'] if batch else doc['name'];archive=Path(batch_name).suffix.lower()=='.zip'
                key='document:'+cid+':'+doc['id'];snippet=''
                if doc['characters']:
                    try:snippet=ctx.preview(cid,doc['id'],cfg)['text'][:320]
                    except (ctx.InputError,OSError,UnicodeError):doc={**doc,'status':'unavailable','reason':'La lecture de cette pièce est à vérifier : son texte est absent ou a changé.'}
                documents.append({**{k:v for k,v in doc.items() if k!='relative_path'},'key':key,'context':context,'dossier':cid,'dossier_title':conv['title'],'origin':'dossier',
                                  'extension':'LIEN' if doc['status']=='link_pending' else Path(doc['name']).suffix[1:].upper() or 'TEXTE','snippet':snippet,'version':1,
                                  'batch':batch['batch'] if batch else None,'batch_name':batch_name})
                parent=dossier_key
                if archive:
                    parent='archive:'+cid+':'+batch['batch']
                    if not any(b['key']==parent for b in batches):
                        batches.append({'key':parent,'name':batch_name,'dossier':cid});relations.append({'source':dossier_key,'target':parent,'type':'uploaded','label':'Archive apportée dans ce dossier'})
                relations.append({'source':parent,'target':key,'type':'contains' if archive else 'uploaded','label':'Extrait de cette archive' if archive else 'Apporté dans ce dossier'})
            for field,label in [('site_doc_id','Désigné pour le site (préparation SEO)'),('offer_doc_id','Désigné pour les offres (préparation SEO)')]:
                doc=next((d for d in documents if d['id']==selected.get(field) and (d['origin']=='catalogue' or d.get('dossier')==cid)),None)
                if doc:relations.append({'source':dossier_key,'target':doc['key'],'type':'selected','label':label})
    return {'context':context,'context_name':cfg['contexts'][context]['name'],'contexts':a.contexts(cfg),'dossier':dossier,'dossiers':dossiers,'documents':documents,
            'archives':batches,'relations':relations,'dossiers_truncated':truncated,'policy':'Relations de provenance et de préparation ; aucun lien sémantique inféré, aucun modèle appelé.'}

def document(context,origin,doc_id,cfg,dossier=None):
    manifest,original=scope(context,cfg,dossier)
    if origin=='catalogue':
        row=next((r for r in original if r['doc_id']==doc_id),None)
        if not row:raise ctx.InputError('Document absent du catalogue autorisé.',404)
        meta,text=catalog_document(row,manifest,context);return {'document':meta,'text':text}
    if origin!='dossier' or not dossier:raise ctx.InputError('Indiquez le dossier de cette pièce.',422)
    return ctx.preview(dossier,doc_id,cfg)
