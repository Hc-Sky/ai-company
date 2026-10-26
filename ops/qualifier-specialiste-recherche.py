"""Recette opérateur unique, configuration candidate privée, aucun accord métier."""
import copy
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import capabilities as cap,missions as m
from coordination.lifecycle import process_identity
from observability.tracing import flush


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


def main():
    private=ROOT/'.runtime/research-qualification'
    if private.exists():raise RuntimeError('Recette déjà préparée : revue explicite requise, aucun rejeu automatique')
    hire=json.loads((ROOT/'.runtime/research-specialist-agent.json').read_text())
    approval=m.api('GET','/approvals/'+hire['approval_id'])
    if approval['status']!='approved' or not approval.get('decidedByUserId'):raise RuntimeError('Recrutement non approuvé humainement')
    cfg=m.config();candidate=copy.deepcopy(cfg);candidate['specialists']['RESEARCH']['enabled']=True
    catalogue=cap.load();catalogue['version']+=1
    next(r for r in catalogue['capabilities'] if r['id']=='benchmark')['team']=cap.RESEARCH_TEAM
    g=module('qualification_manager',ROOT/'ops/gerer-laboratoire.py')
    w=module('qualification_worker',ROOT/'ops/executer-mission.py')
    proof={'status':'RUNNING','scope':'technical recipe only','business_approval':False,'operator_launch_confirmation':True,'active_catalogue_changed':False,'hire_approval_id':hire['approval_id'],'hire_approved_at':approval['decidedAt']}
    job=None
    with (ROOT/'.runtime/lifecycle.lock').open('a') as life:
        fcntl.flock(life,fcntl.LOCK_EX|fcntl.LOCK_NB)
        g.maintenance_on()
        with (m.PRIVATE/'dispatch.lock').open('a') as dispatch:
            fcntl.flock(dispatch,fcntl.LOCK_EX|fcntl.LOCK_NB)
            agent=m.api('GET','/agents/'+hire['agent_id'])
            if agent['companyId']!=cfg['company_id'] or agent['status'] not in {'idle','paused'}:raise RuntimeError('Candidat non disponible')
            m.api('POST','/agents/'+hire['agent_id']+'/pause',{});g.quiescent()
            private.mkdir(mode=0o700)
            staged_cfg=private/'config.json';staged_cap=private/'catalogue.json'
            staged_cfg.write_text(json.dumps(candidate,ensure_ascii=False,indent=2)+'\n');staged_cap.write_text(json.dumps(catalogue,ensure_ascii=False,indent=2)+'\n')
            m.CONFIG=staged_cfg;cap.CATALOGUE=staged_cap
            try:
                issue=m.api('POST','/companies/'+cfg['company_id']+'/issues',{
                    'projectId':cfg['inbox_project_id'],'status':'backlog','assigneeUserId':'local-board',
                    'title':'RECETTE — benchmark avec le spécialiste RESEARCH',
                    'description':'Contexte : La Belle Table\n\nRecette technique de LAB-69, sans commande métier ni diffusion. Pour l’opérateur du laboratoire, comparer Neranzoula et Lenôtre sur les plateaux documentés dans le corpus enregistré : offre, unités et prix si comparables, conditions de commande et inconnues. Livrer un comparatif Markdown court (400 à 600 mots) et deux pistes argumentées. Se limiter aux observations locales datées, sans nouvelle recherche ni actualisation des sites. Les données absentes restent inconnues. Le parcours à qualifier est celui du benchmark du catalogue fourni. L’opérateur validera uniquement le lancement technique ; le résultat sera contrôlé par QA, sans approbation métier ni publication.'})
                job={'issue_id':issue['id'],'identifier':issue['identifier'],'version':1,'brief_sha256':m.fingerprint(issue),'status':'FRAMING','phase':'frame','context':'la-belle-table','steps':{},'publication_authorized':False,'dispatch_at':time.time(),'pid':os.getpid(),'process_identity':process_identity(os.getpid()),'technical_recipe':'LAB-69'}
                m.save(job);proof['issue_id']=issue['id'];proof['identifier']=issue['identifier']
                g.MAINTENANCE.unlink()
                print('Cadrage réel de la recette '+issue['identifier'],flush=True)
                w.frame(job);m.save(job)
                if job['status']!='AWAITING_LAUNCH' or m.plan(job)['team']!=cap.RESEARCH_TEAM:raise RuntimeError('Cadrage candidat non prêt')
                card=m.interaction(job,'launch_interaction_id')
                if card['status']!='pending':raise RuntimeError('Carte technique inattendue')
                m.api('POST','/issues/'+issue['id']+'/interactions/'+card['id']+'/accept',{})
                job.update(status='EXECUTING',phase='execute');m.save(job)
                print('Production RESEARCH puis QA indépendant',flush=True)
                w.execute(job)
                if job['status']!='AWAITING_RESULT' or job['qa_verdict']['verdict']!='PASS':raise RuntimeError('Qualification QA non concluante')
                step=job['steps']['WRITER']
                if step['agent_id']!=hire['agent_id'] or step.get('assigned_role')!='RESEARCH':raise RuntimeError('Mauvais agent de production')
                if not all(s.get('status')=='succeeded' and s.get('restored_and_paused') for s in job['steps'].values()):raise RuntimeError('Restauration des agents non confirmée')
                result_card=m.interaction(job,'result_interaction_id')
                if result_card['status']!='pending':raise RuntimeError('La décision finale ne doit pas être acceptée dans cette recette')
                proof.update(status='PASS_CONTROLLED_SPECIALIST_PIPELINE',steps=job['steps'],qa_verdict=job['qa_verdict'],capabilities_binding=job['capabilities_binding'],specialists_binding=job['specialists_binding'],usage=job['usage_summary'],final_confirmation_before_closure='pending')
                m.api('PATCH','/issues/'+issue['id'],{'status':'done','comment':'Recette technique réussie : CMO → RESEARCH → QA, contrôle PASS, paramètres restaurés. Lancement accepté par opérateur sur une recette explicitement technique ; résultat non approuvé métier. Clôture sans accepter la confirmation finale.'})
                job['status']='TECHNICAL_RECIPE_COMPLETE';m.save(job)
            except Exception as exc:
                proof.update(status='FAILED_REQUIRES_REVIEW',error=type(exc).__name__+': '+str(exc))
                if job:
                    job.update(status='TECHNICAL_RECIPE_FAILED',error=proof['error']);m.save(job)
                raise
            finally:
                proof['agents']= [{'id':a['id'],'status':a['status']} for a in m.api('GET','/companies/'+cfg['company_id']+'/agents')]
                (ROOT/'docs/recettes/specialiste-recherche-069-qualification.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')
                g.maintenance_on();g.quiescent();g.MAINTENANCE.unlink()
                flush()
    print(proof['status'],flush=True)


if __name__=='__main__':main()
