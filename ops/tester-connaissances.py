"""Recette documentaire réelle avec corpus témoin jetable ; zéro génération IA."""
import copy,importlib.util,json,shutil,sys,time
from datetime import datetime,timezone,timedelta
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from rag import catalogues as c
from rag.common import clients
s=importlib.util.spec_from_file_location('revision',ROOT/'ops/reviser-catalogue.py');r=importlib.util.module_from_spec(s);s.loader.exec_module(r)
q,ollama=clients();run='recipe042_'+uuid4().hex[:10];folder=ROOT/'projects'/run;folder.mkdir();owned=[]
report={'test_id':'KNOWLEDGE-042','started_at':datetime.now(timezone.utc).isoformat(),'generative_model_calls':0,'embedding_engine':'Ollama / nomic-embed-text','business_sources_modified':False,'status':'RUNNING','checks':{}}
checks=report['checks']
def pack(name,texts):
 p=folder/name;(p/'sources').mkdir(parents=True);rows=[]
 for iid,text in texts.items():
  f=p/'sources'/(iid+'.md');f.write_text(text)
  rows.append({'doc_id':iid,'path':'sources/'+iid+'.md','url':'local:recipe042/'+iid,'version':name,'classification':'user_provided','observed_date':datetime.now(timezone.utc).date().isoformat(),'sha256':c.sha(f)})
 m=p/'manifest.json';m.write_text(json.dumps({'documents':rows}));return m

def refused(name,fn):
 try:fn()
 except ValueError as exc:checks[name]={'refused':True,'reason':str(exc)};return
 raise AssertionError('Refus attendu : '+name)
try:
 a=pack('v1',{'A':'La salle de recette ALPHA possède exactement sept tables rondes.','RETIRED':'Le badge témoin RETRAIT42 appartient uniquement à la première version.'})
 b=pack('other',{'B':'Le local témoin BETA contient douze bouées jaunes.'})
 cfg={'contexts':{'a':{'catalogue':'a'},'b':{'catalogue':'b'}},'catalogues':{}}
 for context,m in [('a',a),('b',b)]:
  collection=run+'_'+context;owned.append(collection)
  cfg['catalogues'][context]={'manifest':str(m.relative_to(ROOT)),'manifest_sha256':c.sha(m),'collection':collection,'max_age_days':30,'classification':'user_provided'}
  c.index(ROOT,cfg,context,q,ollama)
 job={'context':'a','knowledge_binding':c.binding(cfg,'a')}
 result=c.retrieve(ROOT,cfg,job,'Combien de tables possède ALPHA ?',q,ollama,['A'])
 assert {x['doc_id'] for x in result}=={'A'} and all('BETA' not in x['text'] for x in result)
 checks['authorized_retrieval']={'passed':True,'doc_ids':['A'],'reference_fact_found':any('sept tables' in x['text'] for x in result)}
 assert checks['authorized_retrieval']['reference_fact_found']
 refused('foreign_source',lambda:c.retrieve(ROOT,cfg,job,'BETA',q,ollama,['B']))
 refused('changed_context',lambda:c.retrieve(ROOT,cfg,{**job,'context':'b'},'BETA',q,ollama))
 old_source=a.parent/'sources/A.md';original=old_source.read_text();old_source.write_text('ALTÉRATION RECETTE')
 refused('modified_original',lambda:c.retrieve(ROOT,cfg,job,'ALPHA',q,ollama));old_source.write_text(original)
 old_source.unlink();refused('deleted_original',lambda:c.retrieve(ROOT,cfg,job,'ALPHA',q,ollama));old_source.write_text(original)
 refused('expired_catalogue',lambda:c.bound(ROOT,cfg,job,datetime.now(timezone.utc)+timedelta(days=32)))
 collection=cfg['catalogues']['a']['collection'];points,_=q.scroll(collection,limit=10,with_payload=True,with_vectors=True)
 point=next(x for x in points if x.payload['doc_id']=='A');q.set_payload(collection,{'text':'ALTÉRATION INDEX'},points=[point.id],wait=True)
 refused('altered_index',lambda:c.retrieve(ROOT,cfg,job,'ALPHA',q,ollama));q.set_payload(collection,point.payload,points=[point.id],wait=True)
 v2=pack('v2',{'A':'La salle de recette ALPHA possède désormais neuf tables rondes.'})
 collection2=run+'_a_v2';owned.append(collection2)
 updated=r.candidate(ROOT,cfg,'a',str(v2.relative_to(ROOT)),collection2)
 configfile=folder/'config.json';configfile.write_text(json.dumps(cfg))
 indexed=r.publish(ROOT,configfile,cfg,updated,'a',q,ollama)
 refused('old_job_after_revision',lambda:c.retrieve(ROOT,updated,job,'ALPHA',q,ollama))
 newjob={'context':'a','knowledge_binding':c.binding(updated,'a')}
 result=c.retrieve(ROOT,updated,newjob,'Combien de tables possède ALPHA ?',q,ollama)
 assert {x['doc_id'] for x in result}=={'A'} and any('neuf tables' in x['text'] for x in result) and all('RETRAIT42' not in x['text'] for x in result)
 refused('retired_source_after_revision',lambda:c.retrieve(ROOT,updated,newjob,'badge',q,ollama,['RETIRED']))
 checks['revision_activation']={'passed':True,'new_reference_fact_found':True,'old_document_absent':True,'active_configuration_matches':json.loads(configfile.read_text())==updated,'fragments':indexed['fragments']}
 checks['real_catalogues']={}
 actual=json.loads((ROOT/'coordination/missions-config.json').read_text())
 for context in ['laboratoire','la-belle-table']:
  j={'context':context,'knowledge_binding':c.binding(actual,context)}
  data=c.retrieve(ROOT,actual,j,'Quelles capacités et informations sont documentées ?',q,ollama)
  _,rows=c.load(ROOT,actual,context);assert {x['doc_id'] for x in data}=={x['doc_id'] for x in rows}
  checks['real_catalogues'][context]={'documents_verified':len(rows),'fragments_retrieved':len(data)}
 report['status']='PASS_RETRIEVAL_AND_REVISION'
except Exception as exc:
 report.update(status='FAILED',error_type=type(exc).__name__)
 raise
finally:
 for collection in owned:
  if q.collection_exists(collection):q.delete_collection(collection)
 shutil.rmtree(folder)
 report['temporary_collections_removed']=all(not q.collection_exists(x) for x in owned)
 report['temporary_sources_removed']=not folder.exists()
 report['os_agent_read_isolation_proven']=False
 report['confidential_data_allowed']=False
 report['completed_at']=datetime.now(timezone.utc).isoformat()
 (ROOT/'docs/recettes/connaissances-042.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
