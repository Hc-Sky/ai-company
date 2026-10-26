import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from coordination import capabilities as c,missions as m


class CapabilitiesTests(unittest.TestCase):
    def setUp(self):
        # Exercise the original documentary team independently of the active release.
        data=c.load();next(r for r in data['capabilities'] if r['id']=='benchmark')['team']=m.TEAM
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        catalogue=Path(tmp.name)/'catalogue.json';catalogue.write_text(json.dumps(data))
        guard=patch.object(c,'CATALOGUE',catalogue);guard.start();self.addCleanup(guard.stop)
        spec=importlib.util.spec_from_file_location('capabilities_worker',Path(__file__).resolve().parents[1]/'ops/executer-mission.py')
        self.worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.worker)

    def folder(self,path):
        (path/'execution').mkdir();(path/'profils').mkdir()
        for role in m.TEAM:(path/'profils'/(role+'.md')).write_text('Profil '+role)
        (path/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))

    def plan(self,path,kind='benchmark'):
        data={'type':kind,'summary':'Demande test','deliverables':['Note'],'source_ids':['DOC'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False}
        if kind=='indisponible':data.update(deliverables=[],source_ids=[],team=[],ready=False)
        (path/'execution/cadrage.json').write_text(json.dumps(data));(path/'execution/cadrage.md').write_text('Cadrage test')
        return data

    def test_catalogue_is_read_only_and_exposes_real_limits(self):
        client=TestClient(m.app)
        response=client.get('/capabilities')
        self.assertEqual(response.status_code,200)
        rows=response.json()['capabilities']
        self.assertEqual({r['id'] for r in rows if r['status']=='active'},c.SUPPORTED)
        self.assertEqual(next(r for r in rows if r['id']=='support-visuel')['team'],[])
        self.assertEqual(client.post('/capabilities',json={'activate':'support-visuel'}).status_code,405)

    def test_unimplemented_team_cannot_be_enabled_by_registry_alone(self):
        data=c.load();data['capabilities'][3].update(status='active',team=m.TEAM,evidence=['test'],qa_checks=['test'])
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'catalogue.json';p.write_text(json.dumps(data))
            with patch.object(c,'CATALOGUE',p),self.assertRaisesRegex(ValueError,'non pris en charge'):c.load()

    def test_three_valid_routes_and_unknown_route_rejected(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);self.folder(folder);job={};c.bind(job,folder)
            with patch.object(m,'work',return_value=folder):
                for kind in c.SUPPORTED:
                    self.plan(folder,kind);self.assertEqual(m.plan(job)['type'],kind)
                for kind in ['support-visuel','SHELL','developpement']:
                    self.plan(folder,kind)
                    with self.assertRaises(ValueError):m.plan(job)
                self.plan(folder,'indisponible');self.assertFalse(m.plan(job)['ready'])

    def test_changed_snapshot_or_operator_catalogue_requires_reframing(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);job={};c.bind(job,folder);c.bound(job,folder)
            current=c.load();current['version']+=1
            with patch.object(c,'load',return_value=current),self.assertRaisesRegex(ValueError,'nouveau cadrage'):c.bound(job,folder)
            p=folder/'capacites.json';data=json.loads(p.read_text());data['version']=999;p.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,'mission modifié'):c.bound(job,folder)

    def test_unavailable_plan_cannot_request_questions_or_be_ready(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);self.folder(folder);job={};c.bind(job,folder)
            with patch.object(m,'work',return_value=folder):
                for changes in [{'ready':True},{'missing_information':['Votre mot de passe ?']},{'source_ids':['DOC']},{'team':m.TEAM}]:
                    data=self.plan(folder,'indisponible');data.update(changes);(folder/'execution/cadrage.json').write_text(json.dumps(data))
                    with self.assertRaises(ValueError):m.plan(job)

    def test_unavailable_stops_without_card_questions_or_production(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);self.folder(folder);job={'issue_id':'fixture'};c.bind(job,folder);self.plan(folder,'indisponible')
            w=self.worker
            with patch.object(m,'work',return_value=folder),patch.object(w.c,'update'),patch.object(m,'api'),patch.object(m,'comment'),patch.object(w.dialogue,'ask') as ask,patch.object(m,'confirm') as confirm,patch.object(w,'run_stage') as run:
                w.present_plan(job,{'id':'task'})
                self.assertEqual(job['status'],'CAPABILITY_UNAVAILABLE');ask.assert_not_called();confirm.assert_not_called();run.assert_not_called()

    def test_selected_route_is_in_card_and_instructions_without_extra_run(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);self.folder(folder);job={'issue_id':'fixture','steps':{}};c.bind(job,folder);self.plan(folder)
            w=self.worker
            with patch.object(m,'work',return_value=folder),patch.object(w.c,'update'),patch.object(m,'api'),patch.object(m,'comment'),patch.object(m,'confirm',return_value='human-card') as confirm,patch.object(w,'run_stage') as run:
                w.present_plan(job,{'id':'task'})
                self.assertEqual(job['status'],'AWAITING_LAUNCH');self.assertEqual(job['capability_selection']['id'],'benchmark')
                self.assertIn('Benchmark et comparaison',confirm.call_args.args[3]);run.assert_not_called()
                self.assertIn('grille commune',w.instructions(job,'WRITER'))
                self.assertIn('Critères comparables',w.instructions(job,'QA'))
                self.assertIn('indisponible',w.instructions(job,'CMO'))

    def test_legacy_plan_remains_valid_without_silent_catalogue_upgrade(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);self.folder(folder);self.plan(folder,'contenu')
            with patch.object(m,'work',return_value=folder):self.assertEqual(m.plan({})['type'],'contenu')
            self.assertIsNone(c.bound({},folder));self.assertEqual(c.guidance({},folder,'CMO'),'')


if __name__=='__main__':unittest.main()
