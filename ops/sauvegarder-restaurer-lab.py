"""Sauvegarde chiffrée et restauration des données dans des moteurs jetables isolés."""
import datetime as dt
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import instance
from coordination.lifecycle import maintenance
from coordination.restore_policy import safe,digest as config_digest
from coordination import sauvegarde_metier
IMAGES=json.loads((ROOT/'infra/restore-images.lock.json').read_text())
INSTANCE=ROOT/'.runtime/paperclip-data/instances/default'
STATE=ROOT/'docs/recettes/restauration-001.json'
KEY=ROOT/'.runtime/backup-master.key'
COMPANY=instance.load()['company_id']
HISTORIC=COMPANY==instance.HISTORIC['company_id']  # Seul ce laboratoire possède les missions témoins contrôlées.
HOST_DB=[] if sys.platform=='darwin' else ['--network','host']
HOST_DB_NAME='host.docker.internal' if sys.platform=='darwin' else '127.0.0.1'
RUN='restore-'+uuid4().hex[:10]
WORK=ROOT/'.runtime'/RUN
NETWORK='ai-company-'+RUN
LABEL='ai-company.restore='+RUN
owned=[]
network_created=False
report={'test_id':'RESTORE-001','run_id':RUN,'status':'RUNNING','checks':{},'application_runtimes_started':False,'model_calls':0}


def save():
    p=STATE.with_suffix('.tmp');p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');os.replace(p,STATE)


def command(args,**kwargs):
    result=subprocess.run(args,stdout=kwargs.pop('stdout',subprocess.PIPE),stderr=subprocess.PIPE,**kwargs)
    if result.returncode:
        with open(WORK/'command-error.log','ab') as f:f.write(result.stderr)
        raise RuntimeError('Commande de sauvegarde/restauration échouée ; diagnostic privé conservé pendant l’exécution.')
    return result.stdout


def http(url,data=None,headers=None):
    req=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,
                               headers={'Content-Type':'application/json',**(headers or {})})
    with urllib.request.urlopen(req,timeout=120) as r:return json.load(r)


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_file(src,dst):
    if src.is_symlink():raise ValueError('Lien symbolique interdit dans les fichiers sensibles')
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
    dst.chmod(0o700 if src.stat().st_mode & 0o100 else 0o600)


def copy_tree(src,dst):
    if not src.exists():return
    for p in src.rglob('*'):
        if any(x in {'.git','node_modules','__pycache__','.venv','.runtime','backups','logs'} for x in p.relative_to(src).parts):continue
        if p.name=='.env' or p.name.startswith('.env.') and p.name!='.env.example':continue
        if p.is_symlink():raise ValueError('Lien symbolique à examiner avant sauvegarde')
        if p.is_file():copy_file(p,dst/p.relative_to(src))


