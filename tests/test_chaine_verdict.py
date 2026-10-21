import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('chaine',Path(__file__).resolve().parents[1]/'ops/tester-chaine-complete.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)

class VerdictGateTests(unittest.TestCase):
    def test_pass_requires_exact_draft_hash_and_no_publication(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);draft=out/'brouillons-linkedin.md';draft.write_text('Texte fictif')
            valid={'verdict':'PASS','draft_sha256':hashlib.sha256(draft.read_bytes()).hexdigest(),'findings':[],'publication_authorized':False}
            with patch.object(c,'OUT',out):
                (out/'verdict-qa.json').write_text(json.dumps(valid))
                self.assertEqual(c.verdict()['verdict'],'PASS')
                for bad in [dict(valid,publication_authorized=True),dict(valid,draft_sha256='a'*64),dict(valid,findings=['défaut']),dict(valid,verdict='APPROVED'),dict(valid,url='https://example.com')]:
                    (out/'verdict-qa.json').write_text(json.dumps(bad))
                    with self.assertRaises(RuntimeError):c.verdict()

    def test_correction_verdict_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);(out/'brouillons-linkedin.md').write_text('Brouillon')
            data={'verdict':'NEEDS_REVISION','draft_sha256':c.digest(out/'brouillons-linkedin.md'),'findings':['Citation à corriger'],'publication_authorized':False}
            (out/'verdict-qa.json').write_text(json.dumps(data))
            with patch.object(c,'OUT',out):self.assertEqual(c.verdict()['verdict'],'NEEDS_REVISION')

    def test_stranded_paused_task_is_reused_without_new_issue(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            (out/'reponse-cmo.json').write_text(json.dumps({'status':'PASS','issue_id':'CHILD'}))
            child={'id':'CHILD','parentId':'PARENT','projectId':c.r.PROJECT,'assigneeAgentId':c.r.WRITER,'companyId':c.r.COMPANY,'status':'blocked','activeRecoveryAction':{'kind':'stranded_assigned_issue'}}
            writes=[]
            def api(method,path,data=None):
                if method=='PATCH':
                    writes.append((path,data));child.update(data);return dict(child)
                if path.endswith('/execution'):return None
                if path.endswith('/live-runs'):return []
                return dict(child)
            st={'parent_issue_id':'PARENT','steps':{'CMO':{}}}
            with patch.object(c,'OUT',out),patch.object(c,'state',st),patch.object(c,'save'),patch.object(c.r,'api',api):
                self.assertEqual(c.received_child('CMO')['id'],'CHILD')
                self.assertEqual(writes,[('/issues/CHILD',{'status':'backlog'})])
                child['status']='blocked';child['activeRecoveryAction']={'kind':'business_dependency'};writes.clear()
                with self.assertRaises(RuntimeError):c.received_child('CMO')
                self.assertFalse(writes)

if __name__=='__main__':unittest.main()
