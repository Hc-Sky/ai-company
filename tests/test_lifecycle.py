import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch,Mock
from coordination import lifecycle as l,missions as m

ROOT=Path(__file__).resolve().parents[1]
def load(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'ops'/file)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
manager=load('manager','gerer-laboratoire.py')
recovery=load('recovery','recuperer-mission.py')

class LifecycleTests(unittest.TestCase):
    def test_running_apps_are_not_opened_again(self):
        with patch.object(manager,'docker_ready',return_value=True),patch.object(manager,'healthy',return_value=True),patch.object(manager,'open_app') as launch:
            manager.dependencies();launch.assert_not_called()

    @patch.object(manager,'MACOS',True)
    def test_missing_docker_is_opened_then_waited_for(self):
        with patch.object(manager,'docker_ready',return_value=False),patch.object(manager,'healthy',return_value=True),patch.object(manager,'open_app') as launch,patch.object(manager,'wait_ready') as wait:
            manager.dependencies();launch.assert_called_once_with('/Applications/Docker.app')
            self.assertEqual(wait.call_args.args[1],'Docker Desktop')

    @patch.object(manager,'MACOS',True)
    def test_missing_ollama_is_opened_then_waited_for(self):
        with patch.object(manager,'docker_ready',return_value=True),patch.object(manager,'healthy',return_value=False),patch.object(manager,'listener',return_value=None),patch.object(manager,'open_app') as launch,patch.object(manager,'wait_ready') as wait:
            manager.dependencies();launch.assert_called_once_with('/Applications/Ollama.app')
            self.assertEqual(wait.call_args.args[1],'Ollama')

    @patch.object(manager,'MACOS',True)
    def test_foreign_ollama_port_is_not_overwritten(self):
        with patch.object(manager,'docker_ready',return_value=True),patch.object(manager,'healthy',return_value=False),patch.object(manager,'listener',return_value={'pid':123}),patch.object(manager,'open_app') as launch:
            with self.assertRaisesRegex(RuntimeError,'port Ollama'):manager.dependencies()
            launch.assert_not_called()

    def test_timeout_is_bounded_without_waiting_in_test(self):
        with patch.object(manager.time,'monotonic',side_effect=[0,181]),patch.object(manager.time,'sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'ne répond pas'):manager.wait_ready(lambda:False,'Docker',180)
            sleep.assert_not_called()

    def test_dependency_failure_never_starts_native_services(self):
        with patch.object(manager,'maintenance_on') as maintenance,patch.object(manager,'dependencies',side_effect=RuntimeError('not ready')),patch.object(manager.subprocess,'Popen') as spawn:
            with self.assertRaises(RuntimeError):manager.start()
            maintenance.assert_called_once();spawn.assert_not_called()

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
        # Python Homebrew : le chemin affiché est hors du projet, le dossier de travail identifie le service.
        self.assertTrue(manager.owned(service,{'command':'/opt/homebrew/Python -m uvicorn coordination.missions:app','cwd':str(ROOT)}))
        self.assertFalse(manager.owned(service,{'command':'/opt/homebrew/Python -m uvicorn coordination.missions:app','cwd':'/tmp'}))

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