def sqlite_counts(db):
    tables=[r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {t:db.execute('SELECT count(*) FROM "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}


def capture_assistant(src,target):
    # Dossiers et apports : copie en ligne des bases, sans les fichiers WAL d'un moteur actif.
    summary={'databases':{},'files':0}
    if src.is_symlink():raise ValueError('Lien symbolique interdit dans les fichiers sensibles')
    if not src.is_dir():return summary
    for p in sorted(src.rglob('*')):
        if p.is_symlink():raise ValueError('Lien symbolique à examiner avant sauvegarde')
        if not p.is_file() or p.parent==src and p.name.endswith(('.sqlite-wal','.sqlite-shm')):continue
        out=target/p.relative_to(src);out.parent.mkdir(parents=True,exist_ok=True)
        if p.parent==src and p.suffix=='.sqlite':
            source=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True);copy=sqlite3.connect(out)
            try:source.backup(copy);summary['databases'][p.name]=sqlite_counts(copy)
            finally:copy.close();source.close()
            out.chmod(0o600)
        else:copy_file(p,out)
        summary['files']+=1
    return summary


def verify_assistant(target,expected):
    if expected is None:return None  # Archive antérieure à la couverture de l'assistant.
    found=sum(p.is_file() for p in target.rglob('*')) if target.is_dir() else 0
    if found!=expected['files']:raise RuntimeError('Pièces de l’assistant non restaurées')
    for name,counts in expected['databases'].items():
        db=sqlite3.connect((target/name).as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('Base de l’assistant altérée')
            if sqlite_counts(db)!=counts:raise RuntimeError('Comptages de l’assistant différents')
        finally:db.close()
    return {'files':found,'databases':expected['databases']}


def sql_n8n(query,container='ai-company-lab-db-1',restored=False):
    if restored:
        args=['docker','exec',container,'psql','-U','postgres','-d','n8n','-At','-v','ON_ERROR_STOP=1','-c',query]
    else:
        args=['docker','exec',container,'sh','-c','psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1 -c "$1"','query',query]
    return command(args).decode().strip()


def verify_agent_states(actual,expected=None):
    if expected is None:
        if sum(status=='paused' for status in actual.values())!=5:raise RuntimeError('États agents historiques non restaurés')
    elif actual!=expected:raise RuntimeError('États agents non restaurés')


def capture(dest):
    print('Capture des données et configurations…',flush=True)
    agents=http('http://127.0.0.1:3100/api/companies/'+COMPANY+'/agents')
    if not all(a['status'] in {'paused','pending_approval','terminated'} for a in agents):raise RuntimeError('Agents LAB non arrêtés')
    active=json.loads(sql_n8n("SELECT coalesce(json_agg(id),'[]') FROM workflow_entity WHERE active=true;"))
    if active and (not maintenance() or set(active)!={'ReusableMissions001'}):raise RuntimeError('Workflow actif sans maintenance vérifiée')
    for p in (ROOT/'.runtime/missions/jobs').glob('*.json'):
        if json.loads(p.read_text()).get('status') in {'FRAMING','EXECUTING'}:raise RuntimeError('Mission active ou interrompue à examiner avant capture')
    native=INSTANCE/'data/backups'
    if native.is_symlink():raise RuntimeError('Dossier de sauvegardes natif inattendu')
    native.chmod(0o700)
    for path in native.glob('paperclip-*.sql.gz'):
        if path.is_symlink():raise RuntimeError('Sauvegarde symbolique à examiner')
        path.chmod(0o600)
    backup=http('http://127.0.0.1:3100/api/instance/database-backups',{}, {'Origin':'http://127.0.0.1:3100'})
    Path(backup['backupFile']).chmod(0o600)
    copy_file(Path(backup['backupFile']),dest/'databases/paperclip.sql.gz')
    config=json.loads((INSTANCE/'config.json').read_text())
    if config['database']['mode']!='embedded-postgres' or config['database']['embeddedPostgresPort']!=54329:
        raise RuntimeError('Le client de capture Paperclip est limité à cette instance intégrée locale')
    # No server credential is created or changed; never pass a password in argv.
    pg_env=ROOT/'.runtime/backup-paperclip-client.env'
    if not pg_env.is_file() or pg_env.is_symlink() or pg_env.stat().st_mode & 0o077:
        raise RuntimeError('Accès de sauvegarde PostgreSQL privé absent ou permissions insuffisantes')
    with (dest/'databases/paperclip.dump').open('wb') as f:
        command(['docker','run','--rm',*HOST_DB,'--env-file',str(pg_env),IMAGES['paperclip_postgres'],
                 'pg_dump','-h',HOST_DB_NAME,'-p','54329','-U','paperclip','-d','paperclip',
                 '--no-password','-Fc','--no-owner','--no-acl'],stdout=f)
    target=dest/'databases/n8n.dump';target.parent.mkdir(exist_ok=True,parents=True)
    # Suspend the scheduler while capturing both the database and its reference counts.
    # Maintenance prevents agent dispatch; pause additionally prevents execution-history drift.
    command(['docker','pause','ai-company-lab-n8n-1'])
    try:
        with target.open('wb') as f:
            command(['docker','exec','ai-company-lab-db-1','sh','-c','pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner --no-acl'],stdout=f)
        n8n_counts={t:int(sql_n8n('SELECT count(*) FROM '+t+';')) for t in ['workflow_entity','credentials_entity','execution_entity']}
    finally:command(['docker','unpause','ai-company-lab-n8n-1'])
    copy_tree(INSTANCE/'data/storage',dest/'paperclip/storage')
    copy_tree(INSTANCE/'data/run-logs',dest/'paperclip/run-logs')
    companies=INSTANCE/'companies'
    for p in companies.glob('*/agents'):
        copy_tree(p,dest/'paperclip/companies'/p.parent.name/'agents')
    for src,name in [(ROOT/'infra/.env','infra.env'),(INSTANCE/'config.json','paperclip-config.json'),
                     (INSTANCE/'.env','paperclip.env'),(INSTANCE/'secrets/master.key','paperclip-master.key'),
                     (pg_env,'paperclip-client.env'),
                     (ROOT/'.runtime/rag-token','rag-token'),(ROOT/'.runtime/n8n-chain/token','coordination-token')]:
        copy_file(src,dest/'secrets'/name)
    copy_tree(ROOT/'.runtime/n8n-chain',dest/'coordination')
    for name in ['missions','benchmark-lbt','coordination']:
        copy_tree(ROOT/'.runtime'/name,dest/'runtime-state'/name)
    assistant=capture_assistant(ROOT/'.runtime/assistant',dest/'runtime-state/assistant')
    # Données métier ajoutées depuis octobre : cerveau SEO, agence, back-office du site, Google, réglages, dossiers LBT.
    metier=sauvegarde_metier.capturer(ROOT,Path.home(),dest)
    if instance.FILE.exists():copy_file(instance.FILE,dest/'runtime-state/instance.json')
    for name in ['agents','docs','infra','knowledge','ops','rag','schemas','observability','coordination','tests','projects','contexts','vendor','interface']:
        copy_tree(ROOT/name,dest/'source'/name)
    for p in ROOT.iterdir():
        if p.is_file() and p.name not in {'.env','.DS_Store'}:copy_file(p,dest/'source'/p.name)
    repos=[ROOT]+sorted({p.parent for p in (ROOT/'projects').rglob('.git') if p.is_dir() and not p.is_symlink()})
    git_repos=[]
    for i,repo in enumerate(repos):
        if not repo.resolve().is_relative_to(ROOT):raise RuntimeError('Dépôt Git hors projet')
        bundle=f'git/repo-{i}.bundle';(dest/'git').mkdir(exist_ok=True)
        command(['git','-C',str(repo),'bundle','create',str(dest/bundle),'--all'])
        git_repos.append({'path':str(repo.relative_to(ROOT)),'bundle':bundle})
    (dest/'source/rag-environment.lock.txt').write_bytes(command([str(ROOT/'.runtime/rag-venv/bin/python'),'-m','pip','freeze']))
    for filename in ['package.json','package-lock.json']:
        copy_file(ROOT/'.runtime/paperclip-cli'/filename,dest/'source/runtime-install/paperclip'/filename)
    volume=dest/'n8n-files.tar.gz'
    with volume.open('wb') as f:command(['docker','exec','ai-company-lab-n8n-1','tar','-C','/home/node/.n8n','-czf','-','.'],stdout=f)
    # SQLite online backup includes committed WAL pages, unlike copying phoenix.db alone.
    temp='/tmp/'+RUN+'.sqlite'
    code="import sqlite3; a=sqlite3.connect('file:/data/phoenix.db?mode=ro',uri=True); b=sqlite3.connect("+repr(temp)+"); a.backup(b); b.close(); a.close()"
    command(['docker','exec','ai-company-lab-phoenix-1','python','-c',code])
    command(['docker','cp','ai-company-lab-phoenix-1:'+temp,str(dest/'databases/phoenix.sqlite')])
    command(['docker','exec','ai-company-lab-phoenix-1','python','-c','import os; os.unlink('+repr(temp)+')'])
    metadata={'images':IMAGES,'primary_paperclip_backup_engine':'pg_dump_18','git_repos':git_repos,'active_workflows_at_capture':active,
              'lab_agents':{a['id']:a['status'] for a in agents},
              'critical_tasks':[{k:task[k] for k in ['id','identifier','status']} for task in [http('http://127.0.0.1:3100/api/issues/'+iid) for iid in (['16136464-503a-4ee9-96fb-861dbca845c4','b35cf130-5b36-4f4f-a2b6-b9c57faeeb4e','cc90a8ac-8bed-4383-b28b-44f736dd2307'] if HISTORIC else [])]],
              'paperclip_backup':{k:backup[k] for k in ['startedAt','finishedAt','durationMs']},
              'n8n_counts':n8n_counts,'assistant':assistant,'metier':metier,'company_id':COMPANY,
              'qdrant':[],'aliases':http('http://127.0.0.1:6333/aliases')['result']['aliases'],
              'ollama_models':[{k:x[k] for k in ['name','digest','size']} for x in http('http://127.0.0.1:11434/api/tags')['models']],
              'codex_claude_login_sessions_included':False,'notes':'Instantanés cohérents par moteur ; pas de transaction globale entre services.'}
    for i,item in enumerate(http('http://127.0.0.1:6333/collections')['result']['collections']):
        name=item['name'];url='http://127.0.0.1:6333/collections/'+urllib.parse.quote(name,safe='')
        snap=http(url+'/snapshots',{})['result'];file=f'qdrant/collection-{i}.snapshot'
        (dest/'qdrant').mkdir(exist_ok=True)
        with urllib.request.urlopen(url+'/snapshots/'+urllib.parse.quote(snap['name'],safe=''),timeout=120) as response,(dest/file).open('wb') as f:shutil.copyfileobj(response,f)
        points=[];offset=None
        while True:
            body={'limit':256,'with_payload':True,'with_vector':True}
            if offset is not None:body['offset']=offset
            data=http(url+'/points/scroll',body)['result'];points.extend(data['points']);offset=data.get('next_page_offset')
            if offset is None:break
        pointfile=f'qdrant/points-{i}.json';(dest/pointfile).write_text(json.dumps(points))
        metadata['qdrant'].append({'name':name,'snapshot':file,'points_file':pointfile,'point_count':len(points)})
    (dest/'metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
    hashes={str(p.relative_to(dest)):digest(p) for p in dest.rglob('*') if p.is_file()}
    (dest/'manifest.json').write_text(json.dumps({'files':hashes,'created_at':dt.datetime.now(dt.timezone.utc).isoformat()},indent=2))
    return metadata


def container(name,image,pg=None,extra=None):
    full=NETWORK+'-'+name
    args=['docker','run','-d','--name',full,'--label',LABEL,'--network','none' if pg else NETWORK]
    if pg:
        env=WORK/(name+'.env');env.write_text('POSTGRES_PASSWORD='+secrets.token_urlsafe(32)+'\nPOSTGRES_DB='+pg+'\n')
        args+=['--env-file',str(env),'--tmpfs','/var/lib/postgresql' if pg=='paperclip' else '/var/lib/postgresql/data']
    args+=(extra or [])+[image]
    command(args);owned.append(full)
    info=json.loads(command(['docker','inspect',full]))[0]
    if info['HostConfig']['PortBindings']:raise RuntimeError('Port exposé dans la restauration')
    return full


def wait_pg(name,db):
    for _ in range(60):
        # The image's temporary initialization server listens only on a Unix socket.
        # TCP readiness waits for the final server after that temporary server stops.
        r=subprocess.run(['docker','exec',name,'pg_isready','-h','127.0.0.1','-U','postgres','-d',db],capture_output=True)
        if r.returncode==0:return
        time.sleep(.5)
    raise RuntimeError('Moteur de restauration non prêt')


def restore(data,metadata):
    global network_created
    # L'archive fait foi : elle peut venir d'une autre instance que cette machine.
    company=metadata.get('company_id',instance.HISTORIC['company_id'])
    historic=company==instance.HISTORIC['company_id']
    print('Restauration dans les moteurs isolés…',flush=True)
    command(['docker','network','create','--internal','--label',LABEL,NETWORK]);network_created=True
    pg18=container('paperclip',IMAGES['paperclip_postgres'],pg='paperclip');wait_pg(pg18,'paperclip')
    if (data/'databases/paperclip.dump').exists():
        command(['docker','cp',str(data/'databases/paperclip.dump'),pg18+':/tmp/paperclip.dump'])
        command(['docker','exec',pg18,'pg_restore','-U','postgres','-d','paperclip','--no-owner','--no-acl','--exit-on-error','/tmp/paperclip.dump'])
    else:
        with gzip.open(data/'databases/paperclip.sql.gz','rb') as f:
            command(['docker','exec','-i',pg18,'psql','-U','postgres','-d','paperclip','-v','ON_ERROR_STOP=1'],input=f.read())
    query="SELECT count(*) FROM issues WHERE id IN ('1f00a49a-8481-48f7-ba49-659622a8aafb','6d983dbf-7ee7-4a4c-b601-d4ba3afa0e66') AND status='done';"
    count=int(command(['docker','exec',pg18,'psql','-U','postgres','-d','paperclip','-At','-c',query]))
    if historic and count!=2:raise RuntimeError('Missions approuvées non retrouvées')
    agent_states=json.loads(command(['docker','exec',pg18,'psql','-U','postgres','-d','paperclip','-At','-c',"SELECT coalesce(json_object_agg(id,status),'{}') FROM agents WHERE company_id='"+company+"';"]))
    verify_agent_states(agent_states,metadata.get('lab_agents'))
    lab_paused=sum(status=='paused' for status in agent_states.values())
    for task in metadata.get('critical_tasks',[]):
        from uuid import UUID
        iid=str(UUID(task['id']))
        status=command(['docker','exec',pg18,'psql','-U','postgres','-d','paperclip','-At','-c',"SELECT status FROM issues WHERE id='"+iid+"';"]).decode().strip()
        if status!=task['status']:raise RuntimeError('État mission différent après restauration')
    if 'metier' in metadata:  # archives d'avant novembre 2026 : pas de données métier
        report['checks']['metier']=sauvegarde_metier.verifier(data,metadata['metier']);save()
    report['checks']['paperclip']={'approved_tasks_done':count,'lab_agents_paused':lab_paused,'agent_states_verified':agent_states,'current_tasks_verified':metadata.get('critical_tasks',[])};save()
    pg16=container('n8n',IMAGES['postgres_n8n'],pg='n8n');wait_pg(pg16,'n8n')
    command(['docker','cp',str(data/'databases/n8n.dump'),pg16+':/tmp/n8n.dump'])
    command(['docker','exec',pg16,'pg_restore','-U','postgres','-d','n8n','--no-owner','--no-acl','--exit-on-error','/tmp/n8n.dump'])
    counts={t:int(sql_n8n('SELECT count(*) FROM '+t+';',pg16,True)) for t in metadata['n8n_counts']}
    if counts!=metadata['n8n_counts']:raise RuntimeError('Comptages n8n différents')
    restored_active=json.loads(sql_n8n("SELECT coalesce(json_agg(id),'[]') FROM workflow_entity WHERE active=true;",pg16,True))
    if set(restored_active)!=set(metadata.get('active_workflows_at_capture',[])):raise RuntimeError('État des workflows différent de la capture')
    sql_n8n('UPDATE workflow_entity SET active=false WHERE active=true;',pg16,True)
    credentials=sql_n8n('SELECT coalesce(json_agg(t),\'[]\') FROM (SELECT id,data FROM credentials_entity) t;',pg16,True)
    (data/'restored-credentials.json').write_text(credentials)
    cipher_code=r'''const fs=require('fs'),path=require('path'),assert=require('assert');
const base=path.dirname(require.resolve('/usr/local/lib/node_modules/n8n/node_modules/n8n-core'));
const {Cipher}=require(path.join(base,'encryption/cipher.js'));
const env=Object.fromEntries(fs.readFileSync('/backup/secrets/infra.env','utf8').split(/\r?\n/).filter(x=>x.includes('=')&&!x.startsWith('#')).map(x=>{let i=x.indexOf('=');return [x.slice(0,i),x.slice(i+1).replace(/^['"]|['"]$/g,'')]}));
const cipher=new Cipher({encryptionKey:env.N8N_ENCRYPTION_KEY});let count=0,matched=0;
for(const r of JSON.parse(fs.readFileSync('/backup/restored-credentials.json','utf8'))){
 assert(!r.data.includes(':'),'Prefixed credential format requires a separate key-provider test');
 const value=JSON.parse(cipher.decryptWithInstanceKey(r.data));count++;
 if(r.id==='9gvoSHZyhP7K2YIj'){if(value.value!==fs.readFileSync('/backup/secrets/rag-token','utf8').trim())throw Error('Restored RAG token mismatch');matched++;}
 if(r.id==='Q8nChainAuth001AB'){if(value.value!==fs.readFileSync('/backup/secrets/coordination-token','utf8').trim())throw Error('Restored coordination token mismatch');matched++;}
}assert.equal(matched,2);console.log(JSON.stringify({decrypted_credentials:count,restored_local_tokens_matched:matched}));'''
    check=json.loads(command(['docker','run','--rm','--network','none','--mount',f'type=bind,source={data},target=/backup,readonly','--entrypoint','node',IMAGES['n8n'],'-e',cipher_code]))
    if check['decrypted_credentials']!=counts['credentials_entity']:raise RuntimeError('Identifiants non récupérables')
    (data/'restored-credentials.json').unlink()
    # The volume archive is extracted only into the private test area.
    with tarfile.open(data/'n8n-files.tar.gz','r:gz') as archive:archive.extractall(WORK/'n8n-volume-restored',filter='data')
    report['checks']['n8n']={'counts':counts,**check,'active_workflows':0,'original_active_workflows':restored_active};save()
    for i,repo in enumerate(metadata.get('git_repos',[])):
        target=WORK/('git-check-'+str(i))
        command(['git','clone','--bare',str(data/repo['bundle']),str(target)])
        command(['git','-C',str(target),'fsck','--full'])
    jobs=list((data/'runtime-state/missions/jobs').glob('*.json'))
    report['checks']['mission_state']={'jobs':len(jobs),'states':[json.loads(p.read_text())['status'] for p in jobs],
        'contexts_configured':(data/'source/contexts').is_dir(),'git_histories_verified':len(metadata.get('git_repos',[]))}
    report['checks']['assistant_state']=verify_assistant(data/'runtime-state/assistant',metadata.get('assistant'));save()
    q=container('qdrant',IMAGES['qdrant'])
    qcode=r'''const fs=require('fs'),assert=require('assert');(async()=>{
 const base='http://'+process.argv[1]+':6333';for(let i=0;i<80;i++){try{if((await fetch(base+'/readyz')).ok)break;}catch{}await new Promise(r=>setTimeout(r,500));}
 async function call(path,body){const r=await fetch(base+path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});if(!r.ok)throw Error('Qdrant restore request failed');return (await r.json()).result;}
 const m=JSON.parse(fs.readFileSync('/backup/metadata.json','utf8'));let total=0;
 for(const c of m.qdrant){const form=new FormData();form.append('snapshot',new Blob([fs.readFileSync('/backup/'+c.snapshot)]),'restore.snapshot');
 const r=await fetch(base+'/collections/'+encodeURIComponent(c.name)+'/snapshots/upload?priority=snapshot&wait=true',{method:'POST',body:form});assert(r.ok,'Snapshot upload failed');
 const points=[];let offset;do{let p=await call('/collections/'+encodeURIComponent(c.name)+'/points/scroll',{limit:256,with_payload:true,with_vector:true,...(offset?{offset}:{})});points.push(...p.points);offset=p.next_page_offset;}while(offset);
 const expected=JSON.parse(fs.readFileSync('/backup/'+c.points_file,'utf8'));const sort=a=>a.sort((x,y)=>String(x.id).localeCompare(String(y.id)));assert.deepStrictEqual(sort(points),sort(expected));total+=points.length;
 if(points.length){const found=await call('/collections/'+encodeURIComponent(c.name)+'/points/query',{query:points[0].vector,limit:1});assert.equal(found.points[0].id,points[0].id);}}
 if(m.aliases.length)await call('/collections/aliases',{actions:m.aliases.map(a=>({create_alias:a}))});
 assert.deepStrictEqual((await call('/aliases')).aliases,m.aliases);console.log(JSON.stringify({collections:m.qdrant.length,points:total,aliases:m.aliases.length,query_match:true}));
})().catch(()=>{process.stderr.write('Qdrant restore validation failed\n');process.exitCode=1});'''
    check=json.loads(command(['docker','run','--rm','--network',NETWORK,'--mount',f'type=bind,source={data},target=/backup,readonly','--entrypoint','node',IMAGES['n8n'],'-e',qcode,q]))
    report['checks']['qdrant']=check;save()
    sqlite_code="import sqlite3,json; c=sqlite3.connect('file:/backup/databases/phoenix.sqlite?mode=ro&immutable=1',uri=True); assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; print(json.dumps({'integrity':'ok','spans':c.execute('SELECT count(*) FROM spans').fetchone()[0],'traces':c.execute('SELECT count(*) FROM traces').fetchone()[0]}))"
    check=json.loads(command(['docker','run','--rm','--network','none','--mount',f'type=bind,source={data},target=/backup,readonly','--entrypoint','python',IMAGES['phoenix'],'-c',sqlite_code]))
    if historic and check['spans']<8:raise RuntimeError('Traces Phoenix absentes')
    report['checks']['phoenix']=check;save()


def cleanup():
    for name in reversed(owned):
        info=json.loads(command(['docker','inspect',name]))[0]
        if info['Config']['Labels'].get('ai-company.restore')!=RUN:raise RuntimeError('Ressource non possédée')
        command(['docker','rm','-f','-v',name])
    if network_created:command(['docker','network','rm',NETWORK])


def main():
    global STATE
    parser=argparse.ArgumentParser();parser.add_argument('--archive',type=Path,help='Tester seulement une archive existante, sans contacter les applications sources.')
    parser.add_argument('--report',type=Path,default=STATE)
    parser.add_argument('--test-id',default='RESTORE-001')
    parser.add_argument('--export-config',type=Path,help='Exporter la configuration documentaire vérifiée dans un nouveau dossier privé de candidats, sans activation.')
    args=parser.parse_args()
    STATE=args.report.resolve();report['test_id']=args.test_id
    os.umask(0o077);WORK.mkdir(mode=0o700,parents=True)
    started=time.monotonic();report['started_at']=dt.datetime.now(dt.timezone.utc).isoformat();save()
    try:
        if args.archive:
            sealed=args.archive.resolve()
            if not sealed.is_file():raise RuntimeError('Archive absente')
            report.update(from_existing_archive=True,source_applications_contacted=False)
        else:
            backupdir=ROOT/'backups'/('lab-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+RUN)
            backupdir.mkdir(mode=0o700)
            capture_dir=WORK/'capture';capture_dir.mkdir()
            metadata=capture(capture_dir);report['capture_seconds']=round(time.monotonic()-started,3);save()
            plain=WORK/'snapshot.tar.gz'
            with tarfile.open(plain,'w:gz') as archive:archive.add(capture_dir,arcname='data')
            if not KEY.exists():
                fd=os.open(KEY,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32))
            if KEY.is_symlink() or KEY.stat().st_mode & 0o077:raise RuntimeError('Permissions de clé insuffisantes')
            sealed=backupdir/'snapshot.tar.enc'
            command(['node',str(ROOT/'ops/backup-crypto.cjs'),'encrypt',str(plain),str(sealed),str(KEY)])
            shutil.rmtree(capture_dir);plain.unlink()
        if KEY.is_symlink() or KEY.stat().st_mode & 0o077:raise RuntimeError('Permissions de clé insuffisantes')
        decrypted=WORK/'authenticated.tar.gz'
        command(['node',str(ROOT/'ops/backup-crypto.cjs'),'decrypt',str(sealed),str(decrypted),str(KEY)])
        with tarfile.open(decrypted,'r:gz') as archive:archive.extractall(WORK/'restored',filter='data')
        data=WORK/'restored/data';manifest=json.loads((data/'manifest.json').read_text())
        metadata=json.loads((data/'metadata.json').read_text())
        if metadata['images']!=IMAGES:raise RuntimeError('Images de restauration différentes du paquet approuvé')
        if not all(digest(data/name)==value for name,value in manifest['files'].items()):raise RuntimeError('Empreintes restaurées différentes')
        report.update(archive_path=str(sealed),archive_sha256=digest(sealed),encrypted_bytes=sealed.stat().st_size,
                      restored_files_verified=len(manifest['files']),encryption='AES-256-GCM',encryption_key_separate=True,
                      component_snapshot_notes=metadata['notes'])
        report['snapshot_manifest_at']=manifest['created_at']
        restore_start=time.monotonic();restore(data,metadata)
        report['restore_seconds']=round(time.monotonic()-restore_start,3)
        if args.export_config:
            base=ROOT/'.runtime/restore-candidates';base.mkdir(mode=0o700,exist_ok=True)
            target=args.export_config.absolute();safe(target,base)
            target.mkdir(mode=0o700,parents=False,exist_ok=False)
            cfg=json.loads((data/'source/coordination/missions-config.json').read_text())
            copy_file(data/'source/coordination/missions-config.json',target/'archived-config.json')
            floorfile=data/'runtime-state/missions/withdrawal-floor.json'
            archived_floor=json.loads(floorfile.read_text()) if floorfile.exists() else {'schema':1,'withdrawn_sources':[]}
            if archived_floor.get('schema')!=1:raise ValueError('Garde-fou archivé invalide')
            from coordination.restore_policy import records
            records(archived_floor.get('withdrawn_sources'))
            (target/'archived-withdrawal-floor.json').write_text(json.dumps(archived_floor,ensure_ascii=False,indent=2)+'\n')
            (target/'receipt.json').write_text(json.dumps({'schema':1,'status':'UNRECONCILED_DO_NOT_ACTIVATE',
                'source_config_sha256':config_digest(cfg),'archive_sha256':report['archive_sha256'],
                'archived_floor_sha256':config_digest(archived_floor),
                'application_runtimes_started':False,'activation_allowed':False},indent=2)+'\n')
            report['configuration_export']={'path':str(target),'activation_allowed':False,'status':'UNRECONCILED_DO_NOT_ACTIVATE'}
        report['status']='PASS_DATA_RESTORE';save()
    except Exception as exc:
        report.update(status='FAILED',error_type=type(exc).__name__,error=str(exc));save()
        if (WORK/'command-error.log').exists():copy_file(WORK/'command-error.log',ROOT/'.runtime'/(RUN+'-diagnostic.log'))
        print('Arrêt : '+type(exc).__name__+' ; vérifier le rapport de recette.',flush=True)
        raise
    finally:
        cleanup();report['test_resources_removed']=True
        # No unencrypted backup payload remains in the temporary workspace.
        shutil.rmtree(WORK);report['temporary_plaintext_removed']=True
        report['total_seconds']=round(time.monotonic()-started,3);save()
    print(json.dumps({'status':report['status'],'archive':report['archive_path'],'checks':report['checks']},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
