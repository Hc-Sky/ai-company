import copy
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from coordination import assistant as a,portal as p,missions as m

CID='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
RID='dddddddd-dddd-4ddd-8ddd-dddddddddddd'
CFG={'contexts':{'lab':{'name':'Laboratoire','catalogue':'cat'},'private':{'name':'Privé','catalogue':'private','enabled':False}},'catalogues':{'cat':{'collection':'lab','manifest_sha256':'manifest'}}}
SOURCES=[{'label':'S1','doc_id':'LAB','text':'Contexte public','url':None,'version':'1','chunk':0,'sha256':'digest','observed_at':'2026-10-28'}]

class AssistantTests(TestCase):
 def setUp(self):
  temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
  patcher=patch.object(a,'PRIVATE',Path(temp.name));patcher.start();self.addCleanup(patcher.stop)
  self.load=patch.object(a.catalogues,'load',return_value=(Path(temp.name),[{'doc_id':'LAB','version':'1','sha256':'digest'}]));self.load.start();self.addCleanup(self.load.stop)
  self.cid=a.create('lab',CFG)['id']
 def send(self,rid=RID,text='Bonjour, que sais-tu ?'):
  return a.send(self.cid,rid,text,CFG,lambda:CFG)
 def test_response_persists_and_duplicate_does_not_regenerate(self):
  with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Un fait [S1].',[30,6])) as generate:
   first=self.send();second=self.send();self.assertEqual(first,second);generate.assert_called_once()
   turn=a.detail(self.cid,CFG)['turns'][0];self.assertEqual(turn['answer'],'Un fait [S1].');self.assertEqual(turn['input_tokens'],30)
   with self.assertRaises(ValueError):self.send(text='Autre texte avec le même identifiant.')
 def test_previous_history_is_loaded_from_database(self):
  with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('AZUR-47 [S1]',[30,6])) as generate:
   self.send(text='Le nom est AZUR-47.');self.send('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee','Quel était le nom ?')
   messages=generate.call_args.args[0];import json;restored=json.loads(messages[-1]['content'])['historique_restitue'];self.assertTrue(any(x['content']=='Le nom est AZUR-47.' for x in restored));self.assertEqual(len(restored),2)
 def test_disabled_context_cannot_read_old_conversation(self):
  changed=copy.deepcopy(CFG);changed['contexts']['lab']['enabled']=False
  with self.assertRaises(ValueError):a.detail(self.cid,changed)
  self.assertEqual(a.listing(changed),[])
 def test_changed_catalogue_discards_answer(self):
  changed=copy.deepcopy(CFG);changed['catalogues']['cat']['collection']='replacement'
  with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Ancien fait [S1].',[30,6])):
   turn=a.send(self.cid,RID,'Question documentée',CFG,lambda:changed)
   self.assertEqual(turn['status'],'error');self.assertIsNone(turn['answer']);self.assertEqual(turn['input_tokens'],30)
 def test_invalid_citation_and_failed_model_do_not_retry(self):
  with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Fait [S99].',[30,6])) as generate:
   self.assertEqual(self.send()['status'],'error');self.send();generate.assert_called_once()
 def test_restart_marks_request_unknown_without_generation(self):
  with a.database() as db:
   db.execute('INSERT INTO turns(id,conversation,fingerprint,question,status,created,boot) VALUES(?,?,?,?,?,?,?)',(RID,self.cid,'hash','Question','running',1,'old-boot'))
  with patch.object(a,'generate') as gen:
   self.assertEqual(a.detail(self.cid,CFG)['turns'][0]['status'],'unknown');gen.assert_not_called()
 def test_daily_limit_prevents_lookup_or_model(self):
  with patch.object(a,'MAX_DAILY',0),patch.object(a,'retrieve') as retrieve,patch.object(a,'generate') as generate:
   with self.assertRaises(ValueError):self.send()
   retrieve.assert_not_called();generate.assert_not_called()
 def test_origin_and_token_required_before_chat(self):
  client=TestClient(m.app,base_url='http://127.0.0.1:8012')
  with patch.object(a,'send') as send:
   self.assertEqual(client.post('/atelier/api/assistant/'+self.cid,json={'request_id':RID,'text':'Bonjour'}).status_code,403);send.assert_not_called()
  response=client.get('/atelier/assistant');self.assertEqual(response.status_code,200);self.assertIn('HttpOnly',response.headers['set-cookie'])
  self.assertEqual(client.get('/atelier/assets/assistant.py').status_code,404)

 def test_past_answer_from_replaced_document_is_not_reused(self):
  with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Fait ancien [S1].',[30,6])):
   self.send()
  revised=[{'doc_id':'LAB','version':'2','sha256':'new'}]
  with patch.object(a.catalogues,'load',return_value=(Path('.'),revised)),patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Réponse [S1].',[30,6])) as gen:
   self.send('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee','Question suivante')
   import json;self.assertEqual(json.loads(gen.call_args.args[0][-1]['content'])['historique_restitue'],[])

 def test_conversation_recall_does_not_search_unrelated_documents(self):
  with patch.object(a,'clients') as clients:
   binding,sources=a.retrieve(CFG,'lab','Dans notre conversation, quel nom ai-je demandé ?')
   self.assertEqual(sources,[]);clients.assert_not_called()
