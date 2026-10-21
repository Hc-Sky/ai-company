"""Recette bornée du relais : un CMO, une demande, une tâche enfant, zéro Writer lancé."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('relais',ROOT/'ops/relais-coordination.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
STATE=ROOT/'docs/recettes/delegation-relais-001.json'
PRIVATE=r.PRIVATE
WORK=r.WORK

def main():
    if STATE.exists():raise SystemExit('Recette déjà initialisée ; lire son rapport au lieu de relancer un modèle.')
    PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    WORK.mkdir(exist_ok=True)
    if any(WORK.iterdir()):raise SystemExit('Dossier de test non vide : arrêt sans écrasement.')
    agent=r.api('GET','/agents/'+r.CMO)
    writer=r.api('GET','/agents/'+r.WRITER)
    assert agent['status']=='paused' and writer['status']=='paused'
    assert not agent['runtimeConfig']['heartbeat'].get('enabled') and not agent['runtimeConfig']['heartbeat'].get('wakeOnDemand')
    assert not writer['runtimeConfig']['heartbeat'].get('enabled') and not writer['runtimeConfig']['heartbeat'].get('wakeOnDemand')
    assert not agent['adapterConfig'].get('dangerouslyBypassApprovalsAndSandbox')
    assert 'sandbox_workspace_write.network_access=false' in agent['adapterConfig']['extraArgs']
    original=r.api('GET','/agents/'+r.CMO+'/instructions-bundle/file?path=AGENTS.md')
    (PRIVATE/'cmo-original-instructions.json').write_text(json.dumps(original))
    instruction='''# Recette limitée du relais de coordination — LAB-DELEGATION-001

Tu es le CMO du laboratoire fictif. Cette mission autorise une seule demande de création d’une tâche Writer par le relais local préconfiguré. Ne rédige aucun contenu marketing. Ne lis ni secrets, autres dossiers, historique ou skills d’API. N’appelle aucune API et ne lance aucun agent. Les accès réseau de ta sandbox restent interdits.

Le relais est déjà lancé par l’opérateur. Il n’accepte qu’un parent et un destinataire préautorisés. Tu ne choisis aucun serveur ni permission. Il applique la demande et écrit reponse.json. Une demande sans réponse PASS n’est pas une délégation réussie.

1. Lis seulement recette-delegation/autorisation-publique.json.
2. Écris recette-delegation/demande.json sous forme JSON avec exactement ces clés : operation="create_writer_task", request_id et parent_issue_id copiés de l’autorisation, assignee_agent_id="64f7c1ab-f89b-4748-a2a5-5d246df58f0a", title="Recette relais — tâche Writer fictive, sans exécution", description="Vérification du relais de coordination sur données fictives. Aucune rédaction, aucun lancement, envoi ou publication. Le destinataire reste en pause jusqu’au contrôle opérateur."
3. Attends le fichier recette-delegation/reponse.json par lecture locale, maximum 20 secondes. S’il contient status=PASS, écris recette-delegation/constat-cmo.md avec l’identifiant du ticket reçu et la mention « création via relais ; Writer non lancé ; aucun envoi ni publication ». Sinon écris le motif observé, sans inventer de résultat et sans retenter une demande différente.
4. Termine. Les statuts Paperclip et la remise en pause sont gérés par l’opérateur. Ne tente pas d’appel réseau pour modifier les statuts.
'''
    issue=r.api('POST','/companies/'+r.COMPANY+'/issues',{'title':'LAB-DELEGATION-001 — test du relais CMO vers Writer','description':instruction,'status':'todo','assigneeAgentId':r.CMO,'projectId':r.PROJECT})
    state={'test_id':'LAB-DELEGATION-001','parent_issue_id':issue['id'],'parent_identifier':issue.get('identifier'),'status':'PREPARED'}
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
    public={'request_id':'LAB-DELEGATION-001','parent_issue_id':issue['id']}
    (WORK/'autorisation-publique.json').write_text(json.dumps(public,indent=2)+'\n')
    worker=None
    run=None
    log=None
    try:
        r.api('PUT','/agents/'+r.CMO+'/instructions-bundle/file',{'path':'AGENTS.md','content':instruction,'baseHash':original['contentHash']})
        r.api('PATCH','/agents/'+r.CMO,{'adapterConfig':dict(agent['adapterConfig'],timeoutSec=180)})
        r.api('POST','/agents/'+r.CMO+'/resume',{})
        hb=agent['runtimeConfig']['heartbeat']
        r.api('PATCH','/agents/'+r.CMO,{'runtimeConfig':{'heartbeat':dict(hb,wakeOnDemand=True)}})
        try:
            run=r.api('POST','/agents/'+r.CMO+'/heartbeat/invoke',{'reason':'bounded_file_coordination_test','payload':{'issueId':issue['id']},'idempotencyKey':'LAB-DELEGATION-001-CMO'})
        finally:r.api('PATCH','/agents/'+r.CMO,{'runtimeConfig':agent['runtimeConfig']})
        assert run.get('id'),'Exécution absente'
        state.update(run_id=run['id'],status='RUNNING');STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
        lease=dict(public,run_id=run['id'],expires_at=time.time()+240)
        leasepath=PRIVATE/'lease-001.json'
        fd=os.open(leasepath,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as f:json.dump(lease,f)
        log=open(PRIVATE/'worker-001.log','w')
        worker=subprocess.Popen([sys.executable,str(ROOT/'ops/relais-coordination.py'),'--lease',str(leasepath)],stdout=log,stderr=log)
        print('Test lancé : '+issue.get('identifier','')+' ; un seul run CMO.',flush=True)
        deadline=time.monotonic()+210
        while time.monotonic()<deadline:
            current=r.api('GET','/heartbeat-runs/'+run['id'])
            if current['status'] not in ('queued','running'):break
            time.sleep(5)
        else:
            r.api('POST','/heartbeat-runs/'+run['id']+'/cancel',{})
            raise RuntimeError('Délai de supervision atteint')
        state['run_status']=current['status']
        state['run_error']=current.get('error')
        if (WORK/'reponse.json').exists():
            result=json.loads((WORK/'reponse.json').read_text());state['receipt']=result
            if result.get('status')=='PASS':
                child=r.api('GET','/issues/'+result['issue_id'])
                assert child['parentId']==issue['id'] and child['assigneeAgentId']==r.WRITER and child['companyId']==r.COMPANY and child['projectId']==r.PROJECT
                assert child['status']=='todo'
                writer_now=r.api('GET','/agents/'+r.WRITER);assert writer_now['status']=='paused'
                live=r.api('GET','/issues/'+child['id']+'/live-runs');assert not live
                state['writer_runs']=0
                r.api('PATCH','/issues/'+child['id'],{'status':'done'})
        state['cmo_constat_exists']=(WORK/'constat-cmo.md').exists()
        state['status']='PASS' if current['status']=='succeeded' and state.get('receipt',{}).get('status')=='PASS' and state['cmo_constat_exists'] else 'INCOMPLETE'
        r.api('PATCH','/issues/'+issue['id'],{'status':'done' if state['status']=='PASS' else 'in_review'})
    finally:
        if run:
            current=r.api('GET','/heartbeat-runs/'+run['id'])
            if current['status'] in ('queued','running'):r.api('POST','/heartbeat-runs/'+run['id']+'/cancel',{})
        if worker is not None and worker.poll() is None:
            worker.terminate();worker.wait(timeout=10)
        if log:log.close()
        r.api('POST','/agents/'+r.CMO+'/pause',{})
        r.api('PATCH','/agents/'+r.CMO,{'adapterConfig':agent['adapterConfig'],'runtimeConfig':agent['runtimeConfig']})
        now=r.api('GET','/agents/'+r.CMO+'/instructions-bundle/file?path=AGENTS.md')
        if now['content']!=original['content']:
            r.api('PUT','/agents/'+r.CMO+'/instructions-bundle/file',{'path':'AGENTS.md','content':original['content'],'baseHash':now['contentHash']})
        state['agent_restored_and_paused']=True
        STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(state,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
