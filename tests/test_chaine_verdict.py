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
    def test_repeated_rejection_has_only_one_correction_and_recheck(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);draft=out/'brouillons-linkedin.md';draft.write_text('Version initiale')
            def launch(stage,issue):
                if stage=='WRITER_REVISION':draft.write_text('Version corrigée')
                else:
                    (out/'controle-qualite.md').write_text('Défaut à corriger')
                    (out/'verdict-qa.json').write_text(json.dumps({'verdict':'NEEDS_REVISION','draft_sha256':c.digest(draft),'findings':['Défaut'],'publication_authorized':False}))
            with patch.object(c,'OUT',out),patch.object(c,'launch',side_effect=launch) as run:
                result=c.review_loop({'id':'WRITER'},{'id':'QA'})
                self.assertEqual(result['verdict'],'NEEDS_REVISION')
                self.assertEqual([x.args[0] for x in run.call_args_list],['QA','WRITER_REVISION','QA_RECHECK'])
                self.assertTrue((out/'verdict-qa-initial.json').exists())

    def test_qa_cannot_modify_the_reviewed_draft(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);draft=out/'brouillons-linkedin.md';draft.write_text('Original')
            with patch.object(c,'OUT',out),patch.object(c,'launch',side_effect=lambda *a:draft.write_text('Modification QA')):
                with self.assertRaisesRegex(RuntimeError,'QA a modifié'):c.review_loop({}, {})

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


class RemiseEnPauseTests(unittest.TestCase):
    def faux_paperclip(self,runs,agents):
        appels=[]
        def api(methode,chemin,corps=None):
            appels.append((methode,chemin))
            if chemin.startswith('/heartbeat-runs/') and methode=='GET':return {'status':runs.pop(0) if len(runs)>1 else runs[0]}
            if chemin.startswith('/agents/') and methode=='GET':return {'status':agents.pop(0) if len(agents)>1 else agents[0]}
            return {}
        return api,appels

    def test_attend_la_fin_de_l_annulation_puis_confirme_la_pause(self):
        # Le passage tourne encore, l'annulation met un temps à aboutir, et l'agent repasse « idle » juste après la première pause.
        api,appels=self.faux_paperclip(['running','running','cancelled'],['idle','paused'])
        with patch.object(c.r,'api',side_effect=api),patch.object(c.time,'sleep'):
            self.assertTrue(c.terminer_et_pauser('A',{'id':'R'}))
        self.assertIn(('POST','/heartbeat-runs/R/cancel'),appels)
        self.assertLess(appels.index(('POST','/heartbeat-runs/R/cancel')),appels.index(('POST','/agents/A/pause')))
        self.assertEqual(appels.count(('POST','/agents/A/pause')),2)

    def test_pause_non_confirmee_signalee(self):
        api,_=self.faux_paperclip(['succeeded'],['idle'])
        with patch.object(c.r,'api',side_effect=api),patch.object(c.time,'sleep'):
            self.assertFalse(c.terminer_et_pauser('A',{'id':'R'},essais=3))

