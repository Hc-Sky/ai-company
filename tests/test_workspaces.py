import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from coordination import assistant as a,workspaces as w,portal as p,missions as m
from tests.test_assistant import CFG,SOURCES,RID

BRIEF={'objective':'Comparer les offres pour préparer notre positionnement.',
       'deliverable':'Un tableau comparatif et une synthèse.',
       'scope':'Les plateaux traiteur à Cannes, pour les responsables marketing.',
       'constraints':'Ne pas inventer de volumes SEO.'}
ISSUE='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
RESULT={'id':ISSUE,'identifier':'LAB-TEST','message':'Demande reçue.'}


class WorkspaceTests(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        for patcher in [patch.object(a,'PRIVATE',self.root/'assistant'),
                        patch.object(m,'PRIVATE',self.root/'missions'),
                        patch.object(a.catalogues,'load',return_value=(self.root,[{'doc_id':'LAB','version':'1','sha256':'digest'}])),
                        patch.object(m,'config',return_value={**CFG,'company_id':'company','inbox_project_id':'inbox'}),patch.object(m,'maintenance',return_value=False)]:
            patcher.start();self.addCleanup(patcher.stop)
        self.cid=a.create('lab',CFG,'mission')['id']
        self.client=TestClient(m.app,base_url='http://127.0.0.1:8012')
        self.client.get('/atelier/assistant');token=self.client.cookies[p.COOKIE]
        self.headers={'Origin':'http://127.0.0.1:8012','X-Atelier-Token':token}
        self.receipts=m.PRIVATE/'ui-submissions'

    def ready(self):return w.edit(self.cid,0,BRIEF,CFG)['workspace']['revision']
    def launch(self,revision,create):return w.launch(self.cid,revision,CFG,create,self.receipts)

    def test_old_history_remains_readable_and_new_mission_is_empty(self):
        old=a.create('lab',CFG)['id']
        self.assertIsNone(a.detail(old,CFG)['workspace'])
        ws=a.detail(self.cid,CFG)['workspace'];self.assertFalse(ws['ready']);self.assertEqual(ws['missing'],['objective','deliverable','scope'])
        self.assertEqual(w.edit(old,0,BRIEF,CFG)['workspace']['revision'],1)

    def test_brief_edit_is_persistent_cas_and_never_calls_a_model(self):
        with patch.object(a,'generate') as generate:
            self.ready();self.assertEqual(a.detail(self.cid,CFG)['workspace']['brief'],BRIEF)
            with self.assertRaises(ValueError):w.edit(self.cid,0,{**BRIEF,'scope':'Autre périmètre'},CFG)
            generate.assert_not_called()

    def test_short_objective_still_has_a_question(self):
        ws=w.edit(self.cid,0,{**BRIEF,'objective':'SEO'},CFG)['workspace']
        self.assertFalse(ws['ready']);self.assertEqual(ws['question'],w.QUESTIONS['objective'])

    def test_native_create_is_single_and_followup_uses_original_link(self):
        revision=self.ready();calls=[]
        def create(body):calls.append(body);return RESULT
        first=self.launch(revision,create);second=self.launch(revision,create)
        self.assertEqual(first['workspace'],second['workspace']);self.assertEqual(len(calls),1)
        self.assertEqual(calls[0]['context'],'lab');self.assertTrue(calls[0]['description'].startswith(BRIEF['objective']))
        self.assertEqual(w.linked_conversation(ISSUE,CFG),self.cid)
        with self.assertRaises(ValueError):w.edit(self.cid,revision,BRIEF,CFG)

    def test_incomplete_stale_and_inflight_never_deposit(self):
        calls=[]
        with self.assertRaises(ValueError):self.launch(0,lambda b:calls.append(b))
        revision=self.ready()
        with self.assertRaises(ValueError):self.launch(0,lambda b:calls.append(b))
        with a.database() as db:db.execute('INSERT INTO turns(id,conversation,fingerprint,question,status,created,boot) VALUES(?,?,?,?,?,?,?)',(RID,self.cid,'hash','Demande','running',1,a.BOOT))
        with self.assertRaises(ValueError):self.launch(revision,lambda b:calls.append(b))
        self.assertFalse(calls)

    def test_uncertain_delivery_never_creates_a_second_mission(self):
        revision=self.ready();calls=[]
        def fail(body):calls.append(body);raise OSError('lost response')
        with self.assertRaises(OSError):self.launch(revision,fail)
        with self.assertRaises(ValueError):self.launch(revision,fail)
        self.assertEqual(len(calls),1);self.assertEqual(a.detail(self.cid,CFG)['workspace']['status'],'uncertain')

    def test_receipt_recovers_crash_without_new_network_call(self):
        revision=self.ready()
        def crash(body):
            self.receipts.mkdir(parents=True)
            (self.receipts/(body['request_id']+'.json')).write_text(json.dumps({'result':RESULT}))
            raise OSError('crash after receipt')
        with self.assertRaises(OSError):self.launch(revision,crash)
        recovered=w.recover(self.cid,CFG,self.receipts)
        self.assertEqual(recovered['workspace']['mission'],RESULT)
        self.assertEqual(recovered['workspace']['status'],'linked')
        with patch.object(a,'generate') as generate:
            self.assertEqual(self.launch(revision,lambda _:self.fail('must not create'))['workspace']['mission'],RESULT);generate.assert_not_called()

    def test_disabled_context_cuts_off_brief_launch_and_receipt_recovery(self):
        revision=self.ready();changed=copy.deepcopy(CFG);changed['contexts']['lab']['enabled']=False
        with self.assertRaises(ValueError):w.edit(self.cid,revision,BRIEF,changed)
        with self.assertRaises(ValueError):w.launch(self.cid,revision,changed,lambda _:self.fail('must not create'),self.receipts)
        with self.assertRaises(ValueError):w.recover(self.cid,changed,self.receipts)

    def reply_case(self,answer,documents):
        calls=[]
        def generate(messages,schema=None):
            calls.append(messages)
            if schema:return json.dumps({'brief':{k:'' for k in BRIEF}}),[10,5]
            return answer,[7,3]
        with patch.object(a,'generate',side_effect=generate),patch.object(a,'retrieve',side_effect=RuntimeError('corpus indisponible')),patch('coordination.context_inputs.readable_texts',return_value=documents):
            turn=a.send(self.cid,'11111111-1111-4111-8111-111111111111','Quel est le prix du plateau Riviera ?',CFG,lambda:CFG)
        return turn,calls

    def test_reply_uses_dossier_documents_keeps_extraction_clean_and_cites(self):
        doc={'doc_id':'tarifs.txt','sha256':'x','observed_at':'2026-10-30','text':'Plateau Riviera : 89 euros.'}
        turn,calls=self.reply_case('Le plateau Riviera coûte 89 euros [S1].',[doc])
        self.assertEqual(turn['status'],'complete');self.assertIn('89 euros',turn['answer'])
        self.assertEqual([s['doc_id'] for s in turn['sources']],['tarifs.txt'])
        self.assertEqual(json.loads(calls[0][1]['content'])['sources_autorisees'],[])
        self.assertIn('Plateau Riviera',calls[1][1]['content'])
        self.assertEqual((turn['input_tokens'],turn['output_tokens']),(17,8))

    def test_reply_with_unknown_citation_falls_back_without_losing_the_turn(self):
        turn,_=self.reply_case('Prix inventé [S9].',[])
        self.assertEqual(turn['status'],'complete');self.assertNotIn('S9',turn['answer']);self.assertEqual(turn['sources'],[])

    def test_excerpts_stay_bounded_and_prefer_relevant_passages(self):
        text='Sans rapport.\n\n'*400+'Plateau Riviera : 89 euros.'
        kept=a.excerpts([{'doc_id':'d','text':text}],'prix du plateau riviera',budget=200)[0]['text']
        self.assertIn('89 euros',kept);self.assertLessEqual(len(kept),200)

    def test_one_generation_extracts_only_user_phrases_without_document_search(self):
        replies=patch.object(a,'workspace_reply',return_value=None);replies.start();self.addCleanup(replies.stop)
        raw=json.dumps({'brief':BRIEF})
        with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=(raw,[500,100])) as generate:
            result=a.send(self.cid,RID,' '.join(BRIEF.values()),CFG,lambda:CFG)
            self.assertEqual(result['status'],'complete');generate.assert_called_once()
            self.assertEqual(a.detail(self.cid,CFG)['workspace']['brief'],BRIEF)
            self.assertEqual(a.send(self.cid,RID,' '.join(BRIEF.values()),CFG,lambda:CFG),result);generate.assert_called_once()

    def test_invalid_structured_reply_retains_usage_and_user_message(self):
        with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',return_value=('Du texte non structuré',[500,100])):
            result=a.send(self.cid,RID,'Préparons une comparaison.',CFG,lambda:CFG)
            self.assertEqual(result['status'],'error');self.assertEqual(result['input_tokens'],500)
            self.assertEqual(a.detail(self.cid,CFG)['workspace']['revision'],0)

    def test_documentary_inventions_cannot_expand_scope(self):
        proposed={**BRIEF,'scope':'Les traiteurs Canon, Pane et Neranzoula à Cannes.'}
        _,brief=w.proposal(json.dumps({'brief':proposed}),dict.fromkeys(w.FIELDS,''),list(BRIEF.values()))
        self.assertEqual(brief['scope'],'');self.assertEqual(brief['objective'],BRIEF['objective'])

    def test_missing_model_fields_do_not_erase_existing_user_brief(self):
        _,brief=w.proposal(json.dumps({'brief':dict.fromkeys(w.FIELDS,'')}),BRIEF,['Uniquement Monaco.'])
        self.assertEqual(brief,BRIEF)

    def test_edit_during_generation_cannot_overwrite_human_correction(self):
        def generate(*args,**kwargs):
            w.edit(self.cid,0,{**BRIEF,'scope':'Uniquement les plateaux végétariens.'},CFG)
            return json.dumps({'brief':BRIEF}),[500,100]
        with patch.object(a,'retrieve',return_value=(a.catalogues.binding(CFG,'lab'),SOURCES)),patch.object(a,'generate',side_effect=generate):
            result=a.send(self.cid,RID,'Préparons une comparaison.',CFG,lambda:CFG)
            self.assertEqual(result['status'],'error');self.assertEqual(a.detail(self.cid,CFG)['workspace']['brief']['scope'],'Uniquement les plateaux végétariens.')

    def test_routes_guard_schema_revision_and_bound_mission(self):
        route='/atelier/api/assistant/'+self.cid
        self.assertEqual(self.client.patch(route+'/brief',json={'revision':0,'brief':BRIEF}).status_code,403)
        self.assertEqual(self.client.patch(route+'/brief',json={'revision':0,'brief':{**BRIEF,'tool':'send'}},headers=self.headers).status_code,422)
        self.assertEqual(self.client.patch(route+'/brief',json={'revision':0,'brief':BRIEF},headers=self.headers).status_code,200)
        self.assertEqual(self.client.patch(route+'/brief',json={'revision':0,'brief':BRIEF},headers=self.headers).status_code,409)
        with patch.object(m,'api',return_value={'id':ISSUE,'identifier':'LAB-TEST'}) as native:
            first=self.client.post(route+'/launch',json={'revision':1},headers=self.headers)
            second=self.client.post(route+'/launch',json={'revision':1},headers=self.headers)
            self.assertEqual(first.status_code,200);self.assertEqual(first.json(),second.json());native.assert_called_once()
        with patch.object(p,'detail',return_value={'id':ISSUE,'context':'private'}):
            self.assertEqual(self.client.get(route+'/mission',headers=self.headers).status_code,409)
        with patch.object(p,'detail',return_value={'id':ISSUE,'context':'lab'}):
            self.assertEqual(self.client.get(route+'/mission',headers=self.headers).json()['id'],ISSUE)
