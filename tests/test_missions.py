import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from coordination import missions as m

IID='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
CFG={'company_id':'company','inbox_project_id':'inbox','max_pending_plans':3,'contexts':{'la-belle-table':{'name':'La Belle Table'}}}
def issue():return {'id':IID,'identifier':'LAB-TEST','companyId':'company','projectId':'inbox','title':'Comparer les délais','description':'Entreprise : La Belle Table\nComparer les délais documentés.','status':'backlog','parentId':None,'assigneeAgentId':None}
def dump(path,data):path.write_text(json.dumps(data))

class MissionTests(unittest.TestCase):
    def setUp(self):
        # Unit tests must not depend on the live operator maintenance window.
        guard=patch.object(m,'maintenance',return_value=False);guard.start();self.addCleanup(guard.stop)

    def test_context_required_and_unknown_company_not_guessed(self):
        self.assertEqual(m.select_context(issue(),CFG),'la-belle-table')
        for text in ['Comparer des outils','Entreprise : PY\nAnalyser mon activité']:
            i=issue();i['description']=text
            with self.assertRaises(ValueError):m.select_context(i,CFG)

    def test_disabled_context_cannot_start_but_alias_is_supported(self):
        cfg=copy.deepcopy(CFG);cfg['contexts']['laboratoire']={'name':'Laboratoire','aliases':['Lab']}
        i=issue();i['description']='Contexte : LAB\nExpliquer le socle.'
        self.assertEqual(m.select_context(i,cfg),'laboratoire')
        cfg['contexts']['laboratoire']['enabled']=False
        with self.assertRaises(ValueError):m.select_context(i,cfg)

    def test_fingerprint_changes_only_when_user_brief_changes(self):
        a=issue();b=copy.deepcopy(a);b.update(status='in_review',assigneeUserId='local-board')
        self.assertEqual(m.fingerprint(a),m.fingerprint(b))
        b['description']+=' Nouvelle demande';self.assertNotEqual(m.fingerprint(a),m.fingerprint(b))

    def test_unauthenticated_or_command_payload_never_dispatches(self):
        client=TestClient(m.app)
        with patch.object(m,'tick') as tick:
            self.assertEqual(client.post('/tick',json={}).status_code,401)
            with patch.object(m,'authenticate'):
                self.assertEqual(client.post('/tick',json={'command':'arbitrary'}).status_code,422)
            tick.assert_not_called()

    def test_paths_and_ids_cannot_escape(self):
        with self.assertRaises(ValueError):m.uuid('../outside')
        with TemporaryDirectory() as tmp:
            root=Path(tmp);inside=root/'in';inside.mkdir();outside=root/'secret';outside.write_text('private')
            (inside/'linked').symlink_to(outside)
            for path in [outside,inside/'linked']:
                with self.assertRaises(ValueError):m.within(path,inside)

    def test_plan_cannot_select_unknown_sources_or_permissions(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'execution').mkdir();dump(folder/'sources-manifest.json',{'documents':[{'doc_id':'DOC-1'}]})
            good={'type':'analyse','summary':'Comparer','deliverables':['Synthèse'],'source_ids':['DOC-1'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False}
            with patch.object(m,'work',return_value=folder):
                dump(folder/'execution/cadrage.json',good);m.plan({})
                for key,value in [('source_ids',['SECRET']),('publication_authorized',True),('team',['SHELL']),('missing_information',['Donnée nécessaire']),('command','run')]:
                    bad={**good,key:value};dump(folder/'execution/cadrage.json',bad)
                    with self.assertRaises(ValueError):m.plan({})

    def test_no_execution_without_acceptance_and_no_stale_plan(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'execution').mkdir()
            for name in ['execution/cadrage.json','execution/cadrage.md','inputs.json']:(folder/name).write_text('frozen')
            job={'plan_sha256':m.sha(folder/'execution/cadrage.json'),'plan_markdown_sha256':m.sha(folder/'execution/cadrage.md'),'inputs_sha256':m.sha(folder/'inputs.json'),'context':'x'}
            with patch.object(m,'current_issue'),patch.object(m,'current_knowledge'),patch.object(m,'work',return_value=folder),patch.object(m,'plan',return_value={'ready':True}),patch.object(m,'interaction',return_value={'status':'pending'}):
                with self.assertRaises(ValueError):m.check_launch(job)
                (folder/'execution/cadrage.md').write_text('changed')
                with patch.object(m,'interaction',return_value={'status':'accepted'}):
                    with self.assertRaises(ValueError):m.check_launch(job)

    def test_changed_or_closed_brief_blocks_execution(self):
        original=issue();job={'issue_id':IID,'brief_sha256':m.fingerprint(original)}
        for updates in [{'description':'changed'},{'status':'done'},{'projectId':'other'},{'companyId':'other'}]:
            with patch.object(m,'config',return_value=CFG),patch.object(m,'api',return_value={**original,**updates}):
                with self.assertRaises(ValueError):m.current_issue(job)

    def test_uncertain_dispatch_is_not_automatically_replayed(self):
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir();i=issue();calls=[]
            job={'issue_id':IID,'identifier':'LAB-TEST','version':1,'brief_sha256':m.fingerprint(i),'context':'x','status':'PREPARING'}
            def fail(*args,**kwargs):calls.append(args);raise OSError('simulated')
            with patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs),patch.object(m,'config',return_value=CFG),patch.object(m,'api',return_value=[i]):
                with self.assertRaises(OSError):m.claim(job,'frame',spawn=fail)
                self.assertEqual(json.loads(m.path_for(IID).read_text())['status'],'DISPATCH_FAILED_REQUIRES_REVIEW')
                self.assertEqual(m.tick(spawn=fail)['status'],'idle')
                self.assertEqual(len(calls),1)

    def test_intake_ignores_children_other_projects_and_foreign_company(self):
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir();i=issue();rows=[{**i,'parentId':'parent'},{**i,'projectId':'other'},{**i,'companyId':'other'}]
            with patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs),patch.object(m,'config',return_value=CFG),patch.object(m,'api',return_value=rows):
                result=m.tick(spawn=lambda *a,**k:self.fail('Unexpected dispatch'))
                self.assertEqual(result['status'],'idle')

    def test_rejected_launch_does_not_start_production(self):
        job={'issue_id':IID,'status':'AWAITING_LAUNCH'}
        with patch.object(m,'current_issue'),patch.object(m,'interaction',return_value={'status':'rejected'}),patch.object(m,'save'),patch.object(m,'comment'):
            self.assertIsNone(m.reconcile(job));self.assertEqual(job['status'],'PLAN_REJECTED')

    def test_result_acceptance_is_bound_to_reviewed_digest(self):
        job={'issue_id':IID,'status':'AWAITING_RESULT','reviewed_report_sha256':'approved'}
        with patch.object(m,'current_issue'),patch.object(m,'interaction',return_value={'status':'accepted'}),patch.object(m,'save'),patch.object(m,'comment'),patch.object(m,'validate_result',return_value={'verdict':'PASS','report_sha256':'changed'}):
            self.assertIsNone(m.reconcile(job));self.assertEqual(job['status'],'REVIEW_REQUIRED')

    def test_failed_closure_is_not_marked_approved_and_can_be_reconciled(self):
        job={'issue_id':IID,'status':'AWAITING_RESULT','reviewed_report_sha256':'approved'}
        with patch.object(m,'current_issue'),patch.object(m,'interaction',return_value={'status':'accepted'}),patch.object(m,'save') as save,patch.object(m,'validate_result',return_value={'verdict':'PASS','report_sha256':'approved'}),patch.object(m,'api',side_effect=OSError('temporary unavailable')):
            with self.assertRaises(OSError):m.reconcile(job)
            self.assertEqual(job['status'],'AWAITING_RESULT');save.assert_not_called()
        closed={**issue(),'status':'done'}
        with patch.object(m,'api',return_value=closed),patch.object(m,'config',return_value=CFG):
            self.assertEqual(m.current_issue({'issue_id':IID,'brief_sha256':m.fingerprint(closed)},allow_done=True)['status'],'done')

    def test_concurrent_dispatcher_does_not_spawn(self):
        import fcntl
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir()
            with open(private/'dispatch.lock','a') as lock,patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs):
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                self.assertEqual(m.tick(spawn=lambda *a,**k:self.fail('Duplicate dispatch'))['status'],'busy')

    def test_new_version_never_reuses_old_launch_confirmation(self):
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir();old=issue();new=copy.deepcopy(old);new['description']+=' Nouveau livrable.'
            previous={'issue_id':IID,'identifier':'LAB-TEST','version':1,'brief_sha256':m.fingerprint(old),'status':'AWAITING_LAUNCH','launch_interaction_id':'old-accepted-card'}
            dump(jobs/(IID+'.json'),previous)
            process=type('Process',(),{'pid':999999,'poll':lambda self:None})()
            with patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs),patch.object(m,'config',return_value=CFG),patch.object(m,'api',return_value=[new]),patch.object(m,'reconcile',return_value=None),patch.object(m,'sources'):
                result=m.tick(spawn=lambda *a,**k:process)
                current=json.loads((jobs/(IID+'.json')).read_text())
                self.assertEqual(result['phase'],'frame');self.assertEqual(current['version'],2)
                self.assertNotIn('launch_interaction_id',current)
                self.assertTrue((private/IID/'version-1.json').exists())
            m.CHILDREN.pop(process.pid,None)

    def test_truncated_list_description_is_replaced_by_full_issue_before_fingerprint(self):
        with TemporaryDirectory() as tmp:
            private=Path(tmp);jobs=private/'jobs';jobs.mkdir();full=issue();full['description']+=' x'*700
            listing={**full,'description':full['description'][:1200],'descriptionTruncated':True};claimed=[]
            def api(method,path,data=None):return full if path=='/issues/'+IID else [listing]
            with patch.object(m,'PRIVATE',private),patch.object(m,'JOBS',jobs),patch.object(m,'config',return_value=CFG),patch.object(m,'api',side_effect=api),patch.object(m,'sources'),patch.object(m,'claim',side_effect=lambda job,phase,spawn:claimed.append(copy.deepcopy(job))):
                m.tick();self.assertEqual(claimed[0]['brief_sha256'],m.fingerprint(full));self.assertNotEqual(claimed[0]['brief_sha256'],m.fingerprint(listing))

if __name__=='__main__':unittest.main()
