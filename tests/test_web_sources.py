import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch
from coordination import web_sources as w

URL='https://example.com/source'
HTML=('<html><head><script>SECRET SCRIPT</script></head><body><h1>Preuve publique</h1><p>'+('Texte factuel documenté. '*20)+'</p></body></html>').encode()

class WebSourcesTests(unittest.TestCase):
    def test_only_public_https_without_credentials(self):
        for url in ['file:///tmp/file','http://example.com','https://user:pass@example.com','https://localhost/','https://host.local/','https://example.com:8080/','https://example.com/?token=secret']:
            with self.assertRaises((ValueError,w.SourceUnavailable)):w.canonical(url)
        self.assertEqual(w.canonical(URL+'#part'),URL)

    def test_dns_private_and_mixed_addresses_refused(self):
        for addresses in [['127.0.0.1'],['169.254.169.254'],['192.168.1.2'],['93.184.216.34','10.0.0.1']]:
            with patch.object(w.socket,'getaddrinfo',return_value=[(None,None,None,None,(a,443)) for a in addresses]):
                with self.assertRaises(w.SourceUnavailable):w.public_addresses('example.com')

    def test_html_is_extracted_without_executing_scripts(self):
        text,_,_,mode,_=w.extract(HTML,'text/html');self.assertIn('Preuve publique',text);self.assertNotIn('SECRET SCRIPT',text);self.assertEqual(mode,'static_html')

    def test_bundled_template_and_image_alias_are_decoded_without_execution(self):
        page='<script type="__bundler/template">'+json.dumps(HTML.decode().replace('<h1>','<img src="photo"><h1>')).replace('<','\\u003c')+'</script>'
        page+='<script type="__bundler/manifest">'+json.dumps({'uuid':{'mime':'image/png','data':base64.b64encode(b'fixture image').decode()}})+'</script>'
        page+='<script type="__bundler/ext_resources">'+json.dumps([{'id':'photo','uuid':'uuid'}])+'</script>'
        text,images,resources,mode,_=w.extract(page.encode(),'text/html')
        self.assertIn('Preuve publique',text);self.assertEqual(images[0]['src'],'photo');self.assertIn('photo',resources);self.assertIn('no_script_execution',mode)

    def test_empty_dynamic_page_is_not_presented_as_read(self):
        with self.assertRaises(w.SourceUnavailable):w.extract(b'<html><body><div id="root"></div><script>buildApplication()</script></body></html>','text/html')

    def test_login_form_is_an_explicit_blocker(self):
        with self.assertRaisesRegex(w.SourceUnavailable,'connexion'):w.extract(HTML.replace(b'<h1>',b'<input type="password"><h1>'),'text/html')

    def test_import_is_persisted_and_not_refetched_after_restart(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp);job={};fetch=Mock(return_value=(URL,'text/html',HTML));saved=[]
            w.ensure(job,folder,URL,lambda j:saved.append(json.loads(json.dumps(j))),fetch)
            restored=saved[-1];rows=w.ensure(restored,folder,URL+'#same',lambda j:None,fetch)
            self.assertEqual(fetch.call_count,1);self.assertEqual(len(rows),1);self.assertIn('WEB-',rows[0]['doc_id']);w.validate(restored,folder)

    def test_missing_or_changed_source_and_manifest_refused(self):
        for target in ['source','manifest']:
            with TemporaryDirectory() as tmp:
                folder=Path(tmp);j={};rows=w.ensure(j,folder,URL,lambda j:None,Mock(return_value=(URL,'text/html',HTML)))
                p=folder/(rows[0]['path'] if target=='source' else 'web-sources-manifest.json');p.write_text('changed')
                with self.assertRaises(ValueError):w.validate(j,folder)

    def test_unknown_acquisition_is_not_replayed(self):
        with TemporaryDirectory() as tmp:
            j={'web_attempts':[{'requested_url':URL,'status':'ACQUIRING'}]};fetch=Mock()
            with self.assertRaisesRegex(w.SourceUnavailable,'interrompue'):w.ensure(j,Path(tmp),URL,lambda j:None,fetch)
            fetch.assert_not_called()

    def test_failed_fetch_has_explicit_status_without_model_loop(self):
        with TemporaryDirectory() as tmp:
            j={};fetch=Mock(side_effect=w.SourceUnavailable('Page protégée'))
            for _ in range(2):
                with self.assertRaisesRegex(w.SourceUnavailable,'Page protégée'):w.ensure(j,Path(tmp),URL,lambda j:None,fetch)
            self.assertEqual(fetch.call_count,1);self.assertEqual(j['web_attempts'][0]['status'],'UNAVAILABLE')

    def test_page_count_limit_precedes_network(self):
        with TemporaryDirectory() as tmp:
            fetch=Mock()
            with self.assertRaisesRegex(w.SourceUnavailable,'Quatre'):w.ensure({},Path(tmp),' '.join(URL+str(i) for i in range(5)),lambda j:None,fetch)
            fetch.assert_not_called()

    def test_withdrawn_web_source_is_refused(self):
        with TemporaryDirectory() as tmp:
            j={'context':'lab'};rows=w.ensure(j,Path(tmp),URL,lambda j:None,Mock(return_value=(URL,'text/html',HTML)))
            with self.assertRaisesRegex(ValueError,'retirée'):w.validate(j,Path(tmp),{'withdrawn_sources':[{'context':'lab','doc_id':rows[0]['doc_id']}]})

    def test_output_truncation_is_explicit(self):
        text,_,_,_,truncated=w.extract(b'x'*(w.MAX_TEXT+1),'text/plain');self.assertTrue(truncated);self.assertEqual(len(text),w.MAX_TEXT)

if __name__=='__main__':unittest.main()
