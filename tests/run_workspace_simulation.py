"""Run the native submission path over HTTP against the local Postman simulation.

Start the simulation documented in postman/simulations/workspace/ first.
Uses temporary SQLite/receipts and never the real Paperclip URL or any model.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import urllib.request

from fastapi.testclient import TestClient
from coordination import assistant as a,missions as m,portal as p
from tests.test_assistant import CFG
from tests.test_workspaces import BRIEF

BASE=os.environ.get('WORKSPACE_SIMULATION_URL','http://127.0.0.1:4491/paperclip')
if not BASE.startswith('http://127.0.0.1:4491/'):
    raise RuntimeError('This recipe only targets the documented local simulation.')

def request(path,body=None):
    req=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=5) as response:return json.load(response)

class SimulationTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);root=Path(temp.name)
        for context in [patch.object(a,'PRIVATE',root/'assistant'),patch.object(m,'PRIVATE',root/'missions'),
                        patch.object(m,'JOBS',root/'jobs'),patch.object(m,'BASE',BASE+'/api'),
                        patch.object(m,'config',return_value={**CFG,'company_id':'company','inbox_project_id':'inbox'}),
                        patch.object(m,'maintenance',return_value=False),patch.object(a.catalogues,'load',return_value=(root,[]))]:
            context.start();self.addCleanup(context.stop)
        self.client=TestClient(m.app,base_url='http://127.0.0.1:8012');self.client.get('/atelier/assistant')
        self.headers={'Origin':'http://127.0.0.1:8012','X-Atelier-Token':self.client.cookies[p.COOKIE]}
        created=self.client.post('/atelier/api/assistant',json={'context':'lab','purpose':'mission'},headers=self.headers).json()
        self.route='/atelier/api/assistant/'+created['id']
        self.assertEqual(self.client.patch(self.route+'/brief',json={'revision':0,'brief':BRIEF},headers=self.headers).status_code,200)
    def test_confirmed_deposit_then_reload_and_repeat(self):
        request('/_reset',{})
        first=self.client.post(self.route+'/launch',json={'revision':1},headers=self.headers)
        self.assertEqual(first.status_code,200,first.text)
        repeated=self.client.post(self.route+'/launch',json={'revision':1},headers=self.headers)
        self.assertEqual(repeated.json(),first.json())
        loaded=self.client.get(self.route,headers=self.headers).json()
        self.assertEqual(loaded['workspace']['status'],'linked')
        native=self.client.get(self.route+'/mission',headers=self.headers)
        self.assertEqual(native.status_code,200,native.text)
        self.assertEqual(native.json()['identifier'],'LAB-SIMULATION')
        self.assertEqual(request('/_stats')['posts'],1)
    def test_lost_response_does_not_create_twice(self):
        request('/_reset',{'fail':True})
        first=self.client.post(self.route+'/launch',json={'revision':1},headers=self.headers)
        self.assertEqual(first.status_code,503,first.text)
        self.assertEqual(self.client.get(self.route,headers=self.headers).json()['workspace']['status'],'uncertain')
        second=self.client.post(self.route+'/launch',json={'revision':1},headers=self.headers)
        self.assertEqual(second.status_code,409,second.text)
        self.assertEqual(request('/_stats')['posts'],1)
        self.assertIsNotNone(request('/_stats')['issue'])

    def test_seo_selection_survives_real_http_submission(self):
        from tests.test_professions import ROWS,CHOICE
        request('/_reset',{})
        with patch.object(a.catalogues,'load',return_value=(Path('.'),ROWS)):
            selected=self.client.patch(self.route+'/requirements',json={'revision':1,'selection':CHOICE},headers=self.headers)
            self.assertEqual(selected.status_code,200,selected.text)
            result=self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers)
            self.assertEqual(result.status_code,200,result.text)
            again=self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers)
            self.assertEqual(result.json(),again.json())
            self.assertIn('Dossier Atelier :',request('/_stats')['issue']['description'])
            self.assertEqual(request('/_stats')['posts'],1)

    def test_incomplete_seo_never_calls_native_create(self):
        from tests.test_professions import ROWS,CHOICE
        request('/_reset',{})
        with patch.object(a.catalogues,'load',return_value=(Path('.'),ROWS)):
            self.client.patch(self.route+'/requirements',json={'revision':1,'selection':{**CHOICE,'offer_doc_id':''}},headers=self.headers)
            self.assertEqual(self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers).status_code,409)
            self.assertEqual(request('/_stats')['posts'],0)

    def test_context_file_reaches_native_submission_once_and_frozen_worker_sources(self):
        from coordination import context_inputs as ctx
        from uuid import uuid4
        request('/_reset',{})
        received=self.client.post(self.route+'/context/file',params={'revision':1,'request_id':str(uuid4()),'filename':'offres.txt','non_confidential':'true'},content='Des offres documentées pour la recette.'.encode(),headers={**self.headers,'Content-Type':'application/octet-stream'})
        self.assertEqual(received.status_code,200,received.text)
        did=received.json()['entries'][0]['id']
        launched=self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers)
        self.assertEqual(launched.status_code,200,launched.text)
        self.assertEqual(self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers).json(),launched.json())
        native=request('/_stats');self.assertEqual(native['posts'],1)
        self.assertIn('Apports de contexte rattachés',native['issue']['description'])
        folder=a.PRIVATE/'frozen-recipe';(folder/'sources').mkdir(parents=True)
        job={'context':'lab','issue_id':launched.json()['workspace']['mission']['id']}
        sources=ctx.capture(job,folder,native['issue']['description'],m.config())
        self.assertEqual(sources[0]['doc_id'],did)
        (folder/'sources-manifest.json').write_text(json.dumps({'documents':sources}))
        ctx.validate_bound(job,folder)
        self.assertIn('documentées',(folder/sources[0]['path']).read_text())

    def test_context_kept_when_native_response_is_lost_without_redeposit(self):
        from uuid import uuid4
        request('/_reset',{'fail':True})
        received=self.client.post(self.route+'/context/text',json={'revision':1,'request_id':str(uuid4()),'title':'Recette','text':'Contexte non confidentiel de recette.','non_confidential':True},headers=self.headers)
        self.assertEqual(received.status_code,200,received.text)
        self.assertEqual(self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers).status_code,503)
        self.assertEqual(self.client.post(self.route+'/launch',json={'revision':2},headers=self.headers).status_code,409)
        context=self.client.get(self.route+'/context',headers=self.headers).json()
        self.assertFalse(context['editable']);self.assertEqual(len(context['documents']),1)
        self.assertEqual(request('/_stats')['posts'],1)

if __name__=='__main__':main()
