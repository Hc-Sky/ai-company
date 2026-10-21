"""Préparer un nouvel index et activer explicitement sa version en maintenance."""
import argparse
import copy
import fcntl
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import missions as m
from coordination.lifecycle import maintenance
from rag import catalogues as c
from rag.common import clients

def candidate(root,cfg,context,manifest,collection):
    updated=copy.deepcopy(cfg);cat_id=cfg['contexts'][context]['catalogue']
    if any(key!=context and row['catalogue']==cat_id for key,row in cfg['contexts'].items()):raise ValueError('Catalogue partagé : revue explicite des contextes nécessaire')
    if any(cat['collection']==collection for cat in cfg['catalogues'].values()):raise ValueError('Une nouvelle collection est obligatoire ; aucun remplacement en place')
    path=c.inside(root/manifest,root/'projects')
    updated['catalogues'][cat_id].update(manifest=str(path.relative_to(root)),manifest_sha256=c.sha(path),collection=collection)
    c.load(root,updated,context)
    return updated

def publish(root,config_path,cfg,updated,context,q,ollama):
    before=config_path.read_bytes()
    if json.loads(before)!=cfg:raise ValueError('Configuration modifiée avant préparation')
    result=c.index(root,updated,context,q,ollama)
    if config_path.read_bytes()!=before:raise ValueError('Configuration modifiée pendant préparation ; ancienne version conservée')
    c.load(root,updated,context)
    tmp=config_path.with_suffix('.tmp');tmp.write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n');os.replace(tmp,config_path)
    return result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--context',required=True);parser.add_argument('--manifest',required=True);parser.add_argument('--collection',required=True);parser.add_argument('--activate',action='store_true');args=parser.parse_args()
    cfg=m.config();updated=candidate(ROOT,cfg,args.context,args.manifest,args.collection)
    if not args.activate:
        print(json.dumps({'status':'PREVIEW','binding':c.binding(updated,args.context),'activation_required':True}));return
    if not maintenance():raise ValueError('Activation documentaire réservée à une maintenance explicite')
    with (m.PRIVATE/'dispatch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for p in m.JOBS.glob('*.json'):
            if json.loads(p.read_text())['status'] in m.ACTIVE:raise ValueError('Mission encore active')
        q,ollama=clients();result=publish(ROOT,m.CONFIG,cfg,updated,args.context,q,ollama)
    print(json.dumps({'status':'ACTIVATED','index':result,'old_missions_require_new_framing':True}))

if __name__=='__main__':main()
