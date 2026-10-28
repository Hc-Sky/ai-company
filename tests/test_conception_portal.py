from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from coordination import portal


class ConceptionPortalTests(unittest.TestCase):
    def setUp(self):
        temporary=TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.preview=self.root/'conception'
        self.preview.mkdir()
        (self.preview/'index.html').write_text('<!doctype html><title>Prototype</title><p>Scénario de démonstration, aucun agent lancé.</p>')
        for name in ['app.js','style.css','office.js','model.js']:
            (self.preview/name).write_text('/* public design asset */')
        assets=patch.object(portal,'ASSETS',self.root)
        assets.start();self.addCleanup(assets.stop)
        app=FastAPI();app.include_router(portal.router)
        self.client=TestClient(app,base_url='http://127.0.0.1:8012')

    def test_static_demo_has_no_session_or_business_lookup(self):
        sessions=dict(portal.SESSIONS)
        with patch.object(portal,'manager') as manager:
            response=self.client.get('/atelier/conception')
            self.assertEqual(response.status_code,200)
            self.assertIn('démonstration',response.text)
            self.assertIn('aucun agent lancé',response.text)
            self.assertNotIn('__TOKEN__',response.text)
            self.assertNotIn('set-cookie',response.headers)
            self.assertEqual(portal.SESSIONS,sessions)
            manager.assert_not_called()
        policy=response.headers['content-security-policy']
        for directive in ["script-src 'self'","style-src 'self'","connect-src 'self'","frame-ancestors 'none'","form-action 'none'"]:
            self.assertIn(directive,policy)
        self.assertNotIn('unsafe-inline',policy)
        self.assertEqual(response.headers['cache-control'],'no-store')
        self.assertEqual(response.headers['x-content-type-options'],'nosniff')

    def test_html_is_available_only_from_allowed_localhost_hosts(self):
        for host in ['127.0.0.1:8012','localhost:8012']:
            with self.subTest(host=host):
                self.assertEqual(self.client.get('/atelier/conception',headers={'Host':host}).status_code,200)
        for host in ['other.example','127.0.0.1:8013','localhost.evil.test:8012','localhost:8012@other.example']:
            with self.subTest(host=host):
                self.assertEqual(self.client.get('/atelier/conception',headers={'Host':host}).status_code,403)

    def test_only_named_public_assets_are_served(self):
        for name in ['app.js','style.css','office.js','model.js']:
            with self.subTest(name=name):
                response=self.client.get('/atelier/conception/'+name)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.text,'/* public design asset */')
                self.assertEqual(response.headers['x-content-type-options'],'nosniff')
        (self.preview/'secret.json').write_text('PRIVATE_SENTINEL')
        for name in ['secret.json','index.html','.env','README.md','office.js.map','src/office.ts']:
            with self.subTest(name=name):
                response=self.client.get('/atelier/conception/'+name)
                self.assertEqual(response.status_code,404)
                self.assertNotIn('PRIVATE_SENTINEL',response.text)

    def test_missing_allowed_file_returns_404(self):
        (self.preview/'model.js').unlink()
        self.assertEqual(self.client.get('/atelier/conception/model.js').status_code,404)
        (self.preview/'index.html').unlink()
        self.assertEqual(self.client.get('/atelier/conception').status_code,404)

    def test_encoded_paths_and_symlinks_cannot_escape_preview(self):
        outside=self.root/'secret.txt';outside.write_text('PRIVATE_SENTINEL')
        for name in ['%2e%2e%2fsecret.txt','..%2fsecret.txt','%252e%252e%252fsecret.txt','%2Fetc%2Fpasswd','..%5csecret.txt']:
            with self.subTest(name=name):
                response=self.client.get('/atelier/conception/'+name)
                self.assertEqual(response.status_code,404)
                self.assertNotIn('PRIVATE_SENTINEL',response.text)
        (self.preview/'app.js').unlink();(self.preview/'app.js').symlink_to(outside)
        self.assertEqual(self.client.get('/atelier/conception/app.js').status_code,404)
        (self.preview/'index.html').unlink();(self.preview/'index.html').symlink_to(outside)
        self.assertEqual(self.client.get('/atelier/conception').status_code,404)

    def test_preview_does_not_unlock_or_proxy_private_api(self):
        with patch.object(portal,'manager') as manager:
            self.client.get('/atelier/conception')
            self.assertEqual(self.client.get('/atelier/api/snapshot').status_code,403)
            for path in ['/atelier/conception/api/snapshot','/atelier/conception/api/missions','/atelier/conception/private/config.json']:
                self.assertEqual(self.client.get(path).status_code,404)
            self.assertEqual(self.client.post('/atelier/conception',json={}).status_code,405)
            self.assertEqual(self.client.post('/atelier/conception/app.js',json={}).status_code,405)
            manager.assert_not_called()


if __name__=='__main__':unittest.main()
