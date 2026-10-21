from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from coordination import isolation as i

class IsolationTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name).resolve()
        self.folder=self.root/'projects/missions/cccccccc-cccc-4ccc-8ccc-cccccccccccc-v1'
        (self.folder/'execution').mkdir(parents=True)
        guard=patch.object(i,'ROOT',self.root);guard.start();self.addCleanup(guard.stop)

    def test_profile_denies_root_and_grants_only_output_write(self):
        args=i.profile_args(self.folder);policy=next(x for x in args if x.startswith('permissions.lab-mission.filesystem='))
        self.assertIn('\":root\"=\"deny\"',policy)
        self.assertIn(str(self.folder)+'\"=\"read\"',policy)
        self.assertIn(str(self.folder/'execution')+'\"=\"write\"',policy)
        self.assertIn('permissions.lab-mission.network.enabled=false',args)

    def test_adapter_legacy_args_are_removed_before_applying_profile(self):
        args=i.exec_args(['exec','--json','--sandbox','workspace-write','-c','approval_policy="never"','-c','sandbox_workspace_write.network_access=false','-'],self.folder)
        self.assertNotIn('--sandbox',args);self.assertFalse(any('sandbox_mode' in x for x in args));self.assertIn('--ignore-user-config',args);self.assertIn('--ephemeral',args)

    def test_permission_or_resume_overrides_are_refused(self):
        for args in [['--dangerously-bypass-approvals-and-sandbox'],['--add-dir','/tmp'],['--search'],['resume','some-session'],['-c','permissions.lab-mission.network.enabled=true'],['-c','sandbox_workspace_write.network_access=true']]:
            with self.assertRaises(ValueError):i.exec_args(['exec',*args,'-'],self.folder)

    def test_external_path_and_workspace_configuration_are_refused(self):
        with self.assertRaises(ValueError):i.workspace(self.root)
        (self.folder/'.codex').mkdir()
        with self.assertRaises(ValueError):i.workspace(self.folder)

    def test_output_symlink_is_refused(self):
        (self.folder/'execution').rmdir();(self.folder/'execution').symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError):i.workspace(self.folder)

    def test_provider_and_paperclip_tokens_not_inherited(self):
        env=i.clean_environment({'HOME':'user','CODEX_HOME':'managed-login','PATH':'/bin','PAPERCLIP_API_KEY':'fake','OPENAI_API_KEY':'fake','N8N_KEY':'fake','HTTP_PROXY':'fake'})
        self.assertEqual(env,{'HOME':'user','CODEX_HOME':'managed-login','PATH':'/bin'})

if __name__=='__main__':unittest.main()
