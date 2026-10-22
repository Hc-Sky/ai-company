import copy
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from coordination import dialogue as d,missions as m

CFG={'contexts':{'laboratoire':{'name':'Laboratoire'},'lbt':{'name':'La Belle Table'},'py':{'name':'PY','enabled':False}}}
def job():return {'issue_id':'cccccccc-cccc-4ccc-8ccc-cccccccccccc','identifier':'LAB-TEST','version':1,'context':'laboratoire','steps':{}}
def waiting(purpose='clarify'):
    j=job();d.ask(j,['Quel destinataire ?'],Mock(return_value={'id':'card'}),Mock(),purpose,CFG);return j
def card(j):return {'id':'card','issueId':j['issue_id'],'kind':'ask_user_questions','status':'answered','resolvedByUserId':'local-board','resolvedByAgentId':None,'result':{'answers':[{'questionId':'q1','optionIds':[],'otherText':'Une présentation interne, une page pour les dirigeants.'}]}}

class DialogueTests(unittest.TestCase):
    def test_natural_context_and_ambiguity(self):
        def select(*args):raise AssertionError('No technical context line required')
        self.assertEqual(d.natural_context({'title':'Présentation La Belle Table','description':'Préparer une synthèse'},CFG,select,m.normalized),'lbt')
        self.assertIsNone(d.natural_context({'title':'Présentation','description':'Une synthèse'},CFG,select,m.normalized))
        with self.assertRaises(ValueError):d.natural_context({'title':'Présentation PY','description':'Une synthèse'},CFG,select,m.normalized)

    def test_native_questions_are_human_only_without_wakeup(self):
        api=Mock(return_value={'id':'card'});j=job();d.ask(j,['Quel destinataire ?'],api,Mock())
        payload=api.call_args.args[2];self.assertEqual(payload['resolverPolicy'],'human_only');self.assertEqual(payload['continuationPolicy'],'none')
        self.assertEqual(j['status'],'AWAITING_INFORMATION')

    def test_pending_answers_never_start_work(self):
        j=waiting();self.assertIsNone(d.consume(j,{'id':'card','status':'pending'},CFG));self.assertIsNone(j['dialogue'][0]['answers'])

    def test_answer_is_preserved_and_only_returns_clarify_phase(self):
        j=waiting();self.assertEqual(d.consume(j,card(j),CFG),'clarify')
        self.assertIn('dirigeants',d.transcript(j));self.assertNotIn('launch_interaction_id',j)
        with self.assertRaises(ValueError):d.consume(j,card(j),CFG)

    def test_agent_or_foreign_response_refused(self):
        for change in [{'resolvedByUserId':None,'resolvedByAgentId':'agent'},{'issueId':'foreign'},{'id':'old-card'}]:
            j=waiting();c=card(j);c.update(change)
            with self.assertRaises(ValueError):d.consume(j,c,CFG)

    def test_incomplete_duplicate_oversized_or_expired_answers_refused(self):
        j=waiting();c=card(j)
        for result in [{'answers':[]},{'answers':c['result']['answers']*2},{'answers':[{'questionId':'q1','otherText':'x'*2001,'optionIds':[]}]},{**c['result'],'outcome':'skipped'}]:
            with self.assertRaises(ValueError):d.consume(copy.deepcopy(j),{**c,'result':result},CFG)

    def test_context_selection_does_not_enable_disabled_context(self):
        j=waiting('context');c=card(j);c['result']['answers']=[{'questionId':'context','optionIds':['laboratoire']}]
        self.assertEqual(d.consume(j,c,CFG),'frame');self.assertEqual(j['context'],'laboratoire')
        j=waiting('context');c['result']['answers'][0]['optionIds']=['py']
        with self.assertRaises(ValueError):d.consume(j,c,CFG)

    def test_question_round_and_question_count_are_bounded(self):
        j=waiting();j['dialogue'][0]['answers']=[];j['dialogue'].append(copy.deepcopy(j['dialogue'][0]))
        with self.assertRaises(ValueError):d.ask(j,['Encore une question ?'],Mock(),Mock())
        for qs in [[],['x']*2,['a','b','c','d']]:
            with self.assertRaises(ValueError):d.ask(job(),qs,Mock(),Mock())

    def test_cancelled_questions_stop_without_relaunch(self):
        j=waiting();c=card(j);c['status']='withdrawn';self.assertIsNone(d.consume(j,c,CFG));self.assertEqual(j['status'],'INFORMATION_DECLINED')

    def test_reconcile_checks_current_brief_and_knowledge_before_clarify(self):
        j=waiting()
        with patch.object(m,'current_issue'),patch.object(m,'interaction',return_value=card(j)),patch.object(m,'config',return_value=CFG),patch.object(m,'sources'),patch.object(m,'current_knowledge') as bound,patch.object(m,'save'):
            self.assertEqual(m.reconcile(j),'clarify');bound.assert_called_once()

    def test_changed_brief_does_not_consume_old_answer(self):
        j=waiting()
        with patch.object(m,'current_issue',side_effect=ValueError('Demande modifiée')),patch.object(m,'interaction') as interaction,patch.object(m,'save'),patch.object(m,'comment'):
            self.assertIsNone(m.reconcile(j));interaction.assert_not_called();self.assertEqual(j['status'],'REVIEW_REQUIRED')

    def test_vague_intake_asks_context_before_any_model_dispatch(self):
        cfg={**CFG,'company_id':'company','inbox_project_id':'inbox','max_pending_plans':3}
        issue={'id':job()['issue_id'],'identifier':'LAB-TEST','companyId':'company','projectId':'inbox','title':'Préparer une synthèse','description':'Aide-moi à présenter le projet.','status':'backlog'}
        def api(method,path,data=None):return [issue] if method=='GET' else {'id':'card'}
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir()
            with patch.object(m,'maintenance',return_value=False),patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs),patch.object(m,'config',return_value=cfg),patch.object(m,'api',side_effect=api),patch.object(m,'sources') as sources:
                result=m.tick(spawn=lambda *a,**k:self.fail('No model dispatch'))
                saved=json.loads((jobs/(issue['id']+'.json')).read_text())
                self.assertEqual(result['status'],'waiting_for_information');self.assertEqual(saved['status'],'AWAITING_INFORMATION');sources.assert_not_called()

    def test_clarification_instructions_use_answers_and_original_role(self):
        import importlib.util
        path=Path(__file__).resolve().parents[1]/'ops/executer-mission.py';spec=importlib.util.spec_from_file_location('dialogue_worker_test',path);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        j=waiting();d.consume(j,card(j),CFG)
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'profils').mkdir();(folder/'profils/CMO.md').write_text('Profil de cadrage adapté')
            with patch.object(worker.m,'work',return_value=folder):
                text=worker.instructions(j,'CMO_CLARIFY_1')
                self.assertIn('dirigeants',text);self.assertIn('Profil de cadrage adapté',text);self.assertIn('Ne pas redemander',text)

    def test_launcher_routes_clarification_to_cmo_before_any_configuration(self):
        import importlib.util
        path=Path(__file__).resolve().parents[1]/'ops/tester-chaine-complete.py';spec=importlib.util.spec_from_file_location('dialogue_launch_test',path);chain=importlib.util.module_from_spec(spec);spec.loader.exec_module(chain)
        chain.state={'steps':{}}
        with patch.object(chain.r,'api',side_effect=RuntimeError('stop before configuration')) as api:
            with self.assertRaisesRegex(RuntimeError,'stop before configuration'):chain._launch('CMO_CLARIFY_1',{'id':'task'})
            api.assert_called_once_with('GET','/agents/'+chain.AGENTS['CMO'])

    def test_only_framing_may_replace_the_unaccepted_plan(self):
        import importlib.util
        path=Path(__file__).resolve().parents[1]/'ops/executer-mission.py';spec=importlib.util.spec_from_file_location('dialogue_reframe_test',path);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        for stage in ['CMO_CLARIFY_1','WRITER']:
            with self.subTest(stage=stage),TemporaryDirectory() as tmp:
                folder=Path(tmp);out=folder/'execution';out.mkdir()
                for name in ['cadrage.json','cadrage.md','livrable.md']:(out/name).write_text('original')
                j=job();j.update(plan_sha256=m.sha(out/'cadrage.json'),plan_markdown_sha256=m.sha(out/'cadrage.md'))
                def launch(*args):
                    (out/'cadrage.md').write_text('cadrage reformulé')
                    j['steps'][stage]={'run_id':'fixture','status':'succeeded','usage':{'inputTokens':10,'outputTokens':2}}
                with patch.object(worker,'maintenance',return_value=False),patch.object(worker.m,'current_issue'),patch.object(worker,'check_inputs'),patch.object(worker.isolation,'probe'),patch.object(worker.m,'work',return_value=folder),patch.object(worker.m,'save'),patch.object(worker.m,'comment'),patch.object(worker.m,'api'),patch.object(worker.c,'launch',side_effect=launch):
                    if stage=='WRITER':
                        with self.assertRaisesRegex(ValueError,'Cadrage accepté'):worker.run_stage(j,stage,{'id':'task','identifier':'LAB-TASK'})
                    else:worker.run_stage(j,stage,{'id':'task','identifier':'LAB-TASK'})

    def test_automatic_question_answer_reframe_path_with_model_outputs_as_fixtures(self):
        import importlib.util
        path=Path(__file__).resolve().parents[1]/'ops/executer-mission.py';spec=importlib.util.spec_from_file_location('dialogue_flow_test',path);worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        j=job();stages=[]
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);out=folder/'execution';out.mkdir();(folder/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))
            def run_stage(job,stage,task):
                stages.append(stage);ready=stage!='CMO'
                data={'type':'contenu','summary':'Note pour les dirigeants' if ready else 'Destinataire à préciser','deliverables':['Note'],'source_ids':['DOC'],'team':m.TEAM,'ready':ready,'missing_information':[] if ready else ['Quel destinataire ?'],'publication_authorized':False}
                (out/'cadrage.json').write_text(json.dumps(data));(out/'cadrage.md').write_text(data['summary'])
                job['steps'][stage]={'run_id':'fixture-'+stage,'status':'succeeded','usage':{'inputTokens':10,'outputTokens':2}}
            with patch.object(worker,'prepare'),patch.object(worker,'acquire_web'),patch.object(worker,'configure'),patch.object(worker,'check_inputs'),patch.object(worker,'child',return_value={'id':'task','identifier':'LAB-TASK'}),patch.object(worker,'run_stage',side_effect=run_stage),patch.object(worker.c,'update'),patch.object(worker.m,'work',return_value=folder),patch.object(worker.m,'api',return_value={'id':'card'}) as api,patch.object(worker.m,'save'),patch.object(worker.m,'comment'):
                worker.frame(j);self.assertEqual(j['status'],'AWAITING_INFORMATION');self.assertNotIn('launch_interaction_id',j)
                self.assertEqual(d.consume(j,card(j),CFG),'clarify');worker.clarify(j)
                self.assertEqual(j['status'],'AWAITING_LAUNCH');self.assertEqual(stages,['CMO','CMO_CLARIFY_1'])
                self.assertTrue((out/'cadrage-avant-echange-1/cadrage.json').exists())
                confirmations=[c.args[2] for c in api.call_args_list if len(c.args)>2 and c.args[2].get('kind')=='request_confirmation']
                self.assertEqual(len(confirmations),1);self.assertEqual(confirmations[0]['resolverPolicy'],'human_only')

if __name__=='__main__':unittest.main()
