import contextlib
import io
import json
import os
import sys
from unittest.mock import patch
import importlib.util
from pathlib import Path
import tempfile
import time
import unittest

spec=importlib.util.spec_from_file_location('relais',Path(__file__).resolve().parents[1]/'ops/relais-coordination.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

class RelayTests(unittest.TestCase):
    def setUp(self):
        self.lease={'request_id':'TEST-1','parent_issue_id':'PARENT','run_id':'RUN','expires_at':time.time()+30}
        self.d={'operation':'create_writer_task','request_id':'TEST-1','parent_issue_id':'PARENT','assignee_agent_id':r.WRITER,'title':'Test fictif','description':'Aucune publication.'}
        self.items=[];self.posts=0
    def call(self,method,path,data=None):
        if path=='/issues/PARENT':return {'id':'PARENT','companyId':r.COMPANY,'projectId':r.PROJECT,'assigneeAgentId':r.CMO}
        if path=='/heartbeat-runs/RUN':return {'agentId':r.CMO,'status':'running'}
        if method=='GET':return self.items
        self.posts+=1
        x=dict(data,id='CHILD',identifier='LAB-TEST',companyId=r.COMPANY);self.items.append(x);return x
    def test_create_and_recovery(self):
        self.assertEqual(r.process(self.lease,self.d,self.call)['action'],'created')
        self.assertEqual(r.process(self.lease,self.d,self.call)['action'],'existing')
        self.assertEqual(self.posts,1)
    def test_scope_and_extra_fields(self):
        for patch in [{'operation':'delete_issue'},{'parent_issue_id':'OTHER'},{'assignee_agent_id':'OTHER'},{'request_id':'OTHER'},{'url':'https://example.com'},{'companyId':'OTHER'},{'title':'x'*121}]:
            with self.assertRaises(ValueError):r.process(self.lease,dict(self.d,**patch),self.call)
        self.assertEqual(self.posts,0)
    def test_expired_and_inactive(self):
        with self.assertRaises(ValueError):r.process(dict(self.lease,expires_at=0),self.d,self.call)
        def inactive(method,path,data=None):
            if path=='/heartbeat-runs/RUN':return {'agentId':r.CMO,'status':'succeeded'}
            return self.call(method,path,data)
        with self.assertRaises(ValueError):r.process(self.lease,self.d,inactive)
        self.assertEqual(self.posts,0)
    def test_parent_cross_org(self):
        def cross(method,path,data=None):
            return {'id':'PARENT','companyId':'OTHER','projectId':r.PROJECT,'assigneeAgentId':r.CMO}
        with self.assertRaises(ValueError):r.process(self.lease,self.d,cross)
        self.assertEqual(self.posts,0)
    def test_symlink_and_large_request(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'demande.json';t=Path(d)/'target';t.write_text('{}');p.symlink_to(t)
            with self.assertRaises(OSError):r.read_request(p)
            p.unlink();p.write_text('x'*9000)
            with self.assertRaises(ValueError):r.read_request(p)
    def test_directory_rename_does_not_redirect_writes(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);work=base/'work';work.mkdir();other=base/'other';other.mkdir()
            (work/'demande.json').write_text(json.dumps(self.d))
            (other/'reponse.json').write_text('unchanged')
            fd=os.open(work,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                work.rename(base/'original');work.symlink_to(other,target_is_directory=True)
                self.assertEqual(r.read_request(work/'demande.json',dir_fd=fd),self.d)
                with patch.object(r,'WORK',work):r.receipt({'status':'PASS'},dir_fd=fd)
                self.assertEqual((other/'reponse.json').read_text(),'unchanged')
                self.assertTrue((base/'original/reponse.json').exists())
            finally:os.close(fd)

    def test_worker_one_request_with_fixed_api(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);work=base/'work';work.mkdir();private=base/'private';private.mkdir()
            lease=private/'lease.json';lease.write_text(json.dumps(self.lease))
            (work/'demande.json').write_text(json.dumps(self.d))
            with patch.object(r,'WORK',work),patch.object(r,'PRIVATE',private),patch.object(r,'api',self.call),patch.object(sys,'argv',['relay','--lease',str(lease)]),contextlib.redirect_stdout(io.StringIO()):
                # process normally uses its explicit callable default; inject the fake here.
                original=r.process
                with patch.object(r,'process',lambda lease,data:original(lease,data,self.call)):r.main()
            self.assertEqual(json.loads((work/'reponse.json').read_text())['status'],'PASS')
            self.assertEqual(self.posts,1)

    def test_writer_can_only_request_qa_under_authorized_parent(self):
        lease=dict(self.lease,operation='create_qa_task',source_issue_id='WRITER-TASK',workspace_name='recette-chaine-001')
        d=dict(self.d,operation='create_qa_task',assignee_agent_id=r.QA)
        def call(method,path,data=None):
            if path=='/issues/WRITER-TASK':return {'id':'WRITER-TASK','parentId':'PARENT','companyId':r.COMPANY,'projectId':r.PROJECT,'assigneeAgentId':r.WRITER}
            if path=='/heartbeat-runs/RUN':return {'agentId':r.WRITER,'status':'running','contextSnapshot':{'issueId':'WRITER-TASK'}}
            return self.call(method,path,data)
        result=r.process(lease,d,call)
        self.assertEqual(result['assignee_agent_id'],r.QA)
        self.assertEqual(self.items[0]['status'],'backlog')
        self.assertFalse(result['target_started_by_relay'])
        with self.assertRaises(ValueError):r.process(lease,dict(d,assignee_agent_id=r.WRITER),call)

    def test_wrong_task_run_and_workspace_refused(self):
        lease=dict(self.lease,source_issue_id='OTHER-TASK')
        with self.assertRaises(ValueError):r.process(lease,self.d,self.call)
        with self.assertRaises(ValueError):r.workspace(dict(self.lease,workspace_name='../../other'))
        with self.assertRaises(ValueError):r.route(dict(self.lease,operation='create_admin'))
        self.assertEqual(self.posts,0)

if __name__=='__main__':unittest.main()
