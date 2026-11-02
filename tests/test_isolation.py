from pathlib import Path
import os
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
        self.assertIn('web_search="live"',args);self.assertIn('permissions.lab-mission.network.enabled=false',args)

    def test_modele_et_effort_fixes_atteignent_codex(self):
        args=i.exec_args(['exec','--json','--model',i.MOTEUR['model'],'-c','model_reasoning_effort="'+i.MOTEUR['modelReasoningEffort']+'"','-'],self.folder)
        self.assertEqual(args[args.index('--model')+1],'gpt-6.1-sol');self.assertIn('model_reasoning_effort="low"',args)
        self.assertEqual(i.adaptateur()['command'],str(i.WRAPPER));self.assertEqual(i.adaptateur()['model'],'gpt-6.1-sol')

    def test_provisionnement_porte_le_meme_moteur(self):
        source=(Path(i.__file__).resolve().parents[1]/'ops/provisionner-instance.py').read_text()
        self.assertIn("MOTEUR={'model':'"+i.MOTEUR['model']+"','modelReasoningEffort':'"+i.MOTEUR['modelReasoningEffort']+"'}",source);self.assertIn('**MOTEUR}',source)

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

    def test_preexisting_nested_symlinks_even_broken_are_refused(self):
        link=self.folder/'execution/link'
        for target in [self.root,self.root/'missing']:
            link.symlink_to(target)
            with self.assertRaisesRegex(ValueError,'symbolique'):i.workspace(self.folder)
            link.unlink()

    def test_preexisting_hardlink_is_refused(self):
        outside=self.root/'witness';outside.write_text('not confidential')
        os.link(outside,self.folder/'execution/alias')
        with self.assertRaisesRegex(ValueError,'physique'):i.workspace(self.folder)

    def test_fifo_refused_without_opening_it(self):
        os.mkfifo(self.folder/'execution/pipe')
        with self.assertRaisesRegex(ValueError,'spécial'):i.workspace(self.folder)

    def test_nested_and_case_variant_configurations_refused(self):
        for name in ['AGENTS.md','.CoDeX','.agents']:
            path=self.folder/'execution'/name;path.write_text('fixture')
            with self.assertRaisesRegex(ValueError,'Configuration'):i.workspace(self.folder)
            path.unlink()

    def test_bounded_audit_refuses_oversized_or_deep_tree(self):
        (self.folder/'execution/nested').mkdir()
        with self.assertRaisesRegex(ValueError,'Trop de fichiers'):i.audit_tree(self.folder,max_entries=1)
        with self.assertRaisesRegex(ValueError,'profond'):i.audit_tree(self.folder,max_depth=1)

    def test_regular_tree_with_git_metadata_is_accepted(self):
        (self.folder/'.git').mkdir();(self.folder/'.git/config').write_text('[core]')
        report=i.audit_tree(self.folder)
        self.assertEqual(report['entries_checked'],3);self.assertFalse(report['file_contents_read'])

    def test_unsafe_tree_stops_preflight_before_starting_codex(self):
        (self.folder/'execution/link').symlink_to(self.root/'missing')
        with patch.object(i.subprocess,'run') as run:
            with self.assertRaises(ValueError):i.probe(self.folder)
            run.assert_not_called()
        with self.assertRaises(ValueError):i.exec_args(['exec','--json','-'],self.folder)

if __name__=='__main__':unittest.main()
