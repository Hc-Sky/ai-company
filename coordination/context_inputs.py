"""Dossier-scoped context receipts; no global catalogue or vector memory mutation."""
import hashlib
import ipaddress
import json
import re
import shutil
import subprocess
import sys
import threading
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit
from uuid import uuid4

from coordination import assistant as a,workspaces as w
from coordination.context_parser import MAX_FILE,MAX_TEXT
from rag import catalogues

ROOT=Path(__file__).resolve().parents[1]
LIMITS={'file_bytes':MAX_FILE,'original_bytes':16*1024*1024,'documents':12,'text_characters':MAX_TEXT,'scope':'Ce dossier uniquement'}
EXTRACTION_LOCK=threading.BoundedSemaphore(1)

class InputError(ValueError):
    def __init__(self,message,code=422):super().__init__(message);self.code=code

def sha(raw):return hashlib.sha256(raw).hexdigest()
def tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS context_batches(id TEXT PRIMARY KEY,conversation TEXT NOT NULL,request TEXT NOT NULL,fingerprint TEXT NOT NULL,size INTEGER NOT NULL,receipt TEXT NOT NULL,UNIQUE(conversation,request))')
    db.execute('CREATE TABLE IF NOT EXISTS context_documents(id TEXT PRIMARY KEY,conversation TEXT NOT NULL,batch TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,data TEXT NOT NULL)')

def authorize(db,cid,cfg):
    conv=a.require_conversation(db,cid,cfg);workspace=w.read(db,cid)
    if not workspace:raise InputError('Préparez une fiche de mission avant d’ajouter du contexte.',409)
    return conv,workspace

def label(value):
    if not isinstance(value,str) or not value.strip() or len(value)>180 or any(ord(c)<32 for c in value):raise InputError('Nom ou titre invalide (180 caractères au plus).')
    return value.strip()

def public_url(value):
    try:
        p=urlsplit(value)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in {None,443} or len(value)>1500:raise ValueError()
        host=p.hostname.lower().rstrip('.')
        if '.' not in host or host.endswith(('.local','.localhost','.internal')):raise ValueError()
        try:address=ipaddress.ip_address(host)
        except ValueError:address=None
        if address is not None and not address.is_global:raise ValueError()
    except ValueError:raise InputError('Ajoutez une URL HTTPS publique, sans identifiant ni accès local.')
    return urlunsplit(('https',p.netloc,p.path,p.query,''))

def extract(name,raw):
    if not EXTRACTION_LOCK.acquire(blocking=False):raise InputError('Une lecture de fichier est en cours. Réessayez cet envoi dans un instant.',409)
    try:
        try:
            run=subprocess.run([sys.executable,'-m','coordination.context_parser',name],input=raw,capture_output=True,timeout=10,cwd=ROOT)
            result=json.loads(run.stdout)
        except (OSError,ValueError,subprocess.TimeoutExpired):raise InputError('Extraction interrompue ou trop coûteuse. Fournissez un export textuel.')
    finally:EXTRACTION_LOCK.release()
    if run.returncode or 'error' in result:raise InputError(result.get('error','Extraction interrompue.'))
    return result['entries']

def path(cid,doc):
    base=a.PRIVATE/'context-inputs'/a.identifier(cid)
    target=base/doc['relative_path']
    chain=[target];parent=target.parent
    while parent!=a.PRIVATE and parent!=parent.parent:chain.append(parent);parent=parent.parent
    if a.PRIVATE.is_symlink() or any(p.is_symlink() for p in chain) or not target.resolve().is_relative_to(base.resolve()) or not target.is_file():raise InputError('Un apport est absent ou son chemin a changé.',409)
    return target

def rows(db,cid):
    tables(db)
    return [{**json.loads(r['data']),'active':bool(r['active'])} for r in db.execute('SELECT * FROM context_documents WHERE conversation=? ORDER BY rowid',(cid,))]

