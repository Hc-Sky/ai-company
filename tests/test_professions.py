import importlib.util
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from coordination import assistant as a,professions as p,workspaces as w,missions as m
from tests import test_workspaces as base
RESULT=base.RESULT
ISSUE=base.ISSUE
from tests.test_assistant import CFG

ROWS=[{'doc_id':name,'version':'1','sha256':'hash-'+name,'url':'https://example.com/'+name,'retrieved_at':'2026-10-29T09:00:00Z'} for name in ['SITE','OFFERS']]
CHOICE={'kind':'seo-architecture','site_doc_id':'SITE','offer_doc_id':'OFFERS'}

class ProfessionTests(TestCase):
    ready=base.WorkspaceTests.ready
    launch=base.WorkspaceTests.launch
    def setUp(self):
        base.WorkspaceTests.setUp(self)
        guard=patch.object(a.catalogues,'load',return_value=(self.root,ROWS))
        guard.start();self.addCleanup(guard.stop)

    def prepared(self):
        revision=self.ready()
        return p.edit(self.cid,revision,CHOICE,CFG)['revision']

    def bound(self):
        revision=self.prepared();captured=[]
        self.launch(revision,lambda body:(captured.append(body) or RESULT))
        folder=self.root/'mission';(folder/'profils').mkdir(parents=True);(folder/'execution').mkdir()
        (folder/'sources-manifest.json').write_text(json.dumps({'documents':ROWS}))
        for role in m.TEAM:(folder/'profils'/(role+'.md')).write_text('Profil '+role)
        job={'issue_id':ISSUE,'context':'lab','knowledge_binding':a.catalogues.binding(CFG,'lab')}
        p.capture(job,folder,captured[0]['description'],CFG)
        return job,folder,captured[0]['description']

    def test_requirements_are_specific_and_do_not_call_model(self):
        revision=self.ready()
        with patch.object(a,'generate') as generate:
            report=p.edit(self.cid,revision,{**CHOICE,'site_doc_id':'','offer_doc_id':''},CFG)
            self.assertFalse(report['ready']);self.assertEqual([c['status'] for c in report['checks']],['unassigned','unassigned','available'])
            self.assertTrue(report['profession']['profile_sha256']);generate.assert_not_called()
        with self.assertRaises(ValueError):self.launch(report['revision'],lambda _:self.fail('must not deposit'))

    def test_foreign_and_replaced_sources_cannot_launch(self):
        revision=self.ready()
        with self.assertRaises(ValueError):p.edit(self.cid,revision,{**CHOICE,'site_doc_id':'PRIVATE'},CFG)
        report=p.edit(self.cid,revision,CHOICE,CFG);self.assertTrue(report['ready'])
        changed=[{**r,'sha256':'replaced'} if r['doc_id']=='SITE' else r for r in ROWS]
        with patch.object(a.catalogues,'load',return_value=(self.root,changed)):
            self.assertFalse(p.view(self.cid,CFG)['binding_current'])
            with self.assertRaises(ValueError):self.launch(report['revision'],lambda _:self.fail('must not deposit'))

    def test_audit_does_not_become_launchable_with_architecture_inputs(self):
        revision=self.ready();report=p.edit(self.cid,revision,{**CHOICE,'kind':'seo-audit'},CFG)
        self.assertFalse(report['ready']);self.assertEqual(len([c for c in report['checks'] if c['status']=='missing']),2)
        with self.assertRaises(ValueError):self.launch(report['revision'],lambda _:self.fail('must not deposit'))

    def test_stale_edit_and_post_launch_changes_are_rejected(self):
        revision=self.prepared()
        with self.assertRaises(ValueError):p.edit(self.cid,revision-1,CHOICE,CFG)
        self.launch(revision,lambda _:RESULT)
        with self.assertRaises(ValueError):p.edit(self.cid,revision,{**CHOICE,'kind':'general'},CFG)

    def test_specialization_frozen_and_only_documentary_profile_is_injected(self):
        job,folder,_=self.bound();self.assertTrue(p.validate_bound(job,folder))
        writer=p.guidance(job,folder,'WRITER');self.assertIn('architecture documentaire',writer);self.assertNotIn('tools: WebFetch',writer)
        self.assertIn('type="analyse"',p.guidance(job,folder,'CMO'));self.assertIn('Refuser les mesures',p.guidance(job,folder,'QA'))
        with patch.object(m,'work',return_value=folder):
            plan={'type':'analyse','summary':'Architecture documentaire','deliverables':['Arborescence'],'source_ids':['SITE','OFFERS'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False}
            path=folder/'execution/cadrage.json';path.write_text(json.dumps(plan));self.assertEqual(m.plan(job)['type'],'analyse')
            path.write_text(json.dumps({**plan,'source_ids':['SITE']}))
            with self.assertRaises(ValueError):m.plan(job)
            path.write_text(json.dumps({**plan,'type':'benchmark'}))
            with self.assertRaises(ValueError):m.plan(job)
        (folder/'profils/SEO_ARCHITECT.md').write_text('Replaced')
        with self.assertRaises(ValueError):p.validate_bound(job,folder)

    def test_forged_marker_never_gives_a_profile(self):
        self.prepared();folder=self.root/'forged';(folder/'profils').mkdir(parents=True)
        with self.assertRaises(ValueError):p.capture({'issue_id':ISSUE,'context':'lab'},folder,'Dossier Atelier : '+self.cid,CFG)
        self.assertFalse((folder/'preparation-metier.json').exists())

    def test_intake_waits_for_confirmed_link_without_dispatch(self):
        revision=self.prepared()
        def pending(body):
            issue={'description':body['description']}
            self.assertFalse(p.intake_ready(issue,CFG,self.receipts))
            return RESULT
        self.launch(revision,pending)
        self.assertTrue(p.intake_ready({'description':'Dossier Atelier : '+self.cid},CFG,self.receipts))

    def test_routes_require_session_and_share_revision_with_brief(self):
        self.ready();route='/atelier/api/assistant/'+self.cid+'/requirements'
        self.assertEqual(self.client.get(route).status_code,403)
        first=self.client.get(route,headers=self.headers);self.assertEqual(first.status_code,200)
        response=self.client.patch(route,json={'revision':1,'selection':CHOICE},headers=self.headers)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.patch(route,json={'revision':1,'selection':CHOICE},headers=self.headers).status_code,409)
        self.assertEqual(self.client.patch(route,json={'revision':2,'selection':{**CHOICE,'tool':'publish'}},headers=self.headers).status_code,422)

    def test_worker_uses_frozen_profile_for_production_and_reviewer(self):
        job,folder,_=self.bound()
        plan={'type':'analyse','summary':'Architecture','deliverables':['Arborescence'],'source_ids':['SITE','OFFERS'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False}
        (folder/'execution/cadrage.json').write_text(json.dumps(plan))
        spec=importlib.util.spec_from_file_location('seo_worker',m.ROOT/'ops/executer-mission.py');worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
        with patch.object(m,'work',return_value=folder),patch.object(worker.dialogue,'transcript',return_value=''):
            self.assertIn('Expertise SEO',worker.instructions(job,'WRITER'));self.assertIn('Refuser les mesures',worker.instructions(job,'QA'))

    def test_legacy_jobs_keep_their_existing_behavior(self):
        self.assertIsNone(p.validate_bound({},self.root));self.assertEqual(p.guidance({},self.root,'WRITER'),'')
        self.assertTrue(p.intake_ready({'description':'Une mission normale.'},CFG,self.receipts))
        with patch.object(p,'registry',side_effect=ValueError('Profil absent')):
            self.assertTrue(p.view(self.cid,CFG)['ready'])
            self.assertIsNone(p.check(self.cid,CFG))
