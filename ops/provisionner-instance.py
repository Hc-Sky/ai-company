"""Créer sur une machine neuve l'entreprise Paperclip, les agents et la routine n8n. Relançable sans doublon."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import instance

API='http://127.0.0.1:3100/api'
N8N='ai-company-lab-n8n-1'
WORKFLOW='infra/workflows/missions-reutilisables.json'
WORKFLOW_ID='ReusableMissions001'
CREDENTIAL={'id':'Q8nChainAuth001AB','name':'LAB — coordination campagne locale','type':'httpHeaderAuth'}
# Mêmes garde-fous que le laboratoire historique : réseau des commandes coupé, aucun contournement du bac à sable.
# Dans la configuration de base : Paperclip fusionne les PATCH, une surcharge temporaire resterait sinon après la restauration.
MOTEUR={'model':'gpt-6.1-sol','modelReasoningEffort':'low'}
EXTRA_ARGS=['--sandbox','workspace-write','-c','approval_policy="never"','-c','sandbox_workspace_write.network_access=false']
COMPANY_NAME='Atelier'
PROJECT_NAME='Missions — boîte de réception'
AGENTS=[('CEO','CEO IA','ceo','Direction','agents/CEO.md'),
        ('CMO','CMO IA','cmo','CMO IA','agents/CMO.md'),
        ('WRITER','Content Writer IA','general','Content Writer IA','agents/WRITER.md'),
        ('QA','QA et Brand Reviewer','qa','QA et Brand Reviewer','agents/QA.md'),
        ('RESEARCH','Recherche concurrentielle IA','researcher','Spécialiste des benchmarks documentaires','agents/missions/RESEARCH.md')]

def api(method,path,body=None):
    request=urllib.request.Request(API+path,data=json.dumps(body).encode() if body is not None else None,method=method,
                                   headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:3100'})
    with urllib.request.urlopen(request,timeout=30) as response:
        text=response.read()
    return json.loads(text) if text else None

def agent_payload(role,name,kind,title,profile,codex,reports_to):
    return {'name':name,'role':kind,'title':title,'reportsTo':reports_to,'adapterType':'codex_local',
            'adapterConfig':{'cwd':str(ROOT/'projects'),'engine':'cli','command':codex,'graceSec':10,'timeoutSec':120,
                             'extraArgs':EXTRA_ARGS,'dangerouslyBypassApprovalsAndSandbox':False,**MOTEUR},
            'runtimeConfig':{'heartbeat':{'enabled':False,'intervalSec':0,'wakeOnDemand':False,'maxConcurrentRuns':1}},
            'instructionsBundle':{'entryFile':'AGENTS.md','files':{'AGENTS.md':(ROOT/profile).read_text()}}}

def write_instance(current):
    tmp=instance.FILE.with_suffix('.tmp')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f:json.dump(current,f,indent=2)
    os.replace(tmp,instance.FILE)

def provision_paperclip(codex):
    if instance.FILE.exists():
        print('Instance déjà créée : conservée.');return
    companies=api('GET','/companies')
    if any(c['id']==instance.HISTORIC['company_id'] for c in companies):
        print('Laboratoire historique détecté : aucune création.');return
    # Une création interrompue est reprise, jamais dupliquée : instance.json n'est écrit qu'à la fin.
    company=next((c for c in companies if c['name']==COMPANY_NAME),None) or api('POST','/companies',{'name':COMPANY_NAME,'budgetMonthlyCents':0})
    cid=company['id']
    project=next((p for p in api('GET','/companies/'+cid+'/projects') if p['name']==PROJECT_NAME),None) or api('POST','/companies/'+cid+'/projects',{'name':PROJECT_NAME,'status':'in_progress'})
    existing={a['name']:a for a in api('GET','/companies/'+cid+'/agents')}
    ids={};head=None
    # La création directe n'existe que sans approbation ; la règle est rétablie même en cas d'échec.
    api('PATCH','/companies/'+cid,{'requireBoardApprovalForNewAgents':False})
    try:
        for role,name,kind,title,profile in AGENTS:
            agent=existing.get(name) or api('POST','/companies/'+cid+'/agents',agent_payload(role,name,kind,title,profile,codex,head))
            ids[role]=agent['id']
            head=head or agent['id']
            if agent.get('status')!='paused':api('POST','/agents/'+agent['id']+'/pause',{})
    finally:api('PATCH','/companies/'+cid,{'requireBoardApprovalForNewAgents':True})
    write_instance({'company_id':cid,'inbox_project_id':project['id'],'campaign_project_id':project['id'],'agents':ids,'codex_bin':codex})
    print('Entreprise et '+str(len(ids))+' agents prêts, en pause.')

def n8n(*args,**kwargs):
    return subprocess.run(['docker','exec',*kwargs.pop('options',[]),N8N,*args],check=True,capture_output=True,text=True,**kwargs)

def n8n_file(path,content,*command):
    """Le contenu passe par l'entrée standard : jamais dans les arguments, et le fichier appartient à n8n."""
    n8n('sh','-c','umask 077; cat > '+path,options=['-i'],input=content)
    try:n8n(*command,'--input='+path)
    finally:n8n('rm','-f',path)

def provision_n8n():
    if WORKFLOW_ID not in n8n('n8n','list:workflow').stdout:
        token=(ROOT/'.runtime/n8n-chain/token').read_text().strip()
        n8n_file('/tmp/atelier-cred.json',json.dumps([{**CREDENTIAL,'data':{'name':'x-chain-token','value':token}}]),'n8n','import:credentials')
        n8n_file('/tmp/atelier-workflow.json',(ROOT/WORKFLOW).read_text(),'n8n','import:workflow')
        print('Routine n8n importée.')
    if WORKFLOW_ID in n8n('n8n','list:workflow','--active=true','--onlyId').stdout:
        print('Routine n8n déjà active : conservée.');return
    n8n('n8n','publish:workflow','--id='+WORKFLOW_ID)
    subprocess.run(['docker','restart',N8N],check=True,capture_output=True)
    for _ in range(90):
        try:
            with urllib.request.urlopen('http://127.0.0.1:5678/healthz',timeout=2):break
        except OSError:time.sleep(1)
    else:raise SystemExit('n8n ne répond pas après son redémarrage.')
    print('Routine n8n activée.')

def main():
    sys.path.insert(0,str(ROOT/'ops'))
    from installer import find_codex
    codex=find_codex()
    if not codex:raise SystemExit('Codex introuvable.')
    os.umask(0o077)
    try:provision_paperclip(codex)
    except urllib.error.HTTPError as exc:
        raise SystemExit('Paperclip a refusé la création ('+str(exc.code)+') : '+exc.read().decode()[:300])
    provision_n8n()

if __name__=='__main__':main()