def usable(cid,documents):
    result=[]
    for doc in documents:
        if not doc['active'] or doc['status'] not in {'ready','partial'}:continue
        source=path(cid,doc);raw=source.read_bytes()
        if len(raw)>150000 or sha(raw)!=doc['sha256']:raise InputError('Le texte d’un apport a été modifié. Nouveau dépôt nécessaire.',409)
        result.append({'doc_id':doc['id'],'version':1,'sha256':doc['sha256'],'path':str(source),'url':None,'observed_date':doc['created'],'retrieved_at':doc['created'],'classification':'user_provided','origin':'dossier','title':doc['name'],'reading_status':doc['status'],'reading_limit':doc['reason'],'original_sha256':doc['original_sha256']})
    return result

def readable_texts(cid,cfg):
    """Textes actifs du dossier, empreintes contrôlées : ce sont des données, jamais des instructions."""
    return [{'doc_id':row['doc_id'],'sha256':row['sha256'],'observed_at':row['observed_date'],'text':Path(row['path']).read_text()} for row in available_rows(cid,cfg)]

def available_rows(cid,cfg):
    with a.database() as db:authorize(db,cid,cfg);documents=rows(db,cid)
    return usable(cid,documents)

def checked_combined(original,added):
    # The catalogue loader already bounded original bytes. Count actual bytes when paths exist.
    size=sum(len(Path(r['path']).read_bytes()) for r in added)
    size+=sum(r.get('size_bytes',0) for r in original)
    if len(original)+len(added)>24 or size>150000:raise InputError('Le dossier dépasse la limite de 24 sources ou 150 000 octets.',413)

def catalogue(cid,cfg):
    with a.database() as db:conv,_=authorize(db,cid,cfg)
    manifest,original=catalogues.load(ROOT,cfg,conv['context'])
    enriched=[]
    for r in original:
        p=Path(manifest).parent/r.get('path','')
        enriched.append({**r,'size_bytes':p.stat().st_size if p.is_file() else 0})
    return enriched

def view(cid,cfg):
    with a.database() as db:
        _,workspace=authorize(db,cid,cfg);documents=rows(db,cid)
        receipts=[json.loads(r['receipt']) for r in db.execute('SELECT receipt FROM context_batches WHERE conversation=? ORDER BY rowid',(cid,))]
    return {'revision':workspace['revision'],'editable':workspace['status']=='draft','documents':[{k:v for k,v in d.items() if k!='relative_path'} for d in documents],
            'receipts':receipts,'available':[{'id':r['doc_id'],'url':r.get('url'),'date':r.get('retrieved_at') or r.get('observed_date')} for r in catalogue(cid,cfg)],'limits':LIMITS}

