import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coordination import instance

ROOT=Path(__file__).resolve().parents[1]


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    loaded=importlib.util.module_from_spec(spec);spec.loader.exec_module(loaded)
    return loaded


class InstanceTests(unittest.TestCase):
    def test_historic_configuration_is_untouched_without_instance_file(self):
        cfg={'company_id':'ancien','inbox_project_id':'ancien'}
        with tempfile.TemporaryDirectory() as tmp,patch.object(instance,'FILE',Path(tmp)/'absent.json'):
            self.assertIs(instance.apply(cfg),cfg)
            self.assertEqual(instance.load(),instance.HISTORIC)

    def test_installed_instance_replaces_machine_identifiers(self):
        current={'company_id':'neuf','inbox_project_id':'boite','campaign_project_id':'boite','agents':{'RESEARCH':'r'}}
        cfg={'company_id':'ancien','inbox_project_id':'ancien','max_parallel':1,'specialists':{'RESEARCH':{'agent_id':'ancien','enabled':True}}}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'instance.json';path.write_text(json.dumps(current))
            with patch.object(instance,'FILE',path):merged=instance.apply(cfg)
        self.assertEqual((merged['company_id'],merged['inbox_project_id'],merged['max_parallel']),('neuf','boite',1))
        self.assertEqual(merged['specialists']['RESEARCH'],{'agent_id':'r','enabled':True})


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.installer=module('installer_test','ops/installer.py')

    def test_placeholders_receive_distinct_secrets_and_other_values_stay(self):
        text=self.installer.fill_placeholders('A=REMPLACER_PAR_SECRET_LONG\nB=REMPLACER_PAR_CLE_DE_32_CARACTERES_MINIMUM\nC=garde\nD=REMPLACER_PAR_SECRET_LONG\n')
        values=dict(line.split('=',1) for line in text.splitlines())
        self.assertEqual(values['C'],'garde')
        self.assertEqual(len({values['A'],values['B'],values['D']}),3)
        self.assertNotIn('REMPLACER',text)

    def test_existing_private_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(self.installer,'ROOT',Path(tmp)):
            self.installer.private_file('a/secret','premier')
            with self.assertRaises(FileExistsError):self.installer.private_file('a/secret','second')
            self.assertEqual((Path(tmp)/'a/secret').read_text(),'premier')
            self.assertEqual((Path(tmp)/'a/secret').stat().st_mode&0o777,0o600)

    def test_stack_declares_only_existing_files(self):
        stack=self.installer.STACK
        for path in [stack['python']['lock'],stack['compose']['env_example'],stack['compose']['start']]+[p['lock'] for p in stack['node_packages'] if p.get('lock')]:
            self.assertTrue((ROOT/path).exists(),path)
        for key in ('after_start','after_models'):
            for line in stack[key]:self.assertTrue((ROOT/line.split()[0]).exists(),line)
        for action in stack['manage'].values():self.assertTrue((ROOT/action[0]).exists(),action)


class WrapperTests(unittest.TestCase):
    def test_isolation_wrapper_is_valid_python_and_has_no_machine_path(self):
        source=(ROOT/'ops/codex-mission-isole').read_text()
        compile(source,'codex-mission-isole','exec')
        self.assertTrue(source.startswith('#!/bin/sh\n'))
        self.assertNotIn('/Users/',source)


class ProvisionTests(unittest.TestCase):
    def test_new_agents_keep_network_off_and_no_sandbox_bypass(self):
        p=module('provision_test','ops/provisionner-instance.py')
        for role,name,kind,title,profile in p.AGENTS:
            payload=p.agent_payload(role,name,kind,title,profile,'/bin/codex',None)
            self.assertIn('sandbox_workspace_write.network_access=false',payload['adapterConfig']['extraArgs'])
            self.assertFalse(payload['adapterConfig']['dangerouslyBypassApprovalsAndSandbox'])
            self.assertFalse(payload['runtimeConfig']['heartbeat']['enabled'])
            self.assertTrue(payload['instructionsBundle']['files']['AGENTS.md'].strip())


if __name__=='__main__':unittest.main()
