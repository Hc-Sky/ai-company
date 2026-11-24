import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from coordination import missions as m,portal as p

IID='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
CARD='dddddddd-dddd-4ddd-8ddd-dddddddddddd'
REQUEST='eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'
CFG={'company_id':'company','inbox_project_id':'inbox','contexts':{'lab':{'name':'Laboratoire'},'private':{'name':'Privé','enabled':False}}}


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(m.app,base_url='http://127.0.0.1:8012')
        self.client.get('/atelier/mission');self.token=self.client.cookies.get(p.COOKIE)
        self.headers={'X-Atelier-Token':self.token,'Origin':'http://127.0.0.1:8012'}
        guards=[patch.object(m,'maintenance',return_value=False),patch.object(m,'config',return_value=CFG)]
        for guard in guards:guard.start();self.addCleanup(guard.stop)

    def issue(self):return {'id':IID,'identifier':'LAB-TEST','title':'Comparer les offres','description':'Contexte : Laboratoire\nComparer les offres disponibles.','companyId':'company','projectId':'inbox','parentId':None,'status':'in_review'}
    def job(self):return {'issue_id':IID,'identifier':'LAB-TEST','version':1,'brief_sha256':m.fingerprint(self.issue()),'status':'AWAITING_LAUNCH','launch_interaction_id':CARD}
    def action(self,**kwargs):return {'card_id':CARD,'version':1,'brief_sha256':m.fingerprint(self.issue()),'action':'accept',**kwargs}

    def test_browser_session_and_origin_required_before_any_api_call(self):
        with patch.object(m,'api') as api:
            self.assertEqual(TestClient(m.app).get('/atelier/api/snapshot').status_code,403)
            self.assertEqual(self.client.post('/atelier/api/missions',json={},headers={**self.headers,'Origin':'https://other.example'}).status_code,403)
            self.assertEqual(self.client.post('/atelier/api/missions',json={},headers={'X-Atelier-Token':self.token}).status_code,403)
            api.assert_not_called()
        response=self.client.get('/atelier/mission')
        self.assertIn('HttpOnly',response.headers['set-cookie']);self.assertIn('SameSite=strict',response.headers['set-cookie'])
        self.assertIn("frame-ancestors 'none'",response.headers['content-security-policy'])
        self.assertEqual(self.client.get('/atelier/assets/secrets.json').status_code,404)
        self.assertEqual(self.client.get('/atelier/assets/Geist-Variable.woff2').status_code,200)

    def test_snapshot_exposes_actual_runs_without_adapter_secrets(self):
        def api(method,path,data=None):
            if path.endswith('/agents'):return [{'id':'agent','name':'Recherche','role':'researcher','status':'paused','adapterConfig':{'secret':'DO_NOT_EXPOSE'}}]
            if path.endswith('/live-runs'):return [{'id':'run','agentId':'agent','status':'running','private':'DO_NOT_EXPOSE'}]
            return [self.issue(),{**self.issue(),'id':'foreign','projectId':'other'}]
        with patch.object(m,'api',side_effect=api),patch.object(p,'job_for',return_value=None):
            response=self.client.get('/atelier/api/snapshot',headers=self.headers)
        self.assertEqual(response.status_code,200);data=response.json()
        self.assertEqual(len(data['missions']),1);self.assertEqual(data['agents'][0]['live_runs'],[{'id':'run','status':'running'}])
        self.assertNotIn('DO_NOT_EXPOSE',response.text);self.assertEqual([x['id'] for x in data['contexts']],['lab'])

    def test_create_is_deduplicated_and_does_not_dispatch_model(self):
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'api',return_value=self.issue()) as api,patch.object(m,'tick') as tick:
            body={'request_id':REQUEST,'description':'Comparer les offres pour préparer une synthèse.','context':'lab'}
            first=self.client.post('/atelier/api/missions',json=body,headers=self.headers)
            second=self.client.post('/atelier/api/missions',json=body,headers=self.headers)
            self.assertEqual(first.status_code,200);self.assertEqual(first.json(),second.json());api.assert_called_once();tick.assert_not_called()
            self.assertTrue(api.call_args.args[2]['description'].startswith('Contexte : Laboratoire'))
            body['description']='Une autre demande avec le même identifiant.'
            self.assertEqual(self.client.post('/atelier/api/missions',json=body,headers=self.headers).status_code,409)

    def test_uncertain_create_never_reposts_and_disabled_context_refused(self):
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'api',side_effect=OSError('uncertain')) as api:
            body={'request_id':REQUEST,'description':'Une demande suffisamment précise pour commencer.'}
            self.assertEqual(self.client.post('/atelier/api/missions',json=body,headers=self.headers).status_code,503)
            self.assertEqual(self.client.post('/atelier/api/missions',json=body,headers=self.headers).status_code,409);api.assert_called_once()
            self.assertEqual(self.client.post('/atelier/api/missions',json={**body,'context':'private'},headers=self.headers).status_code,422)

    def test_foreign_detail_is_not_exposed(self):
        with patch.object(m,'api',return_value={**self.issue(),'projectId':'other'}),patch.object(p,'artifact') as artifact:
            self.assertEqual(self.client.get('/atelier/api/missions/'+IID,headers=self.headers).status_code,404);artifact.assert_not_called()

    def test_stale_version_cannot_accept(self):
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=self.job()),patch.object(m,'api') as api:
            self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(version=2),headers=self.headers).status_code,409);api.assert_not_called()

    def test_changed_brief_and_replaced_card_cannot_accept(self):
        for changed in [True,False]:
            with self.subTest(changed=changed),TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=self.job()),patch.object(m,'current_issue',side_effect=ValueError('Demande modifiée') if changed else None),patch.object(m,'interaction',return_value={'id':CARD,'issueId':IID,'status':'accepted'}),patch.object(m,'api') as api:
                self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(),headers=self.headers).status_code,409);api.assert_not_called()

    def test_result_integrity_is_checked_before_native_accept(self):
        job={**self.job(),'status':'AWAITING_RESULT','result_interaction_id':CARD}
        card={'id':CARD,'issueId':IID,'status':'pending','kind':'request_confirmation','resolverPolicy':'human_only'}
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=job),patch.object(m,'current_issue'),patch.object(m,'current_knowledge'),patch.object(m,'interaction',return_value=card),patch.object(m,'validate_result',side_effect=ValueError('Livrable modifié')),patch.object(m,'api') as api:
            self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(),headers=self.headers).status_code,409);api.assert_not_called()

    def test_answers_are_validated_and_sent_to_native_question(self):
        q={'id':'q1','prompt':'Quel objectif ?','answerMode':'text'}
        job={**self.job(),'status':'AWAITING_INFORMATION','question_interaction_id':CARD,'dialogue':[{'questions':[q]}]}
        card={'id':CARD,'issueId':IID,'status':'pending','kind':'ask_user_questions','resolverPolicy':'human_only'}
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=job),patch.object(m,'current_issue'),patch.object(m,'interaction',side_effect=[card,card,{**card,'status':'answered','resolvedByUserId':'board'}]),patch.object(m,'api') as api:
            self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(action='answer'),headers=self.headers).status_code,409);api.assert_not_called()
            result=self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(action='answer',answers=[{'questionId':'q1','otherText':'Présenter le fonctionnement.'}]),headers=self.headers)
            self.assertEqual(result.status_code,200);self.assertTrue(api.call_args.args[1].endswith('/respond'))

    def test_valid_accept_and_reject_call_only_bound_native_card(self):
        card={'id':CARD,'issueId':IID,'status':'pending','kind':'request_confirmation','resolverPolicy':'human_only'}
        with TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'mission';(folder/'execution').mkdir(parents=True)
            for name in ['cadrage.json','cadrage.md']:(folder/'execution'/name).write_text('frozen')
            (folder/'inputs.json').write_text('frozen')
            job=self.job();job.update(plan_sha256=m.sha(folder/'execution/cadrage.json'),plan_markdown_sha256=m.sha(folder/'execution/cadrage.md'),inputs_sha256=m.sha(folder/'inputs.json'))
            with patch.object(m,'PRIVATE',root),patch.object(m,'work',return_value=folder),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=job),patch.object(m,'current_issue'),patch.object(m,'current_knowledge'),patch.object(m,'interaction',side_effect=[card,{**card,'status':'accepted','resolvedByUserId':'board'},card,{**card,'status':'rejected','resolvedByUserId':'board'}]),patch.object(m,'plan',return_value={'ready':True}),patch.object(m,'reconcile') as reconcile,patch.object(m,'api') as api:
                self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(),headers=self.headers).status_code,200)
                self.assertTrue(api.call_args.args[1].endswith('/'+CARD+'/accept'))
                self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/decision',json=self.action(action='reject'),headers=self.headers).status_code,200)
                self.assertTrue(api.call_args.args[1].endswith('/'+CARD+'/reject'));reconcile.assert_called_once()

    def test_revision_after_rejection_updates_brief_without_model_dispatch(self):
        issue=self.issue();job={**self.job(),'status':'PLAN_REJECTED'};text='Préparer une note plus courte pour les nouveaux arrivants.'
        updated={**issue,'title':text,'description':'Contexte : Laboratoire\n\n'+text,'status':'backlog'}
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=issue),patch.object(p,'job_for',return_value=job),patch.object(m,'api',return_value=updated) as api,patch.object(m,'tick') as tick:
            result=self.client.patch('/atelier/api/missions/'+IID,json={'description':text,'context':'lab','version':1,'brief_sha256':m.fingerprint(issue)},headers=self.headers)
            self.assertEqual(result.status_code,200);self.assertEqual(api.call_args_list[0].args[0],'PATCH');tick.assert_not_called()

    def test_revision_refuses_running_or_stale_mission(self):
        for status,version in [('EXECUTING',1),('PLAN_REJECTED',2)]:
            with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value={**self.job(),'status':status}),patch.object(m,'api') as api:
                result=self.client.patch('/atelier/api/missions/'+IID,json={'description':'Une nouvelle demande suffisamment longue.','version':version,'brief_sha256':m.fingerprint(self.issue())},headers=self.headers)
                self.assertEqual(result.status_code,409);api.assert_not_called()

    def test_chosen_context_is_transmitted_to_cmo_as_an_answer(self):
        job={'dialogue':[{'purpose':'context','questions':[{'id':'context','options':[{'id':'laboratoire','label':'Laboratoire'}]}],'answers':[{'questionId':'context','optionIds':['laboratoire']}]}]}
        self.assertIn('Contexte de travail choisi par l’utilisateur : Laboratoire',m.dialogue.transcript(job))

    def test_missing_usage_is_unknown_and_not_empty_numbers(self):
        job={**self.job(),'status':'PREPARING'}
        with patch.object(p,'native_issue',return_value=self.issue()),patch.object(p,'job_for',return_value=job),patch.object(p,'artifact',return_value=None):
            data=self.client.get('/atelier/api/missions/'+IID,headers=self.headers).json()
        self.assertIsNone(data['usage']);self.assertEqual(data['steps'],[])

    def test_pending_card_outage_does_not_duplicate_mission(self):
        def api(method,path,data=None):
            if path.endswith('/agents') or path.endswith('/live-runs'):return []
            return [self.issue()]
        with patch.object(m,'api',side_effect=api),patch.object(p,'job_for',return_value=self.job()),patch.object(m,'interaction',side_effect=OSError('unavailable')):
            data=self.client.get('/atelier/api/snapshot',headers=self.headers).json()
        self.assertEqual(len(data['missions']),1);self.assertEqual(data['office']['events'],[])

    def test_close_cancels_open_children_and_keeps_the_job(self):
        calls=[];issue=dict(self.issue(),status='in_review')
        def api(method,path,body=None):
            calls.append((method,path,body))
            if path=='/issues/'+IID and method=='GET':return issue
            if 'parentId' in path:return [{'id':'k1','status':'blocked'},{'id':'k2','status':'done'}]
            return {}
        saved=[]
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'api',side_effect=api),patch.object(p,'job_for',return_value=self.job()),patch.object(m,'save',side_effect=saved.append):
            response=self.client.post('/atelier/api/missions/'+IID+'/close',json={},headers=self.headers)
        self.assertEqual(response.status_code,200)
        self.assertIn(('PATCH','/issues/k1',{'status':'cancelled'}),calls)
        self.assertNotIn(('PATCH','/issues/k2',{'status':'cancelled'}),calls)
        self.assertIn(('PATCH','/issues/'+IID,{'status':'cancelled'}),calls)
        self.assertEqual(saved[0]['status'],'DEFERRED_BY_USER')

    def test_close_refuses_running_or_foreign_mission_and_requires_session(self):
        issue=dict(self.issue(),status='in_review')
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'api',return_value=issue) as api,patch.object(p,'job_for',return_value=dict(self.job(),status='EXECUTING')):
            self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/close',json={},headers=self.headers).status_code,409)
            self.assertFalse(any(c.args[0]=='PATCH' for c in api.call_args_list))
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'api',return_value=dict(issue,companyId='autre')) as api,patch.object(p,'job_for',return_value=None):
            self.assertEqual(self.client.post('/atelier/api/missions/'+IID+'/close',json={},headers=self.headers).status_code,404)
            self.assertFalse(any(c.args[0]=='PATCH' for c in api.call_args_list))
        self.assertIn(self.client.post('/atelier/api/missions/'+IID+'/close',json={}).status_code,{401,403})

    def test_mission_page_is_served_with_a_session(self):
        response=self.client.get('/atelier/mission?nouveau=1')
        self.assertEqual(response.status_code,200);self.assertIn('stage-result',response.text)

    def test_agent_activity_keeps_messages_and_never_exposes_raw_commands(self):
        lines=[
            {'item':{'type':'agent_message','text':'Je lis le cadrage.'},'type':'item.completed'},
            {'item':{'type':'command_execution','command':"/bin/zsh -lc 'cat brief.md sources/CTX-ABC.md'"},'type':'item.started'},
            {'item':{'type':'command_execution','command':"/bin/zsh -lc \"cat > execution/livrable.md <<'EOF' SECRET DU DOCUMENT EOF\""},'type':'item.started'},
            {'item':{'type':'command_execution','command':"/bin/zsh -lc 'cat brief.md'",'aggregated_output':'sortie privée'},'type':'item.completed'},
        ]
        log='\n'.join(json.dumps({'stream':'stdout','chunk':json.dumps(l)+'\n'}) for l in lines)+'\nnon json\n'+json.dumps({'stream':'stderr','chunk':'erreur'})
        items=p.run_activity(log)
        self.assertEqual([i['kind'] for i in items],['message','action','action'])
        self.assertEqual(items[2]['text'],'Écrit livrable.md')
        self.assertTrue(items[1]['text'].startswith('Lit brief.md'))
        self.assertNotIn('SECRET',json.dumps(items));self.assertNotIn('sortie privée',json.dumps(items));self.assertNotIn('CTX-ABC',json.dumps(items))

    def test_agent_activity_refuses_foreign_agent_and_requires_session(self):
        with patch.object(m,'api',return_value={'companyId':'autre'}):
            self.assertEqual(self.client.get('/atelier/api/agents/'+IID+'/activity',headers=self.headers).status_code,404)
        self.assertIn(self.client.get('/atelier/api/agents/'+IID+'/activity').status_code,{401,403})

    def test_upstream_outage_is_explicit(self):
        with patch.object(m,'api',side_effect=OSError('offline')):
            self.assertEqual(self.client.get('/atelier/api/snapshot',headers=self.headers).status_code,503)


if __name__=='__main__':unittest.main()
