"""Compteurs par version de mission, sans estimation de prix ou de quota compte."""
from datetime import datetime
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
POLICY=ROOT/'coordination/usage-policy.json'

class UsageBlocked(ValueError):pass

def policy():
    value=json.loads(POLICY.read_text())
    if set(value)!={'max_agent_runs','max_reported_tokens','warning_percent'}:raise ValueError('Politique de consommation invalide')
    for key in value:
        if type(value[key]) is not int or value[key]<=0:raise ValueError('Plafond de consommation invalide')
    if value['warning_percent']>=100:raise ValueError('Seuil d’alerte invalide')
    return value

def counter(value):return value if type(value) is int and value>=0 else None

def summary(job):
    stages=set(job.get('steps',{}))|set(job.get('usage_reservations',[]))
    rows=[];inputs=outputs=cached=0;unknown=[];seconds=0;durations_known=True
    for stage in sorted(stages):
        step=job.get('steps',{}).get(stage,{})
        measured=step.get('usage') or {}
        prompt=counter(measured.get('inputTokens'));completion=counter(measured.get('outputTokens'))
        cache=counter(measured.get('cachedInputTokens'))
        if prompt is None or completion is None:unknown.append(stage)
        else:inputs+=prompt;outputs+=completion
        if cache is not None:cached+=cache
        duration=None
        try:
            duration=(datetime.fromisoformat(step['finishedAt'].replace('Z','+00:00'))-datetime.fromisoformat(step['startedAt'].replace('Z','+00:00'))).total_seconds()
            if duration<0:raise ValueError('Durée négative')
            seconds+=duration
        except (KeyError,ValueError,TypeError):durations_known=False;duration=None
        rows.append({'stage':stage,'run_id':step.get('run_id'),'status':step.get('status','RESERVED_OR_UNCERTAIN'),
            'input_tokens':prompt,'output_tokens':completion,'cached_input_tokens':cache,
            'duration_seconds':duration,'billing_type':measured.get('billingType'),'reported_cost_status':measured.get('costStatus')})
    return {'identifier':job.get('identifier'),'version':job.get('version'),'status':job.get('status'),'moteur':job.get('moteur'),
        'agent_runs_or_reservations':len(stages),'input_tokens_known':inputs,'output_tokens_known':outputs,
        'reported_tokens_known':inputs+outputs,'cached_input_tokens_known':cached,
        'unknown_usage_stages':unknown,'usage_complete':not unknown,
        'agent_duration_seconds_known':round(seconds,3),'durations_complete':durations_known,
        'cost_amount':None,'cost_status':'unpriced','account_quota_remaining':None,'stages':rows}

def consomme(job):
    """Lancements et tokens comptés contre le plafond : une reprise ouvre son propre budget."""
    data=summary(job);base=job.get('usage_base') or {}
    return data['agent_runs_or_reservations']-base.get('runs',0),data['reported_tokens_known']-base.get('tokens',0)

def ouvrir_reprise(job):
    data=summary(job);job['usage_base']={'runs':data['agent_runs_or_reservations'],'tokens':data['reported_tokens_known']}

def effective_policy(job):
    if 'usage_policy' not in job:job['usage_policy']=copy.deepcopy(policy())
    # Validate the frozen policy by the same checks without accepting silent overrides.
    value=job['usage_policy']
    if set(value)!={'max_agent_runs','max_reported_tokens','warning_percent'} or any(type(v) is not int or v<=0 for v in value.values()) or value['warning_percent']>=100:raise UsageBlocked('Politique de mission invalide')
    return value

def guard(job,stage):
    limits=effective_policy(job);data=summary(job)
    if stage in set(job.get('steps',{}))|set(job.get('usage_reservations',[])):raise UsageBlocked('Étape déjà lancée ou réservée : revue nécessaire')
    if data['unknown_usage_stages']:raise UsageBlocked('Consommation inconnue après un lancement : étape suivante refusée')
    lancements,tokens=consomme(job)
    if lancements>=limits['max_agent_runs']:raise UsageBlocked('Plafond de lancements agents atteint')
    if tokens>=limits['max_reported_tokens']:raise UsageBlocked('Seuil de tokens déclarés atteint : étape suivante refusée')
    job.setdefault('usage_reservations',[]).append(stage)

def notice(job):
    data=summary(job);limits=effective_policy(job)
    level='INFO';lancements,tokens=consomme(job)
    if not data['usage_complete'] or lancements>=limits['max_agent_runs'] or tokens>=limits['max_reported_tokens']:level='STOP_NEXT_STAGE'
    elif tokens*100>=limits['max_reported_tokens']*limits['warning_percent'] or lancements*100>=limits['max_agent_runs']*limits['warning_percent']:level='WARNING'
    return level,data

def markdown(job):
    data=summary(job)
    limits=job.get('usage_policy')
    text=f"### Consommation — {data['identifier']} v{data['version']}\n\nLancements agents ou réservations : {data['agent_runs_or_reservations']}. Tokens déclarés connus : {data['reported_tokens_known']:,} (entrée {data['input_tokens_known']:,}, sortie {data['output_tokens_known']:,}). Entrée en cache : {data['cached_input_tokens_known']:,}, déjà comprise dans l’entrée, jamais additionnée une seconde fois.\n\n"
    text+=f"Durée cumulée connue des runs : {data['agent_duration_seconds_known']} s. Mesures de consommation : "+('complètes.' if data['usage_complete'] else 'incomplètes ; étapes concernées : '+', '.join(data['unknown_usage_stages'])+'.')
    if not data['durations_complete']:text+=' Durées partielles.'
    text+='\n\nCoût monétaire non chiffré ; quota restant du compte inconnu. Ces tokens ne sont pas un montant facturé ni un pourcentage de l’abonnement.'
    if job.get('usage_base'):text+=f"\n\nReprise après refus : budget propre, compté à partir de {job['usage_base']['tokens']:,} tokens et {job['usage_base']['runs']} lancements."
    if limits:text+=f"\n\nPlafonds de cette version : {limits['max_agent_runs']} lancements agents, seuil de {limits['max_reported_tokens']:,} tokens déclarés. Contrôle entre les runs : un run en cours peut dépasser le seuil."
    else:text+='\n\nMission historique : aucun nouveau plafond appliqué rétroactivement.'
    return text

def publish(job,save,comment):
    level,data=notice(job);body='Suivi usage : '+level+'\n\n'+markdown(job)
    digest=hashlib.sha256(body.encode()).hexdigest()
    job['usage_summary']=data
    if job.get('usage_notice_sha256')==digest:save(job);return
    # Send then persist: an interruption in between may duplicate a notice, never a run.
    comment(job,body);job['usage_notice_sha256']=digest;save(job)
