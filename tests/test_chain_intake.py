import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from coordination import service as c


def fixture():
    sources=[]
    for p,text,meta,digest in c.documents(c.ROOT/'knowledge/company'):
        sources.append({'doc_id':meta['doc_id'],'version':meta['version'],'source':'knowledge/company/'+p.name,
                        'content_hash':digest,'chunk':0,'text':next(c.chunks(text)),'score':.8})
    return {'brief_id':c.ARMED_BRIEF,'project_id':'campaign-demo',
            'objective':(c.ROOT/'projects/campaign-demo/brief.md').read_text(),
            'classification':'demo_public','content_source':'knowledge/company',
            'publication_authorized':False,'strategy_sha256':c.STRATEGY,'rag_context':{'sources':sources}}


@unittest.skipUnless((c.ROOT/'projects/campaign-demo/brief.md').exists(),'Données privées du laboratoire absentes')
class IntakeTests(unittest.TestCase):
    def test_rejects_widened_scope_and_tampered_source(self):
        good=fixture();c.validate_payload(good)
        for field,value in [('brief_id','../escape'),('project_id','other'),('publication_authorized',True),
                            ('objective','Nouvelle stratégie non approuvée'),('url','http://example.com')]:
            bad=copy.deepcopy(good);bad[field]=value
            with self.assertRaises((ValueError,KeyError)):c.validate_payload(bad)
        for field,value in [('text','Faux extrait'),('content_hash','0'*64),('version','999'),('chunk',-1),('score',float('nan'))]:
            bad=copy.deepcopy(good);bad['rag_context']['sources'][0][field]=value
            with self.assertRaises(ValueError):c.validate_payload(bad)

    def test_same_brief_spawns_only_once_even_after_dispatch_failure(self):
        for fail in [False,True]:
            with TemporaryDirectory() as td:
                calls=[]
                def launch(*a,**kw):
                    calls.append(a)
                    if fail:raise OSError('simulated')
                    return type('Process',(),{'pid':12345})()
                with patch.object(c,'PRIVATE',Path(td)),patch.object(c,'RESULT',Path(td)/'result.json'):
                    if fail:
                        with self.assertRaises(HTTPException):c.accept(fixture(),launch)
                    else:self.assertFalse(c.accept(fixture(),launch)['existing'])
                    self.assertTrue(c.accept(fixture(),launch)['existing'])
                    self.assertEqual(len(calls),1)

    def test_score_variation_does_not_create_another_mission(self):
        a=fixture();b=copy.deepcopy(a);b['rag_context']['sources'][0]['score']=.9
        self.assertEqual(c.validate_payload(a),c.validate_payload(b))

    def test_new_corpus_version_requires_new_authorization(self):
        body=fixture();body['rag_context']['sources'][0]['version']='2.0'
        rows=list(c.documents(c.ROOT/'knowledge/company'))
        first=rows[0];rows[0]=(first[0],first[1],dict(first[2],version='2.0'),first[3])
        with patch.object(c,'documents',return_value=rows):
            with self.assertRaises(ValueError):c.validate_payload(body)


if __name__=='__main__':unittest.main()
