import copy
import io
import json
import stat
import zipfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from coordination import context_inputs as ctx,context_parser as parser,assistant as a,professions as p
from tests import test_workspaces as base
from tests.test_assistant import CFG

def zipped(entries):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for key,value in entries:z.writestr(key,value)
    return buf.getvalue()

class ContextInputTests(TestCase):
    def setUp(self):base.WorkspaceTests.setUp(self)
    def add(self,name='offres.txt',raw=b'Plateaux et offres documentees.',revision=0,rid=None,kind='file'):
        return ctx.add(self.cid,revision,rid or str(uuid4()),name,raw,CFG,True,kind)

    def test_actual_extraction_persistence_preview_and_no_model(self):
        with patch.object(a,'generate') as model:
            result=self.add(raw='Une précision vérifiable : 3 offres.'.encode());doc=result['entries'][0]
            self.assertEqual(doc['status'],'ready');self.assertEqual(ctx.preview(self.cid,doc['id'],CFG)['text'],'Une précision vérifiable : 3 offres.')
            self.assertNotIn('relative_path',ctx.view(self.cid,CFG)['documents'][0]);self.assertNotIn(str(self.root),json.dumps(result))
            self.assertEqual(a.detail(self.cid,CFG)['workspace']['revision'],1);model.assert_not_called()

    def test_idempotency_conflict_and_stale_revision_without_extra_write(self):
        rid=str(uuid4());first=self.add(rid=rid)
        self.assertEqual(self.add(rid=rid),first)
        with self.assertRaises(ctx.InputError):self.add(rid=rid,raw=b'Autre contenu')
        with self.assertRaises(ctx.InputError):self.add()
        self.assertEqual(len(ctx.view(self.cid,CFG)['receipts']),1)

    def test_atomic_recheck_when_brief_changes_during_extraction(self):
        original=ctx.extract
        def race(*args):
            base.w.edit(self.cid,0,base.BRIEF,CFG)
            return original(*args)
        with patch.object(ctx,'extract',side_effect=race),self.assertRaises(ctx.InputError):self.add()
        self.assertFalse(ctx.view(self.cid,CFG)['documents'])

    def test_context_access_foreign_piece_and_disabled_context(self):
        result=self.add();did=result['entries'][0]['id'];other=a.create('lab',CFG,'mission')['id']
        with self.assertRaises(ctx.InputError):ctx.preview(other,did,CFG)
        changed=copy.deepcopy(CFG);changed['contexts']['lab']['enabled']=False
        with self.assertRaises(ValueError):ctx.view(self.cid,changed)
        with self.assertRaises(ValueError):ctx.add(self.cid,1,str(uuid4()),'x.txt',b'x',changed,True)

    def test_zip_traversal_symlinks_duplicate_bomb_and_nested_rejected_whole(self):
        link=zipfile.ZipInfo('link');link.external_attr=(stat.S_IFLNK|0o777)<<16
        cases=[[('../outside.txt','no')],[('/root.txt','no')],[('a\\b.txt','no')],[(link,'../x')],[('x.zip','no')],[('huge.txt','x'*100000)],[('x.txt','1'),('x.txt','2')]]
        for members in cases:
            with self.subTest(members=str(members)[:30]),self.assertRaises(ctx.InputError):self.add('unsafe.zip',zipped(members))
        self.assertFalse(ctx.view(self.cid,CFG)['documents']);self.assertFalse((self.root/'outside.txt').exists())

    def test_zip_text_and_unsupported_member_have_honest_receipt(self):
        receipt=self.add('contexte.zip',zipped([('offres.csv','nom,produit\nA,Plateaux'),('plugin.exe',b'fake')]))
        self.assertEqual([e['status'] for e in receipt['entries']],['ready','rejected'])
        self.assertEqual(len(ctx.available_rows(self.cid,CFG)),1)

    def test_docx_text_extracted_in_child_and_embedded_media_marked_partial(self):
        raw=zipped([('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Nos plateaux</w:t></w:r></w:p></w:body></w:document>'),('word/media/image.png',b'fake')])
        receipt=self.add('offres.docx',raw);doc=receipt['entries'][0]
        self.assertEqual(doc['status'],'partial');self.assertEqual(ctx.preview(self.cid,doc['id'],CFG)['text'],'Nos plateaux')

    def test_pdf_scanned_and_partial_are_distinguished(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject,NameObject,DictionaryObject
        writer=PdfWriter();page=writer.add_blank_page(width=200,height=200)
        buf=io.BytesIO();writer.write(buf)
        self.assertEqual(ctx.extract('scan.pdf',buf.getvalue())[0]['status'],'needs_transcription')
        stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 20 50 Td (Texte test) Tj ET')
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
        page[NameObject('/Contents')]=stream;writer.add_blank_page(width=200,height=200);buf=io.BytesIO();writer.write(buf)
        report=ctx.extract('mixed.pdf',buf.getvalue())[0];self.assertEqual(report['status'],'partial');self.assertIn('Texte test',report['text']);self.assertIn('2',report['reason'])

    def test_images_and_links_are_not_documentary_sources(self):
        image=self.add('image.png',b'\x89PNG\r\n\x1a\n'+b'not decoded')
        self.assertEqual(image['entries'][0]['status'],'reference')
        link=self.add('Notre site',b'https://example.com/page',1,kind='link')
        self.assertEqual(link['entries'][0]['status'],'link_pending');self.assertFalse(ctx.available_rows(self.cid,CFG))
        for url in ['http://example.com','https://127.0.0.1/a','https://a.local/a','https://user:pass@example.com/a']:
            with self.assertRaises(ctx.InputError):ctx.public_url(url)

    def test_exclude_reinclude_and_selection_requires_new_available_source(self):
        receipt=self.add();did=receipt['entries'][0]['id']
        base.w.edit(self.cid,1,base.BRIEF,CFG)
        selection={'kind':'seo-architecture','site_doc_id':did,'offer_doc_id':'LAB'}
        chosen=p.edit(self.cid,2,selection,CFG);self.assertTrue(chosen['ready'])
        ctx.toggle(self.cid,did,3,False,CFG);self.assertFalse(p.view(self.cid,CFG)['ready']);self.assertFalse(ctx.available_rows(self.cid,CFG))
        ctx.toggle(self.cid,did,4,True,CFG);self.assertTrue(p.view(self.cid,CFG)['ready'])

    def test_changed_normalized_source_blocks_use(self):
        self.add();row=ctx.available_rows(self.cid,CFG)[0];Path(row['path']).write_text('Remplacement')
        with self.assertRaises(ctx.InputError):ctx.snapshot(self.cid,CFG)
        with self.assertRaises(ctx.InputError):p.view(self.cid,CFG)

    def test_quotas_roll_back_all_new_files_and_revision(self):
        raw=zipped([(str(i)+'.txt','Texte') for i in range(13)])
        with self.assertRaises(ctx.InputError):self.add('too-many.zip',raw)
        with self.assertRaises(ctx.InputError):self.add('big.txt',b'X'*(parser.MAX_FILE+1))
        self.assertFalse(ctx.view(self.cid,CFG)['documents']);self.assertEqual(a.detail(self.cid,CFG)['workspace']['revision'],0)

    def test_launch_freezes_context_and_worker_copies_only_readable_text(self):
        receipt=self.add();did=receipt['entries'][0]['id'];rev=base.w.edit(self.cid,1,base.BRIEF,CFG)['workspace']['revision'];calls=[]
        base.w.launch(self.cid,rev,CFG,lambda body:(calls.append(body) or base.RESULT),self.receipts)
        self.assertNotIn('context_snapshot',calls[0]);self.assertTrue(calls[0]['description'].endswith(self.cid))
        with self.assertRaises(ctx.InputError):ctx.toggle(self.cid,did,rev,False,CFG)
        with self.assertRaises(ctx.InputError):self.add(revision=rev)
        folder=self.root/'frozen';(folder/'sources').mkdir(parents=True)
        job={'context':'lab','issue_id':base.ISSUE};rows=ctx.capture(job,folder,calls[0]['description'],CFG)
        (folder/'sources-manifest.json').write_text(json.dumps({'documents':rows}))
        ctx.validate_bound(job,folder);self.assertEqual(len(rows),1)
        self.assertEqual(ctx.capture(job,folder,'Une description native révisée sans marqueur.',CFG)[0]['doc_id'],did)
        self.assertNotIn('relative_path',(folder/'apports-contexte.json').read_text());self.assertFalse(list(folder.rglob('original.bin')))
        p.capture(job,folder,calls[0]['description'],CFG) # General mission with context remains general.
        (folder/rows[0]['path']).write_text('Changed')
        with self.assertRaises(ValueError):ctx.validate_bound(job,folder)

    def test_marker_cannot_bind_another_native_mission(self):
        self.add();rev=base.w.edit(self.cid,1,base.BRIEF,CFG)['workspace']['revision'];calls=[]
        base.w.launch(self.cid,rev,CFG,lambda body:(calls.append(body) or base.RESULT),self.receipts)
        with self.assertRaises(ValueError):ctx.capture({'context':'lab','issue_id':str(uuid4())},self.root,calls[0]['description'],CFG)

    def test_routes_guard_attestation_stream_bound_and_revision(self):
        route='/atelier/api/assistant/'+self.cid+'/context';payload={'revision':0,'request_id':str(uuid4()),'title':'Offres','text':'Du contexte utile.'}
        self.assertEqual(self.client.post(route+'/text',json=payload).status_code,403)
        self.assertEqual(self.client.post(route+'/text',json=payload,headers=self.headers).status_code,422)
        self.assertEqual(self.client.post(route+'/text',json={**payload,'non_confidential':True},headers=self.headers).status_code,200)
        query={'revision':1,'request_id':str(uuid4()),'filename':'site.txt','non_confidential':'true'}
        result=self.client.post(route+'/file',params=query,content=b'Le site et ses pages',headers={**self.headers,'Content-Type':'application/octet-stream'})
        self.assertEqual(result.status_code,200,result.text)
        did=result.json()['entries'][0]['id'];self.assertEqual(self.client.get(route+'/'+did,headers=self.headers).json()['text'],'Le site et ses pages')
        self.assertEqual(self.client.patch(route+'/'+did,json={'revision':1,'active':False},headers=self.headers).status_code,409)
        self.assertEqual(self.client.post(route+'/file',params={**query,'revision':2},content=b'x'*(parser.MAX_FILE+1),headers={**self.headers,'Content-Type':'application/octet-stream'}).status_code,413)

    def test_invalid_encoding_xml_entities_and_json_not_claimed_read(self):
        for name,raw in [('x.txt',b'\xff\x00'),('x.json',b'{bad'),('x.docx',zipped([('word/document.xml','<!DOCTYPE x [<!ENTITY t SYSTEM "file:///etc/passwd">]><x>&t;</x>')]))]:
            with self.subTest(name=name):self.assertEqual(ctx.extract(name,raw)[0]['status'],'rejected')

    def test_child_timeout_has_no_write(self):
        import subprocess
        with patch.object(ctx.subprocess,'run',side_effect=subprocess.TimeoutExpired('parser',10)),self.assertRaises(ctx.InputError):self.add()
        self.assertFalse(ctx.view(self.cid,CFG)['documents'])

    def test_only_one_extractor_at_a_time_and_busy_does_not_mutate(self):
        ctx.EXTRACTION_LOCK.acquire()
        try:
            with patch.object(ctx.subprocess,'run') as child,self.assertRaises(ctx.InputError) as caught:self.add()
            self.assertEqual(caught.exception.code,409);child.assert_not_called()
        finally:ctx.EXTRACTION_LOCK.release()
        self.assertFalse(ctx.view(self.cid,CFG)['documents'])


class FrontAttachmentTests(TestCase):
    def setUp(self):base.WorkspaceTests.setUp(self)

    def test_demande_libre_avec_fichier_parcours_reel_du_dossier(self):
        from coordination import front,missions as m
        rid=str(uuid4());recu=[]
        def creer(valeurs):
            recu.append(valeurs);return {'id':str(uuid4()),'identifier':'LAB-9','message':'Reçue.'}
        with patch.object(m,'PRIVATE',self.root),patch.object(a,'generate') as modele:
            mission=front.deposer_pieces(rid,'Aide-moi à exploiter ce document joint.','lab',[('note.txt',b'Une note utile.')],CFG,creer)
            self.assertEqual(mission['identifier'],'LAB-9');modele.assert_not_called()
            self.assertEqual(len(recu),1);self.assertEqual(recu[0]['context'],'lab')
            self.assertIn('Aide-moi à exploiter',recu[0]['description']);self.assertIn('1 pièce(s)',recu[0]['description'])
            # Un nouvel envoi du même formulaire ne crée ni dossier ni mission.
            self.assertEqual(front.deposer_pieces(rid,'Aide-moi à exploiter ce document joint.','lab',[('note.txt',b'Une note utile.')],CFG,creer)['identifier'],'LAB-9')
            self.assertEqual(len(recu),1)
