"""Indexer un contexte enregistré par configuration, sans mission codée en dur."""
import argparse
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import missions as m
from rag.common import clients,embed,chunks
from rag.policy import validate_vectors
from qdrant_client import models as qm

def main():
    cfg=m.config();parser=argparse.ArgumentParser();parser.add_argument('--context',choices=sorted(cfg['contexts']),required=True);args=parser.parse_args()
    manifest,rows=m.sources(args.context,cfg);catalogue=cfg['catalogues'][cfg['contexts'][args.context]['catalogue']];collection=catalogue['collection'];q,ollama=clients()
    expected={(row['doc_id'],i):(row,text) for row in rows for i,text in enumerate(chunks((manifest.parent/row['path']).read_text()))}
    if q.collection_exists(collection):
        points,offset=q.scroll(collection,limit=len(expected)+1,with_payload=True,with_vectors=False)
        if offset or len(points)!=len(expected):raise ValueError('Collection existante différente : créer une nouvelle version de catalogue et collection')
        for point in points:
            p=point.payload;row,text=expected[(p['doc_id'],p['chunk'])]
            if p['text']!=text or p['sha256']!=row['sha256'] or p['classification']!=row['classification']:raise ValueError('Collection existante obsolète ou altérée')
        print('Index existant conforme :',collection,len(points),'fragments');return
    points=[];dimension=None
    for row in rows:
        texts=list(chunks((manifest.parent/row['path']).read_text()));vectors=embed(ollama,texts);dimension=validate_vectors(vectors,len(texts),dimension)
        for i,(text,vector) in enumerate(zip(texts,vectors)):points.append(qm.PointStruct(id=str(uuid4()),vector=vector,payload={**row,'text':text,'chunk':i}))
    q.create_collection(collection,vectors_config=qm.VectorParams(size=dimension,distance=qm.Distance.COSINE));q.upsert(collection,points=points,wait=True)
    if q.count(collection,exact=True).count!=len(points):raise ValueError('Index incomplet')
    print('Index créé :',collection,len(rows),'documents,',len(points),'fragments')

if __name__=='__main__':main()
