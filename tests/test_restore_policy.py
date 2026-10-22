import copy
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from coordination import restore_policy as p
from rag import catalogues as c

def cfg():return {'company_id':'lab','inbox_project_id':'inbox','contexts':{'a':{'catalogue':'a'}},'catalogues':{'a':{'collection':'a'}}}
def entry(context='a',doc='A'):return {'context':context,'doc_id':doc,'reason':'fixture'}

class RestorePolicyTests(unittest.TestCase):
    def test_current_and_archived_withdrawals_are_both_preserved(self):
        old=cfg();old['withdrawn_sources']=[entry(doc='OLD')];now=cfg();now['withdrawn_sources']=[entry(doc='NEW')]
        result,summary=p.reconcile(old,now,[entry(doc='FLOOR')])
        self.assertEqual({x['doc_id'] for x in result['withdrawn_sources']},{'OLD','NEW','FLOOR'})
        self.assertFalse(summary['activation_allowed']);self.assertNotIn('withdrawn_sources',cfg())

    def test_preparation_preserves_inputs_and_cannot_enable_retired_context(self):
        old=cfg();old['contexts']['retired']={'catalogue':'old'};old['catalogues']['old']={}
        now=cfg();now['contexts']['a']['enabled']=False
        saved=copy.deepcopy(old);result,_=p.reconcile(old,now)
        self.assertFalse(result['contexts']['a']['enabled']);self.assertFalse(result['contexts']['retired']['enabled']);self.assertFalse(result['catalogues']['old']['enabled']);self.assertEqual(old,saved)

    def test_wrong_company_or_inbox_is_refused(self):
        for key in ['company_id','inbox_project_id']:
            now=cfg();now[key]='other'
            with self.assertRaises(ValueError):p.reconcile(cfg(),now)

    def test_malformed_duplicate_registry_is_refused(self):
        for value in [None,{},[entry(),entry()],[{'context':'a'}]]:
            now=cfg();now['withdrawn_sources']=value
            with self.assertRaises(ValueError):p.reconcile(cfg(),now)

    def test_changed_plan_or_current_registry_requires_new_preview(self):
        old=cfg();now=cfg();plan=p.make_plan(old,now,[])
        changed=copy.deepcopy(plan);changed['summary']['activation_allowed']=True
        with self.assertRaises(ValueError):p.verify_preparation(changed,old,now,[])
        now['withdrawn_sources']=[entry()]
        with self.assertRaises(ValueError):p.verify_preparation(plan,old,now,[])

    def test_local_floor_detects_rollback_and_is_monotone(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p.preserve_floor(root,[entry()]);p.preserve_floor(root,[])
            self.assertEqual(p.read_floor(root),[entry()])
            with self.assertRaisesRegex(ValueError,'antérieure'):p.check_floor(root,cfg())
            now=cfg();now['withdrawn_sources']=[entry()];p.check_floor(root,now)

    def test_rollback_is_blocked_before_loading_documents(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);p.preserve_floor(root,[entry()])
            with self.assertRaisesRegex(ValueError,'antérieure'):c.load(root,cfg(),'a')

    def test_corrupt_floor_is_not_treated_as_empty(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);path=p.floor_path(root);path.parent.mkdir(parents=True);path.write_text('{}')
            with self.assertRaises(ValueError):p.read_floor(root)

    def test_symlinked_floor_is_refused(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);path=p.floor_path(root);path.parent.mkdir(parents=True);target=root/'elsewhere';target.write_text('{}');path.symlink_to(target)
            with self.assertRaises(ValueError):p.read_floor(root)

    def test_offline_command_never_overwrites_active_configuration(self):
        spec=importlib.util.spec_from_file_location('reconcile',Path(__file__).resolve().parents[1]/'ops/reconcilier-restauration.py')
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();folder=root/'.runtime/restore-candidates/fixture';folder.mkdir(parents=True)
            old=cfg();now=cfg();now['withdrawn_sources']=[entry()]
            current=root/'current.json';current.write_text(json.dumps(now));before=current.read_bytes()
            archived_floor={'schema':1,'withdrawn_sources':[]}
            (folder/'archived-withdrawal-floor.json').write_text(json.dumps(archived_floor))
            (folder/'archived-config.json').write_text(json.dumps(old));(folder/'receipt.json').write_text(json.dumps({'schema':1,'source_config_sha256':p.digest(old),'archived_floor_sha256':p.digest(archived_floor),'activation_allowed':False}))
            with patch.object(mod,'ROOT',root):
                mod.prepare(folder,current);out=mod.prepare(folder,current,True)
                self.assertFalse(out['activation_allowed']);self.assertEqual(current.read_bytes(),before)
                self.assertEqual(json.loads((folder/'reconciled-config.json').read_text())['withdrawn_sources'],[entry()])
                mod.prepare(folder,current,True)

if __name__=='__main__':unittest.main()
