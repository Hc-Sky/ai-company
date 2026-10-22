"""Prévisualiser puis appliquer un retrait, sans effacement de copie historique."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import missions as m,retention as r
from coordination.lifecycle import maintenance
from rag import catalogues as c

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--context');parser.add_argument('--doc-id');parser.add_argument('--apply',type=Path);args=parser.parse_args();os.umask(0o077)
    plans=ROOT/'.runtime/missions/withdrawal-plans';plans.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not args.apply:
        if not args.context or not args.doc_id:parser.error('Préciser --context et --doc-id pour prévisualiser')
        data=r.plan(ROOT,m.config(),args.context,args.doc_id);path=plans/(data['plan_id']+'.json');path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'status':'PREVIEW_ONLY','plan':str(path),**data['inventory']},ensure_ascii=False));return
    if args.context or args.doc_id:parser.error('--apply utilise exclusivement le plan déjà prévisualisé')
    if not maintenance():raise ValueError('Activer la maintenance avant un retrait')
    path=c.inside(args.apply.absolute(),plans)
    data=json.loads(path.read_text());r.verify_plan(data)
    with (m.PRIVATE/'dispatch.lock').open('a') as dispatch,(m.PRIVATE/'agents.lock').open('a') as agents:
        fcntl.flock(dispatch,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(agents,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for p in m.JOBS.glob('*.json'):
            if json.loads(p.read_text())['status'] in m.ACTIVE:raise ValueError('Mission active : retrait refusé')
        cfg=m.config();live=m.api('GET','/companies/'+cfg['company_id']+'/live-runs')
        team=m.api('GET','/companies/'+cfg['company_id']+'/agents')
        if live or any(a['status']!='paused' for a in team):raise ValueError('Agents à arrêter avant retrait')
        result=r.apply(ROOT,m.CONFIG,data)
    print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':main()
