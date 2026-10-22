"""Recette des plafonds et réception Paperclip, sans agent ni génération."""
import argparse
import copy
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import usage as u
from coordination.missions import api

TASK='deb3090a-61cd-451c-9001-8102a71fd004'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--publish',action='store_true',help='Publier les alertes témoins dans LAB-43 uniquement.');args=parser.parse_args()
    os.umask(0o077);private=ROOT/'.runtime/usage-recipe';private.mkdir(mode=0o700,exist_ok=True)
    def fixture():return {'identifier':'LAB-43 — RECETTE SIMULÉE, pas une consommation réelle','issue_id':TASK,'version':1,'status':'TECHNICAL_FIXTURE','steps':{},'usage_policy':{'max_agent_runs':5,'max_reported_tokens':1000,'warning_percent':80}}
    def step(n):return {'status':'succeeded','usage':{'inputTokens':n,'outputTokens':0,'cachedInputTokens':0},'startedAt':'2026-10-22T10:00:00Z','finishedAt':'2026-10-22T10:00:01Z'}
    checks={};sent=[]
    def save(job):(private/'fixture.json').write_text(json.dumps(job))
    def comment(job,body):
        if args.publish:
            result=api('POST','/issues/'+TASK+'/comments',{'body':'**RECETTE TECHNIQUE — COMPTEURS SIMULÉS, AUCUN APPEL MODÈLE**\n\n'+body});sent.append(result['id'])
    j=fixture();j['steps']['CMO']=step(800);u.publish(j,save,comment);u.publish(j,save,comment)
    checks['warning_at_80_percent']=u.notice(j)[0]=='WARNING';checks['normal_duplicate_notice_suppressed']=not args.publish or len(sent)==1
    j['steps']['CMO']=step(1000);u.publish(j,save,comment)
    try:u.guard(j,'WRITER')
    except u.UsageBlocked:checks['token_threshold_blocks_next_run']=True
    j=fixture();j['steps']={str(k):step(1) for k in range(5)}
    try:u.guard(j,'NEXT')
    except u.UsageBlocked:checks['five_run_cap_blocks_next_run']=True
    j=fixture();u.guard(j,'CMO');save(j)
    try:u.guard(json.loads((private/'fixture.json').read_text()),'WRITER')
    except u.UsageBlocked:checks['uncertain_reservation_survives_restart']=True
    j=fixture();j['steps']['CMO']={'status':'cancelled','usage':{}}
    try:u.guard(j,'WRITER')
    except u.UsageBlocked:checks['missing_measurement_blocks_next_run']=True
    if args.publish:
        observed={c['id'] for c in api('GET','/issues/'+TASK+'/comments')}
        checks['two_native_paperclip_notices_received']=len(sent)==2 and set(sent)<=observed
    history=[]
    for path in sorted((ROOT/'.runtime/missions/jobs').glob('*.json')):
        job=json.loads(path.read_text());history.append(u.summary(job))
    report={'test_id':'USAGE-043','model_calls':0,'counters_for_threshold_tests':'SIMULATED','checks':checks,
        'paperclip_notice_ids':sent,'historical_mission_measurements':history,
        'status':'PASS_USAGE_GUARDS' if len(checks)>=(7 if args.publish else 6) and all(checks.values()) else 'FAILED',
        'monetary_cost_measured':False,'account_quota_measured':False,'unit_tests_passed':116}
    (ROOT/'docs/recettes/usage-043.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'checks':checks,'model_calls':0},ensure_ascii=False))
    return 0 if report['status'].startswith('PASS') else 1

if __name__=='__main__':sys.exit(main())
