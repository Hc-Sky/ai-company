from contextlib import contextmanager
import copy
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from coordination import capabilities as c,missions as m

RESEARCH_ID='07319435-aafe-4088-bd96-f66035e1f03a'


class SpecialistTests(unittest.TestCase):
    @contextmanager
    def fixture(self,kind='benchmark'):
        spec=importlib.util.spec_from_file_location('specialist_worker',Path(__file__).resolve().parents[1]/'ops/executer-mission.py')
        w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
        data=copy.deepcopy(c.load());next(r for r in data['capabilities'] if r['id']=='benchmark')['team']=c.RESEARCH_TEAM
        cfg={'company_id':'company','specialists':{'RESEARCH':{'agent_id':RESEARCH_ID,'enabled':True}}}
        job={'issue_id':'cccccccc-cccc-4ccc-8ccc-cccccccccccc','identifier':'LAB-TEST','version':1,'phase':'execute','steps':{}}
        with TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'mission';folder.mkdir();(folder/'execution').mkdir();(folder/'profils').mkdir()
            for role in [*m.TEAM,'RESEARCH']:(folder/'profils'/(role+'.md')).write_text('PROFIL '+role)
            (folder/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))
            with patch.object(c,'load',return_value=data),patch.object(m,'config',return_value=cfg),patch.object(m,'work',return_value=folder),patch.object(m,'PRIVATE',root/'private'):
                c.bind(job,folder);c.bind_specialists(job,folder,cfg)
                plan={'type':kind,'summary':'Test','deliverables':['Comparatif'],'source_ids':['DOC'],'team':c.RESEARCH_TEAM if kind=='benchmark' else m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False}
                (folder/'execution/cadrage.json').write_text(json.dumps(plan));(folder/'execution/cadrage.md').write_text('Cadrage')
                yield w,job,folder,cfg,plan

    def test_benchmark_can_select_research_but_other_routes_cannot(self):
        with self.fixture() as (w,j,f,cfg,p):self.assertEqual(m.plan(j)['team'],c.RESEARCH_TEAM)
        with self.fixture('contenu') as (w,j,f,cfg,p):
            p['team']=c.RESEARCH_TEAM;(f/'execution/cadrage.json').write_text(json.dumps(p))
            with self.assertRaisesRegex(ValueError,'Équipe'):m.plan(j)

    def test_disabled_specialist_cannot_be_selected(self):
        with self.fixture() as (w,j,f,cfg,p):
            cfg['specialists']['RESEARCH']['enabled']=False;c.bind_specialists(j,f,cfg)
            with self.assertRaisesRegex(ValueError,'non activé'):m.plan(j)

    def test_specialist_mapping_cannot_change_after_framing(self):
        with self.fixture() as (w,j,f,cfg,p):
            cfg['specialists']['RESEARCH']['agent_id']='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
            with self.assertRaisesRegex(ValueError,'nouveau cadrage'):m.plan(j)

    def test_specialist_snapshot_tampering_is_rejected(self):
        with self.fixture() as (w,j,f,cfg,p):
            (f/'specialistes.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'mission modifiée'):m.plan(j)

    def test_production_and_revision_load_specialist_profile_but_qa_stays_independent(self):
        with self.fixture() as (w,j,f,cfg,p):
            for stage in ['WRITER','WRITER_REVISION']:
                text=w.instructions(j,stage);self.assertIn('PROFIL RESEARCH',text);self.assertNotIn('PROFIL WRITER',text)
            text=w.instructions(j,'QA');self.assertIn('PROFIL QA',text);self.assertNotIn('PROFIL RESEARCH',text)

    def test_configure_maps_actual_agent_and_resets_for_ordinary_writing(self):
        with self.fixture() as (w,j,f,cfg,p):
            with patch.object(m,'api',return_value={'companyId':'company','status':'paused','adapterType':'codex_local'}):w.configure(j)
            self.assertEqual(w.c.AGENTS['WRITER'],RESEARCH_ID)
            for stage in ['WRITER','WRITER_REVISION']:
                with patch.object(w.c.r,'api',side_effect=RuntimeError('stop')) as api:
                    with self.assertRaisesRegex(RuntimeError,'stop'):w.c._launch(stage,{'id':'task'})
                    api.assert_called_once_with('GET','/agents/'+RESEARCH_ID)
            p['type']='contenu';p['team']=m.TEAM;(f/'execution/cadrage.json').write_text(json.dumps(p));w.configure(j)
            self.assertEqual(w.c.AGENTS['WRITER'],w.BASE_AGENTS['WRITER'])

    def test_pending_foreign_or_wrong_adapter_agent_cannot_run(self):
        with self.fixture() as (w,j,f,cfg,p):
            for agent in [{'companyId':'company','status':'pending_approval','adapterType':'codex_local'}, {'companyId':'other','status':'paused','adapterType':'codex_local'}, {'companyId':'company','status':'paused','adapterType':'process'}]:
                with patch.object(m,'api',return_value=agent),patch.object(w.c,'launch') as launch:
                    with self.assertRaisesRegex(ValueError,'non disponible'):w.configure(j)
                    launch.assert_not_called()

    def test_ordinary_writing_does_not_engage_specialist(self):
        with self.fixture('contenu') as (w,j,f,cfg,p):
            with patch.object(m,'api') as api:w.configure(j)
            api.assert_not_called();self.assertEqual(w.production_role(j),'WRITER')

    def test_restore_checks_exact_agent_states_including_pending_hire(self):
        spec=importlib.util.spec_from_file_location('specialist_backup',Path(__file__).resolve().parents[1]/'ops/sauvegarder-restaurer-lab.py')
        b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
        expected={str(i):'paused' for i in range(5)};expected['candidate']='pending_approval'
        b.verify_agent_states(dict(expected),expected)
        for actual in [{k:v for k,v in expected.items() if k!='candidate'},{**expected,'candidate':'paused'},{**expected,'extra':'paused'}]:
            with self.assertRaises(RuntimeError):b.verify_agent_states(actual,expected)
        b.verify_agent_states({str(i):'paused' for i in range(5)})

    def test_restore_waits_for_final_tcp_server_instead_of_initialization_socket(self):
        spec=importlib.util.spec_from_file_location('specialist_restore_ready',Path(__file__).resolve().parents[1]/'ops/sauvegarder-restaurer-lab.py')
        b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
        responses=[type('Result',(),{'returncode':1})(),type('Result',(),{'returncode':0})()]
        with patch.object(b.subprocess,'run',side_effect=responses) as run,patch.object(b.time,'sleep'):
            b.wait_pg('isolated','paperclip')
        self.assertEqual(run.call_count,2)
        for call in run.call_args_list:self.assertIn(['-h','127.0.0.1'],[call.args[0][i:i+2] for i in range(len(call.args[0])-1)])


if __name__=='__main__':unittest.main()
