"""Recette réelle Qdrant de retrait : témoins jetables, aucune génération."""
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import retention as r
from rag import catalogues as c
from rag.common import clients

def main():
    run='withdraw042_'+uuid4().hex[:12];fixture_root=ROOT/'.runtime'/run;folder=fixture_root/'projects/reference';folder.mkdir(parents=True)
    mission=fixture_root/'projects/missions'/(str(uuid4())+'-v1');mission.mkdir(parents=True);(mission/'sources').mkdir()
    q,ollama=clients();owned=[]
    report={'test_id':'WITHDRAWAL-042','generative_model_calls':0,'production_configuration_modified':False,
            'physical_business_copies_deleted':0,'status':'RUNNING','checks':{}}
    checks=report['checks']
    try:
        source=folder/'sources';source.mkdir()
        rows=[]
        for key,text in [('KEEP','Le témoin conservé possède sept bouées jaunes.'),('DROP','Le témoin à retirer possède trois tables bleues.')]:
            doc_id=key+'-'+run[-12:].upper();p=source/(doc_id+'.md');p.write_text(text)
            rows.append({'doc_id':doc_id,'path':str(p.relative_to(folder)),'url':'local:withdrawal/'+doc_id,
                         'sha256':c.sha(p),'version':'1','classification':'user_provided','observed_date':datetime.now(timezone.utc).date().isoformat()})
        manifest=folder/'sources-manifest.json';manifest.write_text(json.dumps({'documents':rows}))
        drop=rows[1];shutil.copyfile(source/(drop['doc_id']+'.md'),mission/'sources'/(drop['doc_id']+'.md'))
        (mission/'sources-manifest.json').write_text(json.dumps({'documents':[drop]}))
        collection=run+'_v1'
        if q.collection_exists(collection):raise ValueError('Collision de recette')
        owned.append(collection)
        cfg={'contexts':{'fixture':{'name':'Recette','catalogue':'fixture'}},'catalogues':{'fixture':{
            'manifest':str(manifest.relative_to(fixture_root)),'manifest_sha256':c.sha(manifest),'collection':collection,'max_age_days':30,'classification':'user_provided'}}}
        configfile=folder/'config.json';configfile.write_text(json.dumps(cfg));job={'context':'fixture','knowledge_binding':c.binding(cfg,'fixture')}
        c.index(fixture_root,cfg,'fixture',q,ollama)
        data=c.retrieve(fixture_root,cfg,job,'Combien de tables possède le témoin ?',q,ollama,[drop['doc_id']]);assert len(data)==1
        preview=r.plan(fixture_root,cfg,'fixture',drop['doc_id']);assert len(preview['inventory']['known_source_copies'])==2
        checks['inventory_detected_original_and_mission_copy']=True
        checks['old_archives_flagged_for_review']=len(preview['inventory']['encrypted_archives_to_review'])
        result=r.apply(fixture_root,configfile,preview);updated=json.loads(configfile.read_text())
        assert result['status']=='WITHDRAWN_FOR_FUTURE_USE' and result['copies_deleted']==0
        try:c.retrieve(fixture_root,updated,job,'tables',q,ollama,[drop['doc_id']])
        except ValueError:checks['existing_job_refused_after_withdrawal']=True
        else:raise AssertionError('Ancienne mission non refusée')
        assert r.apply(fixture_root,configfile,preview)['status']=='ALREADY_WITHDRAWN';checks['idempotent_apply']=True
        # Reactivating the old manifest under a new collection cannot clear the withdrawal.
        candidate=json.loads(json.dumps(updated));candidate['catalogues']['fixture']['collection']=run+'_blocked'
        try:c.load(fixture_root,candidate,'fixture')
        except ValueError:checks['old_document_cannot_return_via_new_collection']=True
        else:raise AssertionError('Réintroduction silencieuse')
        manifest2=folder/'manifest-v2.json';manifest2.write_text(json.dumps({'documents':[rows[0]]}))
        fresh=json.loads(json.dumps(updated));collection2=run+'_v2'
        if q.collection_exists(collection2):raise ValueError('Collision de recette')
        owned.append(collection2)
        fresh['catalogues']['fixture'].update(manifest=str(manifest2.relative_to(fixture_root)),manifest_sha256=c.sha(manifest2),collection=collection2)
        c.index(fixture_root,fresh,'fixture',q,ollama);freshjob={'context':'fixture','knowledge_binding':c.binding(fresh,'fixture')}
        found=c.retrieve(fixture_root,fresh,freshjob,'bouées',q,ollama)
        assert {x['doc_id'] for x in found}=={rows[0]['doc_id']};checks['remaining_document_usable_in_new_version']=True
        assert (source/(drop['doc_id']+'.md')).exists() and (mission/'sources'/(drop['doc_id']+'.md')).exists()
        checks['historical_copies_explicitly_preserved']=True
        # Simulate serializing/restoring the current control plane: tombstones survive.
        restored=json.loads(json.dumps(updated));assert c.withdrawn(restored,'fixture',drop['doc_id']);checks['current_registry_roundtrip_preserved']=True
        report['status']='PASS_WITHDRAWAL_NOT_ERASURE'
    except Exception as exc:
        report.update(status='FAILED',error_type=type(exc).__name__);raise
    finally:
        for name in owned:
            if q.collection_exists(name):q.delete_collection(name)
        shutil.rmtree(fixture_root)
        report['fixture_collections_and_files_removed']=all(not q.collection_exists(x) for x in owned) and not fixture_root.exists()
        (ROOT/'docs/recettes/retrait-source-042.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
