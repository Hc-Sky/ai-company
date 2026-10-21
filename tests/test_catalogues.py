import copy
from datetime import datetime,timezone
import json
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from rag import catalogues as c

NOW=datetime(2026,10,21,tzinfo=timezone.utc)

class CatalogueTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        self.folder=self.root/'projects/a';(self.folder/'sources').mkdir(parents=True)
        self.source=self.folder/'sources/A.md';self.source.write_text('Une source de recette non confidentielle.')
        self.row={'doc_id':'A','path':'sources/A.md','classification':'user_provided','version':'1','url':'local:test/a','observed_date':'2026-10-21','sha256':c.sha(self.source)}
        self.manifest=self.folder/'manifest.json';self.manifest.write_text(json.dumps({'documents':[self.row]}))
        self.cfg={'contexts':{'a':{'catalogue':'cat-a'},'b':{'catalogue':'cat-b'}},'catalogues':{'cat-a':{'manifest':'projects/a/manifest.json','manifest_sha256':c.sha(self.manifest),'collection':'test_a_001','classification':'user_provided','max_age_days':30}}}
        self.cfg['catalogues']['cat-b']={**self.cfg['catalogues']['cat-a'],'collection':'test_b_001'}
        self.job={'context':'a','knowledge_binding':c.binding(self.cfg,'a')}

    def test_authorized_source_is_loaded(self):
        self.assertEqual(c.bound(self.root,self.cfg,self.job,NOW)[1][0]['doc_id'],'A')

    def test_other_context_cannot_reuse_binding(self):
        with self.assertRaises(ValueError):c.bound(self.root,self.cfg,{**self.job,'context':'b'},NOW)

    def test_revision_of_manifest_or_collection_invalidates_old_job(self):
        for key,value in [('manifest_sha256','new'),('collection','test_a_002')]:
            cfg=copy.deepcopy(self.cfg);cfg['catalogues']['cat-a'][key]=value
            with self.assertRaisesRegex(ValueError,'remplacée'):c.bound(self.root,cfg,self.job,NOW)

    def test_disabled_context_and_revoked_catalogue_are_refused(self):
        for target in [self.cfg['contexts']['a'],self.cfg['catalogues']['cat-a']]:
            target['enabled']=False
            with self.assertRaises(ValueError):c.bound(self.root,self.cfg,self.job,NOW)
            target.pop('enabled')

    def test_removed_catalogue_is_refused(self):
        del self.cfg['catalogues']['cat-a']
        with self.assertRaises(ValueError):c.bound(self.root,self.cfg,self.job,NOW)

    def test_change_and_deletion_of_original_block_old_workspace(self):
        self.source.write_text('changed')
        with self.assertRaisesRegex(ValueError,'modifiée'):c.bound(self.root,self.cfg,self.job,NOW)
        self.source.unlink()
        with self.assertRaisesRegex(ValueError,'supprimée'):c.bound(self.root,self.cfg,self.job,NOW)

    def test_manifest_deletion_is_refused(self):
        self.manifest.unlink()
        with self.assertRaises(ValueError):c.bound(self.root,self.cfg,self.job,NOW)

    def test_expired_and_future_sources_are_refused(self):
        for when in [datetime(2026,12,1,tzinfo=timezone.utc),datetime(2026,10,1,tzinfo=timezone.utc)]:
            with self.assertRaisesRegex(ValueError,'expirée'):c.bound(self.root,self.cfg,self.job,when)

    def test_intermediate_symlink_is_refused_even_inside_allowed_tree(self):
        (self.folder/'linked').symlink_to(self.folder/'sources',target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symbolique'):c.inside(self.folder/'linked/A.md',self.root/'projects')

    def test_unknown_source_is_refused_before_index_or_embedding(self):
        q=Mock();ollama=Mock()
        with patch.object(c,'bound',return_value=(self.manifest,[self.row])),patch.object(c,'embed') as embed:
            with self.assertRaisesRegex(ValueError,'hors contexte'):c.retrieve(self.root,self.cfg,self.job,'test',q,ollama,['B'])
            embed.assert_not_called();q.scroll.assert_not_called();q.query_points.assert_not_called()

    def test_corrupt_extra_missing_and_duplicate_fragments_are_refused(self):
        expected=c.expected_points(self.manifest,[self.row]);payload={**self.row,'chunk':0,'text':next(iter(expected.values()))[1]}
        for points in [[],[payload,payload],[{**payload,'doc_id':'OTHER'}],[{**payload,'sha256':'changed'}],[{**payload,'text':'changed'}],[{**payload,'version':'2'}],[{**payload,'url':'wrong'}],[{**payload,'chunk':-1}]]:
            q=Mock();q.scroll.return_value=([SimpleNamespace(payload=p) for p in points],None)
            with self.assertRaises(ValueError):c.verify_index(q,'test',expected)

    def test_query_result_revalidated_after_index_scan(self):
        expected=c.expected_points(self.manifest,[self.row]);payload={**self.row,'chunk':0,'text':next(iter(expected.values()))[1]}
        q=Mock();q.scroll.return_value=([SimpleNamespace(payload=payload)],None)
        q.query_points.return_value=SimpleNamespace(points=[SimpleNamespace(payload={**payload,'doc_id':'B'})])
        with patch.object(c,'bound',return_value=(self.manifest,[self.row])),patch.object(c,'embed',return_value=[[1.0,0.0]]):
            with self.assertRaises(ValueError):c.retrieve(self.root,self.cfg,self.job,'test',q,Mock())

    def test_failed_index_build_never_switches_active_configuration(self):
        spec=importlib.util.spec_from_file_location('revision',Path(__file__).resolve().parents[1]/'ops/reviser-catalogue.py')
        revision=importlib.util.module_from_spec(spec);spec.loader.exec_module(revision)
        path=self.root/'config.json';path.write_text(json.dumps(self.cfg));before=path.read_bytes()
        updated=copy.deepcopy(self.cfg);updated['catalogues']['cat-a']['collection']='test_a_002'
        with patch.object(c,'index',side_effect=RuntimeError('Index incomplete')):
            with self.assertRaises(RuntimeError):revision.publish(self.root,path,self.cfg,updated,'a',Mock(),Mock())
        self.assertEqual(path.read_bytes(),before)

    def test_concurrent_configuration_change_is_not_overwritten(self):
        spec=importlib.util.spec_from_file_location('revision',Path(__file__).resolve().parents[1]/'ops/reviser-catalogue.py')
        revision=importlib.util.module_from_spec(spec);spec.loader.exec_module(revision)
        path=self.root/'config.json';path.write_text(json.dumps(self.cfg))
        def index(*args):path.write_text('{"operator":"new change"}');return {}
        with patch.object(c,'index',side_effect=index):
            with self.assertRaisesRegex(ValueError,'pendant préparation'):revision.publish(self.root,path,self.cfg,self.cfg,'a',Mock(),Mock())
        self.assertEqual(json.loads(path.read_text()),{'operator':'new change'})

    def test_missing_binding_cannot_approve_a_result(self):
        from coordination import missions as m
        with patch.object(m,'config',return_value=self.cfg),patch.object(m,'work') as work:
            with self.assertRaises(ValueError):m.validate_result({'context':'a'})
            work.assert_not_called()

    def test_changed_context_file_prevents_final_validation(self):
        from coordination import missions as m
        folder=self.root/'contexts';folder.mkdir();path=folder/'a.md';path.write_text('Original context')
        self.cfg['contexts']['a']['file']='contexts/a.md'
        job={**self.job,'context_sha256':c.sha(path)};path.write_text('Changed context')
        with patch.object(m,'ROOT',self.root),patch.object(m,'config',return_value=self.cfg),patch.object(c,'bound'),patch.object(m,'work') as work:
            with self.assertRaisesRegex(ValueError,'Contexte entreprise modifié'):m.validate_result(job)
            work.assert_not_called()

if __name__=='__main__':unittest.main()