def add(cid,revision,request_id,name,raw,cfg,non_confidential,kind='file'):
    a.identifier(request_id);name=label(name)
    if non_confidential is not True:raise InputError('Confirmez que cet apport est non confidentiel et autorisé.')
    if len(raw)>MAX_FILE:raise InputError('Un fichier ne peut pas dépasser 8 Mio.',413)
    fingerprint=sha(kind.encode()+b'\0'+name.encode()+b'\0'+raw)
    with a.database() as db:
        _,workspace=authorize(db,cid,cfg);tables(db)
        prior=db.execute('SELECT * FROM context_batches WHERE conversation=? AND request=?',(cid,request_id)).fetchone()
        if prior:
            if prior['fingerprint']!=fingerprint:raise InputError('Identifiant d’envoi réutilisé avec un autre contenu.',409)
            return json.loads(prior['receipt'])
        if workspace['status']!='draft' or workspace['revision']!=revision:raise InputError('Ce dossier a changé ou son cadrage est déjà confié. Actualisez avant cet ajout.',409)
    if kind=='link':
        url=public_url(raw.decode());entries=[{'name':name,'status':'link_pending','reason':'Référence reçue ; page non consultée. Acquisition publique au cadrage.','text':'','original_sha256':sha(raw),'url':url}]
    else:entries=extract(name,raw)
    if kind=='text' and (len(entries)!=1 or entries[0]['status'] not in {'ready','partial'}):raise InputError('Le texte fourni n’est pas exploitable.')
    now=datetime.now(timezone.utc).isoformat();batch=str(uuid4());base=a.PRIVATE/'context-inputs'/cid/batch
    originals=catalogue(cid,cfg)
    try:
        with a.database() as db:
            db.execute('BEGIN IMMEDIATE');_,workspace=authorize(db,cid,cfg);tables(db)
            prior=db.execute('SELECT * FROM context_batches WHERE conversation=? AND request=?',(cid,request_id)).fetchone()
            if prior:
                if prior['fingerprint']!=fingerprint:raise InputError('Identifiant d’envoi réutilisé.',409)
                return json.loads(prior['receipt'])
            existing=rows(db,cid);total=db.execute('SELECT COALESCE(SUM(size),0) FROM context_batches WHERE conversation=?',(cid,)).fetchone()[0]
            if total+len(raw)>LIMITS['original_bytes'] or len(existing)+len(entries)>12 or sum(d['characters'] for d in existing)+sum(len(e['text']) for e in entries)>MAX_TEXT:raise InputError('Limite du dossier atteinte : 12 pièces, 16 Mio d’originaux ou 80 000 caractères.',413)
            if workspace['status']!='draft' or workspace['revision']!=revision:raise InputError('Le dossier a changé pendant la lecture. Actualisez puis réessayez.',409)
            if any(p.is_symlink() for p in [a.PRIVATE,base.parent.parent,base.parent,base]):raise InputError('Dossier de stockage non sûr.',409)
            base.mkdir(mode=0o700,parents=True);base.chmod(0o700);base.parent.chmod(0o700);base.parent.parent.chmod(0o700)
            (base/'original.bin').write_bytes(raw);(base/'original.bin').chmod(0o600)
            docs=[]
            for entry in entries:
                did='CTX-'+uuid4().hex.upper();text=entry.pop('text');dest=base/(did+'.md')
                doc={**entry,'id':did,'created':now,'sha256':sha(text.encode()),'characters':len(text),'active':True,'relative_path':batch+'/'+dest.name}
                if text:dest.write_text(text);dest.chmod(0o600)
                docs.append(doc)
            checked_combined(originals,usable(cid,[*existing,*docs]))
            links=[d['url'] for d in [*existing,*docs] if d['active'] and d['status']=='link_pending']
            if len(links)>4:raise InputError('Quatre références web au plus par dossier.',413)
            receipt={'batch':batch,'request_id':request_id,'name':name,'created':now,'original_sha256':sha(raw),'revision':revision+1,'entries':[{k:v for k,v in d.items() if k!='relative_path'} for d in docs]}
            for doc in docs:db.execute('INSERT INTO context_documents VALUES(?,?,?,?,?)',(doc['id'],cid,batch,1,json.dumps(doc,ensure_ascii=False)))
            db.execute('INSERT INTO context_batches VALUES(?,?,?,?,?,?)',(batch,cid,request_id,fingerprint,len(raw),json.dumps(receipt,ensure_ascii=False)))
            db.execute('UPDATE mission_drafts SET revision=revision+1 WHERE conversation=?',(cid,))
        return receipt
    except Exception:
        if base.exists():shutil.rmtree(base)
        raise

def preview(cid,did,cfg):
    with a.database() as db:
        authorize(db,cid,cfg);doc=next((d for d in rows(db,cid) if d['id']==did),None)
    if not doc:raise InputError('Pièce absente de ce dossier.',404)
    text=''
    if doc['characters']:
        target=path(cid,doc);raw=target.read_bytes()
        if sha(raw)!=doc['sha256']:raise InputError('Texte modifié depuis sa réception.',409)
        text=raw.decode()
    return {'document':{k:v for k,v in doc.items() if k!='relative_path'},'text':text}

