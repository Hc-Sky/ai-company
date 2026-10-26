import unittest
from coordination.office import project
from coordination import portal
from fastapi.testclient import TestClient
from coordination.missions import app

class OfficeTests(unittest.TestCase):
    def setUp(self):
        self.rows=[{'id':'mission','identifier':'LAB-1','title':'Une vraie mission','technical':False}]
        self.agents=[{'id':'cmo'},{'id':'writer'},{'id':'qa'}]
        self.job={'version':2,'status':'EXECUTING','steps':{'CMO':{'agent_id':'cmo','run_id':'r1','status':'succeeded','startedAt':'2026-10-26T10:00:00Z','finishedAt':'2026-10-26T10:01:00Z'},'WRITER':{'agent_id':'writer','assigned_role':'RESEARCH','run_id':'r2','status':'RUNNING','startedAt':'2026-10-26T10:02:00Z'}}}
    def project(self,runs=None,pending=None):return project(self.rows,{'mission':self.job},self.agents,runs or [],pending or set())
    def member(self,data,id):return next(m for m in data['members'] if m['agent_id']==id)
    def test_stale_step_running_does_not_animate_work(self):
        d=self.project();self.assertFalse(any(m['running'] for m in d['members']));self.assertEqual(self.member(d,'writer')['missions'],[])
    def test_only_matching_live_run_assigns_mission(self):
        d=self.project([{'agentId':'writer','id':'r2','status':'running'}]);self.assertTrue(self.member(d,'writer')['running']);self.assertEqual(self.member(d,'writer')['missions'][0]['stage'],'RESEARCH')
        d=self.project([{'agentId':'writer','id':'other','status':'running'}]);self.assertTrue(self.member(d,'writer')['running']);self.assertEqual(self.member(d,'writer')['missions'],[])
    def test_queued_is_not_working(self):
        d=self.project([{'agentId':'writer','id':'r2','status':'queued'}]);m=self.member(d,'writer');self.assertTrue(m['queued']);self.assertFalse(m['running'])
    def test_handoff_requires_success_and_chronological_next_start(self):
        self.assertEqual(len([e for e in self.project()['events'] if e['kind']=='handoff']),1)
        self.job['steps']['CMO']['status']='failed';self.assertFalse(any(e['kind']=='handoff' for e in self.project()['events']))
        self.job['steps']['CMO']['status']='succeeded';self.job['steps']['CMO']['finishedAt']='2026-10-26T10:03:00Z';self.assertFalse(any(e['kind']=='handoff' for e in self.project()['events']))
    def test_same_agent_clarification_is_not_a_handoff(self):
        self.job['steps']['WRITER']['agent_id']='cmo';self.assertFalse(any(e['kind']=='handoff' for e in self.project()['events']))
    def test_only_verified_pending_card_produces_request(self):
        self.job['status']='AWAITING_INFORMATION';self.assertFalse(any(m['requests'] for m in self.project()['members']))
        d=self.project(pending={'mission'});self.assertEqual(self.member(d,'writer')['requests'][0]['kind'],'question')
        self.job['status']='APPROVED';self.assertFalse(any(m['requests'] for m in self.project(pending={'mission'})['members']))
    def test_event_identity_stable_and_version_scoped(self):
        first=[e['id'] for e in self.project()['events']];self.assertEqual(first,[e['id'] for e in self.project()['events']]);self.job['version']=3;self.assertFalse(set(first)&{e['id'] for e in self.project()['events']})
    def test_unknown_agent_cannot_be_invented_from_a_job(self):
        self.job['steps']['WRITER']['agent_id']='deleted';d=self.project();self.assertEqual(len(d['members']),3);self.assertFalse(any(e['agent_id']=='deleted' for e in d['events']))
    def test_closed_issue_does_not_request_a_stale_validation(self):
        self.job['status']='AWAITING_LAUNCH';self.rows[0]['status']='CLOSED'
        self.assertFalse(any(m['requests'] for m in self.project(pending={'mission'})['members']))
    def test_pixel_assets_are_public_only_with_bounded_path(self):
        client=TestClient(app,base_url='http://127.0.0.1:8012');self.assertEqual(client.get('/atelier/pixel/NOTICE.txt').status_code,200)
        self.assertEqual(client.get('/atelier/pixel/%2E%2E/index.html').status_code,404);self.assertEqual(client.get('/atelier/pixel/%2E%2E/%2E%2E/coordination/missions-config.json').status_code,404)

if __name__=='__main__':unittest.main()
