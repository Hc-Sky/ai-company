import copy
from datetime import datetime,timezone
import json
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch
from rag import catalogues as c
from coordination import retention as r

class RetentionTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        folder=self.root/'projects/source';(folder/'sources').mkdir(parents=True)
        self.source=folder/'sources/A.md';self.source.write_text('Témoin non confidentiel')
        self.row={'doc_id':'A','path':'sources/A.md','url':'local:test','version':'1','sha256':c.sha(self.source),'classification':'user_provided','observed_date':datetime.now(timezone.utc).date().isoformat()}
        self.manifest=folder/'sources-manifest.json';self.manifest.write_text(json.dumps({'documents':[self.row]}))
        self.cfg={'contexts':{'a':{'name':'A','catalogue':'a'}},'catalogues':{'a':{'manifest':str(self.manifest.relative_to(self.root)),'manifest_sha256':c.sha(self.manifest),'collection':'fixture_a','classification':'user_provided','max_age_days':30}}}
        self.path=self.root/'config.json';self.path.write_text(json.dumps(self.cfg))

    def test_preview_is_read_only_and_does_not_claim_erasure(self):
        before=self.path.read_bytes();p=r.plan(self.root,self.cfg,'a','A')
        self.assertEqual(self.path.read_bytes(),before);self.assertFalse(p['inventory']['physical_erasure_complete']);self.assertTrue(self.source.exists())

    def test_already_missing_source_can_still_be_withdrawn(self):
        self.source.unlink();p=r.plan(self.root,self.cfg,'a','A')
        self.assertEqual(p['inventory']['known_source_copies'][0]['integrity'],'missing')
        self.assertEqual(r.apply(self.root,self.path,p)['status'],'WITHDRAWN_FOR_FUTURE_USE')

    def test_modified_source_can_be_withdrawn_without_trusting_its_content(self):
        self.source.write_text('changed');p=r.plan(self.root,self.cfg,'a','A')
        self.assertEqual(p['inventory']['source_sha256'],self.row['sha256'])
        self.assertEqual(p['inventory']['known_source_copies'][0]['integrity'],'modified')
        r.apply(self.root,self.path,p)

    def test_disabled_context_can_be_withdrawn_without_enabling_it(self):
        self.cfg['contexts']['a']['enabled']=False;self.path.write_text(json.dumps(self.cfg))
        p=r.plan(self.root,self.cfg,'a','A');r.apply(self.root,self.path,p)
        self.assertFalse(json.loads(self.path.read_text())['contexts']['a']['enabled'])

    def test_withdrawal_blocks_existing_jobs_without_deleting_files(self):
        job={'context':'a','knowledge_binding':c.binding(self.cfg,'a')}
        p=r.plan(self.root,self.cfg,'a','A');result=r.apply(self.root,self.path,p)
        updated=json.loads(self.path.read_text())
        with self.assertRaisesRegex(ValueError,'retirée'):c.bound(self.root,updated,job)
        self.assertEqual(result['copies_deleted'],0);self.assertTrue(self.source.is_file())

    def test_withdrawal_is_idempotent(self):
        p=r.plan(self.root,self.cfg,'a','A');r.apply(self.root,self.path,p);before=self.path.read_bytes()
        self.assertEqual(r.apply(self.root,self.path,p)['status'],'ALREADY_WITHDRAWN')
        self.assertEqual(before,self.path.read_bytes())

    def test_changed_config_refuses_old_plan(self):
        p=r.plan(self.root,self.cfg,'a','A');self.path.write_text(json.dumps({**self.cfg,'changed':True}));before=self.path.read_bytes()
        with self.assertRaises(ValueError):r.apply(self.root,self.path,p)
        self.assertEqual(before,self.path.read_bytes())

    def test_modified_plan_is_refused(self):
        p=r.plan(self.root,self.cfg,'a','A');p['inventory']['doc_id']='B'
        with self.assertRaisesRegex(ValueError,'Plan modifié'):r.apply(self.root,self.path,p)

    def test_new_copy_after_preview_requires_new_plan(self):
        p=r.plan(self.root,self.cfg,'a','A')
        folder=self.root/'projects/missions/cccccccc-cccc-4ccc-8ccc-cccccccccccc-v1';(folder/'sources').mkdir(parents=True)
        (folder/'sources/A.md').write_text(self.source.read_text());(folder/'sources-manifest.json').write_text(json.dumps({'documents':[self.row]}))
        with self.assertRaisesRegex(ValueError,'Copies ou références'):r.apply(self.root,self.path,p)

    def test_linked_mission_copy_is_never_followed(self):
        folder=self.root/'projects/missions/cccccccc-cccc-4ccc-8ccc-cccccccccccc-v1';(folder/'sources').mkdir(parents=True)
        (folder/'sources/A.md').symlink_to(self.source)
        (folder/'sources-manifest.json').write_text(json.dumps({'documents':[self.row]}))
        with self.assertRaises(ValueError):r.plan(self.root,self.cfg,'a','A')

    def test_same_id_other_context_does_not_withdraw_unrelated_context(self):
        cfg=copy.deepcopy(self.cfg);cfg['contexts']['b']={'name':'B','catalogue':'a'};cfg['withdrawn_sources']=[{'context':'b','doc_id':'A'}]
        c.load(self.root,cfg,'a')
        with self.assertRaises(ValueError):c.load(self.root,cfg,'b')

    def test_new_hash_or_version_does_not_silently_reauthorize_id(self):
        p=r.plan(self.root,self.cfg,'a','A');r.apply(self.root,self.path,p);cfg=json.loads(self.path.read_text())
        self.source.write_text('Nouvelle version');self.row.update(sha256=c.sha(self.source),version='2')
        self.manifest.write_text(json.dumps({'documents':[self.row]}));cfg['catalogues']['a']['manifest_sha256']=c.sha(self.manifest)
        with self.assertRaisesRegex(ValueError,'retirée'):c.load(self.root,cfg,'a')

    def test_invalid_registry_refuses_retrieval_before_embedding(self):
        cfg=copy.deepcopy(self.cfg);cfg['withdrawn_sources']='invalid'
        with self.assertRaisesRegex(ValueError,'Registre'):c.load(self.root,cfg,'a')

    def test_no_generation_or_index_query_after_withdrawal(self):
        cfg=copy.deepcopy(self.cfg);cfg['withdrawn_sources']=[{'context':'a','doc_id':'A'}]
        job={'context':'a','knowledge_binding':c.binding(cfg,'a')};q=Mock()
        with patch.object(c,'embed') as embed:
            with self.assertRaises(ValueError):c.retrieve(self.root,cfg,job,'test',q,Mock())
            q.scroll.assert_not_called();embed.assert_not_called()

    def command(self):
        spec=importlib.util.spec_from_file_location('withdrawal',Path(__file__).resolve().parents[1]/'ops/retirer-source.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

    def test_command_cannot_apply_outside_maintenance(self):
        module=self.command()
        with patch.object(module,'ROOT',self.root),patch.object(module,'maintenance',return_value=False),patch('sys.argv',['retirer-source','--apply','nonexistent']),patch.object(r,'apply') as apply:
            with self.assertRaisesRegex(ValueError,'maintenance'):module.main()
            apply.assert_not_called()

    def test_command_refuses_live_runs_before_mutation(self):
        module=self.command();private=self.root/'.runtime/missions';plans=private/'withdrawal-plans';plans.mkdir(parents=True)
        plan=r.plan(self.root,self.cfg,'a','A');path=plans/'test.json';path.write_text(json.dumps(plan))
        def api(method,url):return [{'id':'live-run'}] if 'live-runs' in url else [{'status':'paused'}]
        with patch.object(module,'ROOT',self.root),patch.object(module,'maintenance',return_value=True),patch.object(module.m,'PRIVATE',private),patch.object(module.m,'JOBS',private/'jobs'),patch.object(module.m,'config',return_value={**self.cfg,'company_id':'fixture'}),patch.object(module.m,'api',side_effect=api),patch('sys.argv',['retirer-source','--apply',str(path)]),patch.object(r,'apply') as apply:
            with self.assertRaisesRegex(ValueError,'Agents à arrêter'):module.main()
            apply.assert_not_called()

    def test_crash_after_floor_write_keeps_old_config_blocked(self):
        from coordination import restore_policy as policy
        plan=r.plan(self.root,self.cfg,'a','A');before=self.path.read_bytes();original=policy.atomic_new_or_replace
        def interrupted(path,data):original(path,data);raise RuntimeError('simulated interruption after durable denial')
        with patch.object(policy,'atomic_new_or_replace',side_effect=interrupted):
            with self.assertRaises(RuntimeError):r.apply(self.root,self.path,plan)
        self.assertEqual(self.path.read_bytes(),before)
        with self.assertRaisesRegex(ValueError,'antérieure'):c.load(self.root,self.cfg,'a')

if __name__=='__main__':unittest.main()