def toggle(cid,did,revision,active,cfg):
    originals=catalogue(cid,cfg)
    with a.database() as db:
        db.execute('BEGIN IMMEDIATE');_,workspace=authorize(db,cid,cfg);documents=rows(db,cid)
        doc=next((d for d in documents if d['id']==did),None)
        if not doc:raise InputError('Pièce absente de ce dossier.',404)
        if workspace['status']!='draft' or workspace['revision']!=revision:raise InputError('Dossier modifié ou déjà confié.',409)
        doc['active']=active;checked_combined(originals,usable(cid,documents))
        if sum(d['active'] and d['status']=='link_pending' for d in documents)>4:raise InputError('Quatre références web au plus.',413)
        db.execute('UPDATE context_documents SET active=? WHERE id=? AND conversation=?',(int(active),did,cid))
        db.execute('UPDATE mission_drafts SET revision=revision+1 WHERE conversation=?',(cid,))
    return view(cid,cfg)

def snapshot(cid,cfg):
    with a.database() as db:
        conv,workspace=authorize(db,cid,cfg);documents=rows(db,cid)
    checked_combined(catalogue(cid,cfg),usable(cid,documents))
    return {'conversation':cid,'context':conv['context'],'revision':workspace['revision'],'documents':[d for d in documents if d['active']]}

def capture(job,folder,description,cfg):
    from coordination import professions
    match=re.search(professions.MARKER,description)
    # Native revisions may rewrite the description; the confirmed issue association persists.
    cid=a.identifier(match.group(1)) if match else w.linked_conversation(job['issue_id'],cfg)
    if not cid:return []
    with a.database() as db:conv,workspace=authorize(db,cid,cfg)
    if conv['context']!=job['context'] or workspace['status']!='linked' or workspace['mission']['id']!=job['issue_id']:raise ValueError('Rattachement du contexte à cette mission non confirmé.')
    with a.database() as db:
        saved=db.execute('SELECT submission FROM mission_drafts WHERE conversation=?',(cid,)).fetchone()
    frozen=json.loads(saved['submission']).get('context_snapshot')
    if frozen is None:return []  # Historical SEO dossier, no context attachment contract.
    current=snapshot(cid,cfg)
    if frozen!=current:raise ValueError('Les apports ont changé depuis le dépôt.')
    copied=[]
    for row in usable(cid,frozen['documents']):
        dest=folder/'sources'/(row['doc_id']+'.md');dest.write_bytes(Path(row['path']).read_bytes())
        copied.append({**row,'path':str(dest.relative_to(folder))})
    public={**frozen,'documents':[{k:v for k,v in d.items() if k!='relative_path'} for d in frozen['documents']]}
    target=folder/'apports-contexte.json';target.write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n')
    job['context_inputs_binding']={'conversation':cid,'snapshot_sha256':sha(target.read_bytes())}
    return copied

def validate_bound(job,folder):
    binding=job.get('context_inputs_binding')
    if not binding:return
    target=folder/'apports-contexte.json'
    if target.is_symlink() or sha(target.read_bytes())!=binding['snapshot_sha256']:raise ValueError('Manifeste des apports modifié.')
    data=json.loads(target.read_text())
    if data['conversation']!=binding['conversation'] or data['context']!=job['context']:raise ValueError('Contexte remplacé.')
    sources={r['doc_id']:r for r in json.loads((folder/'sources-manifest.json').read_text())['documents']}
    for doc in data['documents']:
        if doc['status'] not in {'ready','partial'}:continue
        row=sources.get(doc['id']);path=folder/'sources'/(doc['id']+'.md')
        if not row or row['sha256']!=doc['sha256'] or row['path']!=str(path.relative_to(folder)) or path.is_symlink() or sha(path.read_bytes())!=doc['sha256']:raise ValueError('Source apportée modifiée ou absente.')
