import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from coordination import lifecycle as l,missions as m

ROOT=Path(__file__).resolve().parents[1]
def load(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'ops'/file)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
manager=load('manager','gerer-laboratoire.py')
recovery=load('recovery','recuperer-mission.py')

class LifecycleTests(unittest.TestCase):
    def test_pid_reuse_is_not_original_process(self):
        before={'pid':123,'started_at':'before','command':'worker'}
        with patch.object(l,'process_identity',return_value={**before,'started_at':'after'}):
            self.assertFalse(l.same_process(before))
        with patch.object(l,'process_identity',return_value=before):self.assertTrue(l.same_process(before))
        self.assertFalse(l.same_process(None))

    def test_maintenance_blocks_dispatch_before_api(self):
        with TemporaryDirectory() as tmp,patch.object(m,'PRIVATE',Path(tmp)),patch.object(m,'JOBS',Path(tmp)/'jobs'),patch.object(m,'maintenance',return_value=True),patch.object(m,'api') as api,patch.object(m,'claim') as claim:
            self.assertEqual(m.tick()['status'],'maintenance');api.assert_not_called();claim.assert_not_called()

    def test_foreign_service_is_not_owned(self):
        service=manager.SERVICES[-1]
        self.assertFalse(manager.owned(service,{'command':'python -m uvicorn coordination.missions:app'}))
        self.assertFalse(manager.owned(service,{'command':str(ROOT)+'/python -m uvicorn something:app'}))
        self.assertTrue(manager.owned(service,{'command':str(ROOT)+'/.runtime/python -m uvicorn coordination.missions:app'}))

    def test_recovery_refuses_alive_worker_and_approved_job(self):
        with patch.object(recovery,'maintenance',return_value=True),patch.object(recovery,'same_process',return_value=True),patch.object(m,'api') as api:
            with self.assertRaises(ValueError):recovery.recover({'process_identity':{'pid':2}})
            api.assert_not_called()
        with patch.object(recovery,'maintenance',return_value=True),patch.object(recovery,'same_process',return_value=False),patch.object(m,'save') as save:
            with self.assertRaises(ValueError):recovery.recover({'status':'APPROVED'})
            save.assert_not_called()

    def test_stop_worker_does_not_signal_foreign_process(self):
        job={'issue_id':'cccccccc-cccc-4ccc-8ccc-cccccccccccc','phase':'frame','process_identity':{'pid':123,'cwd':str(ROOT),'command':'unrelated program'}}
        with patch.object(recovery,'maintenance',return_value=True),patch.object(recovery,'same_process',return_value=True),patch.object(recovery.os,'kill') as kill:
            with self.assertRaises(ValueError):recovery.stop_worker(job)
            kill.assert_not_called()

    def test_unknown_instruction_is_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);iid='cccccccc-cccc-4ccc-8ccc-cccccccccccc';folder=root/iid/'v1-frame';folder.mkdir(parents=True)
            aid=recovery.AGENTS['CMO'];original={'agent':{'id':aid},'instructions':{'content':'original'}}
            (folder/'CMO-original.json').write_text(json.dumps(original))
            job={'issue_id':iid,'version':1,'phase':'frame','status':'INTERRUPTED_REQUIRES_REVIEW','steps':{'CMO':{'agent_id':aid}}}
            def api(method,path,data=None):
                self.assertEqual(method,'GET')
                return {'content':'changed by operator'} if 'instructions-bundle' in path else {'id':aid}
            with patch.object(m,'PRIVATE',root),patch.object(recovery,'maintenance',return_value=True),patch.object(recovery,'same_process',return_value=False),patch.object(m,'api',side_effect=api),patch.object(m,'save') as save:
                with self.assertRaisesRegex(ValueError,'Instructions modifiées'):recovery.recover(job)
                save.assert_not_called()

if __name__=='__main__':unittest.main()
