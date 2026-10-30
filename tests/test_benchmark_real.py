import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from coordination import benchmark as b

@unittest.skipUnless(b.MANIFEST.exists(),'Données privées du laboratoire absentes')
class BenchmarkTests(unittest.TestCase):
    def test_closed_mission_schema(self):
        b.validate_body({'mission_id':b.MISSION,'publication_authorized':False})
        for value in [True,0,None,'false']:
            with self.assertRaises(ValueError):b.validate_body({'mission_id':b.MISSION,'publication_authorized':value})
        for body in [{'mission_id':'OTHER','publication_authorized':False},{'mission_id':b.MISSION,'publication_authorized':False,'command':'arbitrary'}]:
            with self.assertRaises(ValueError):b.validate_body(body)

    def test_denies_unauthenticated_context_and_dispatch(self):
        client=TestClient(b.app)
        for route in ['/context','/benchmark']:
            self.assertEqual(client.post(route,json={'mission_id':b.MISSION,'publication_authorized':False}).status_code,401)

    def test_dispatch_failure_never_automatically_replays(self):
        with TemporaryDirectory() as tmp:
            work=Path(tmp)/'work';work.mkdir();(work/'profils').mkdir()
            for name in ['sources-manifest.json','BRIEF-AGENTS.md','contexte-rag.json','profils/MANIFEST.json']:(work/name).write_text('{}')
            calls=[]
            def fail(*args,**kwargs):calls.append(args);raise OSError('simulated')
            with patch.object(b,'PRIVATE',Path(tmp)/'private'),patch.object(b,'WORK',work),patch.object(b,'MANIFEST',work/'sources-manifest.json'),patch.object(b,'STATE',work/'EXECUTION.json'),patch.object(b,'frozen_sources',return_value={}):
                body={'mission_id':b.MISSION,'publication_authorized':False}
                with self.assertRaises(OSError):b.accept(body,spawn=fail)
                result=b.accept(body,spawn=fail)
                self.assertTrue(result['existing']);self.assertEqual(len(calls),1)
                (work/'BRIEF-AGENTS.md').write_text('changed')
                with self.assertRaises(ValueError):b.accept(body,spawn=fail)
                self.assertEqual(len(calls),1)

    def test_source_tampering_is_rejected(self):
        with TemporaryDirectory() as tmp:
            work=Path(tmp);(work/'sources').mkdir()
            manifest=json.loads(b.MANIFEST.read_text())
            for row in manifest['documents']:(work/row['path']).write_bytes((b.WORK/row['path']).read_bytes())
            mf=work/'manifest.json';mf.write_text(json.dumps(manifest))
            with patch.object(b,'WORK',work),patch.object(b,'MANIFEST',mf):
                b.frozen_sources()
                (work/manifest['documents'][0]['path']).write_text('tampered')
                with self.assertRaises(ValueError):b.frozen_sources()

if __name__=='__main__':unittest.main()
