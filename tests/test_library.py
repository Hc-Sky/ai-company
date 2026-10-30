import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from coordination import assistant as a,library,context_inputs as ctx
from tests import test_workspaces as base
from tests.test_assistant import CFG

class LibraryTests(TestCase):
    def setUp(self):
        base.WorkspaceTests.setUp(self)
        source=self.root/'sources';source.mkdir();(source/'site.md').write_text('# Site de recette\n\nUne source autorisée, sans fait commercial ajouté.')
        self.rows=[{'doc_id':'SITE','path':'sources/site.md','sha256':ctx.sha((source/'site.md').read_bytes()),'version':'1','retrieved_at':'2026-10-30T08:00:00Z','url':'https://example.com/'}]
        self.manifest=self.root/'manifest.json';self.manifest.write_text('{}')
        guard=patch.object(a.catalogues,'load',return_value=(self.manifest,self.rows));guard.start();self.addCleanup(guard.stop)

    def test_library_reuses_real_receipts_and_truthful_archive_edges_without_model(self):
        from tests.test_context_inputs import zipped
        receipt=ctx.add(self.cid,0,str(uuid4()),'archive.zip',zipped([('site.md','# Offre de recette'),('categories.csv','a,b\n1,2')]),CFG,True)
        with patch.object(a,'generate') as model:
            result=library.data('lab',CFG,self.cid);model.assert_not_called()
        self.assertEqual(len(result['documents']),3);self.assertEqual(len(result['archives']),1)
        self.assertEqual(sum(e['type']=='contains' for e in result['relations']),2)
        self.assertFalse(any(e['type'] in {'similar','semantic','inferred'} for e in result['relations']))
        self.assertNotIn('relative_path',str(result));self.assertNotIn(str(self.root),str(result))
        did=receipt['entries'][1]['id'];self.assertEqual(library.document('lab','dossier',did,CFG,self.cid)['text'],'a,b\n1,2')

    def test_preview_catalogue_and_import_permissions_and_disabled_context(self):
        import copy
        disabled=copy.deepcopy(CFG);disabled['contexts']['lab']['enabled']=False
        with self.assertRaises(ctx.InputError):library.data('lab',disabled)
        self.assertIn('source autorisée',library.document('lab','catalogue','SITE',CFG)['text'])
        with self.assertRaises(ctx.InputError):library.document('lab','catalogue','FOREIGN',CFG)
        receipt=ctx.add(self.cid,0,str(uuid4()),'x.txt',b'Contexte du dossier',CFG,True)
        other=a.create('lab',CFG,'mission')['id']
        with self.assertRaises(ctx.InputError):library.document('lab','dossier',receipt['entries'][0]['id'],CFG,other)
        with self.assertRaises(ctx.InputError):library.document('lab','dossier',receipt['entries'][0]['id'],CFG)
        with a.database() as db:db.execute('UPDATE conversations SET context=? WHERE id=?',('different',other))
        with self.assertRaises(ValueError):library.data('lab',CFG,other)

    def test_replaced_attachment_remains_visible_but_not_readable(self):
        receipt=ctx.add(self.cid,0,str(uuid4()),'x.txt',b'Original',CFG,True);did=receipt['entries'][0]['id']
        path=Path(ctx.available_rows(self.cid,CFG)[0]['path']);path.write_text('Changed')
        doc=next(d for d in library.data('lab',CFG,self.cid)['documents'] if d['id']==did)
        self.assertEqual(doc['status'],'unavailable');self.assertFalse(doc['snippet'])
        with self.assertRaises(ctx.InputError):library.document('lab','dossier',did,CFG,self.cid)

    def test_agent_documents_form_their_own_shelf_and_state_their_review(self):
        from coordination import missions as m,workspaces as w
        folder=self.root/'job';(folder/'execution').mkdir(parents=True);(folder/'execution'/'livrable.md').write_text('# Résultat corrigé')
        job=self.root/'job.json';job.write_text(json.dumps({'identifier':'LAB-1','status':'STOPPED_REVIEW_REQUIRED','reviewed_report_sha256':'ancienne'}))
        with patch.object(m,'path_for',return_value=job),patch.object(m,'work',return_value=folder),patch.object(w,'read',wraps=w.read) as read:
            read.side_effect=None;read.return_value={'status':'launched','mission':{'id':'x'}}
            result=library.data('lab',CFG,self.cid)
            doc=next(d for d in result['documents'] if d['origin']=='mission')
            self.assertEqual((doc['name'],doc['status']),('Livrable LAB-1','unreviewed'));self.assertNotIn('text',doc)
            self.assertTrue(any(e['type']=='delivered' and e['target']==doc['key'] for e in result['relations']))
            self.assertEqual(library.document('lab','mission','livrable.md',CFG,self.cid)['text'],'# Résultat corrigé')
            with self.assertRaises(ctx.InputError):library.document('lab','mission','../secret.md',CFG,self.cid)
            job.write_text(json.dumps({'identifier':'LAB-1','status':'APPROVED','reviewed_report_sha256':m.sha(folder/'execution'/'livrable.md')}))
            self.assertEqual(next(d for d in library.data('lab',CFG,self.cid)['documents'] if d['origin']=='mission')['status'],'approved')

    def test_other_dossiers_are_excluded_from_mission_view(self):
        other=a.create('lab',CFG,'mission')['id']
        first=ctx.add(self.cid,0,str(uuid4()),'a.txt',b'Premier',CFG,True)['entries'][0]['id']
        second=ctx.add(other,0,str(uuid4()),'b.txt',b'Second',CFG,True)['entries'][0]['id']
        own=library.data('lab',CFG,self.cid);self.assertIn(first,[d['id'] for d in own['documents']]);self.assertNotIn(second,[d['id'] for d in own['documents']])
        self.assertEqual(len(library.data('lab',CFG)['documents']),3)

    def test_named_dossier_creation_does_not_start_a_model_or_native_issue(self):
        with patch.object(a,'generate') as model,patch.object(base.m,'api') as native:
            response=self.client.post('/atelier/api/assistant',json={'context':'lab','purpose':'mission','title':'Bibliothèque de recette'},headers=self.headers)
            self.assertEqual(response.status_code,200,response.text);model.assert_not_called();native.assert_not_called()
        self.assertEqual(a.detail(response.json()['id'],CFG)['title'],'Bibliothèque de recette')

    def test_new_read_routes_are_guarded_and_assets_limited(self):
        self.assertEqual(self.client.get('/atelier/api/library?context=lab').status_code,403)
        result=self.client.get('/atelier/api/library?context=lab&dossier='+self.cid,headers=self.headers);self.assertEqual(result.status_code,200,result.text)
        preview=self.client.get('/atelier/api/library/document?context=lab&origin=catalogue&id=SITE',headers=self.headers)
        self.assertEqual(preview.status_code,200,preview.text);self.assertIn('Site de recette',preview.json()['text'])
        self.assertEqual(self.client.get('/atelier/assets/library.js').status_code,200)
        self.assertEqual(self.client.get('/atelier/assets/library.py').status_code,404)
