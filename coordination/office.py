"""Projection en lecture seule des missions vers le bureau. Aucun lancement de modèle."""
WAITING={'AWAITING_INFORMATION':'question','AWAITING_LAUNCH':'launch','AWAITING_RESULT':'result'}
FAILED={'failed','cancelled','timed_out'}


def project(missions,jobs,agents,runs,pending):
    """Les runs vivants font autorité. Les transitions ne proviennent que des étapes liées."""
    known={a['id'] for a in agents};members={aid:{'agent_id':aid,'running':False,'queued':False,'missions':[],'requests':[],'role':None} for aid in known};events=[]
    for r in runs:
        member=members.get(r.get('agentId'))
        if member:
            member['running'] |= r.get('status')=='running'
            member['queued'] |= r.get('status')=='queued'
    for mission in missions:
        iid=mission['id'];job=jobs.get(iid) or {};version=job.get('version');steps=list(job.get('steps',{}).items())
        # Chronological step order, stable across reloads. Legacy records without dates stay last.
        steps.sort(key=lambda kv:kv[1].get('startedAt') or kv[1].get('finishedAt') or '9999')
        previous=None
        for name,step in steps:
            aid=step.get('agent_id')
            if aid not in known:continue
            role=step.get('assigned_role') or ('CMO' if name.startswith('CMO') else 'QA' if name.startswith('QA') else name)
            members[aid]['role']=role
            run=step.get('run_id');start=step.get('startedAt');finish=step.get('finishedAt')
            entry={'id':iid,'identifier':mission['identifier'],'title':mission['title'],'technical':mission['technical'],'version':version,'stage':role}
            matching=any(r.get('agentId')==aid and r.get('id')==run and r.get('status') in {'running','queued'} for r in runs)
            if matching:members[aid]['missions'].append(entry)
            base={**entry,'agent_id':aid,'run_id':run}
            prefix=f'{iid}:{version}:{name}:{run}'
            if start and run:
                events.append({**base,'id':prefix+':start','kind':'start','at':start})
                if previous and previous['agent_id']!=aid and previous['finished_at']<=start:
                    events.append({**base,'id':prefix+':handoff','kind':'handoff','at':start,'from_agent_id':previous['agent_id'],'from_role':previous['role']})
            if finish and run and step.get('status') in {'succeeded',*FAILED}:
                events.append({**base,'id':prefix+':end','kind':'complete' if step['status']=='succeeded' else 'failure','at':finish})
            # Failed/skipped stages never imply a handoff.
            previous={'agent_id':aid,'finished_at':finish,'role':role} if finish and step.get('status')=='succeeded' else None
        if iid in pending and job.get('status') in WAITING and mission.get('status',job.get('status'))==job.get('status'):
            owner=next((s.get('agent_id') for _,s in reversed(steps) if s.get('agent_id') in known),None)
            if owner:
                members[owner]['requests'].append({'id':iid,'identifier':mission['identifier'],'title':mission['title'],'technical':mission['technical'],'kind':WAITING[job['status']]})
    return {'members':list(members.values()),'events':sorted(events,key=lambda e:(e['at'],e['id']))[-200:]}
