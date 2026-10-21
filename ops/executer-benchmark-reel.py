"""Supervision séquentielle réelle Paperclip, déclenchée une fois par n8n."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination.benchmark import WORK,STATE,PRIVATE,BRIEF_ID,MISSION,frozen_sources
from observability.tracing import traced,trace_id,flush

spec=importlib.util.spec_from_file_location('chain',ROOT/'ops/tester-chaine-complete.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
OUT=WORK/'execution'
PROJECT='c435f6bf-4e08-4b5e-b30e-d0e2486e2bef'
PARENT='716d1b43-0158-49a4-bec2-f851843286f9'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def instructions(stage):
    role='WRITER' if stage=='WRITER_REVISION' else ('QA' if stage=='QA_RECHECK' else stage)
    text=(WORK/'profils'/f'{role}.md').read_text()+'\n'+(WORK/'BRIEF-AGENTS.md').read_text()
    text+='\nCWD autorisé : '+str(WORK)+'. Lire seulement ce projet ; écrire uniquement dans execution/. Pas de réseau, secrets, autres projets, sous-agents ou changements système. Terminer après tes fichiers.\n'
    if stage=='CMO':text+='Analyser le corpus puis produire uniquement execution/plan-cmo.md : méthode, segmentation, éléments à comparer, contradictions, limites et critères QA. Ne pas rédiger le rapport final.\n'
    elif stage=='WRITER':text+='Lire execution/plan-cmo.md. Produire execution/benchmark-agents.md et execution/comparatif.json conformes au brief. Ne pas produire de verdict QA.\n'
    elif stage=='WRITER_REVISION':text+='Lire execution/controle-qualite.md et verdict-qa.json. Corriger uniquement les défauts signalés dans benchmark-agents.md et comparatif.json. Consigner les corrections dans execution/corrections-writer.md. Une seule correction autorisée.\n'
    else:text+='Contrôler indépendamment execution/plan-cmo.md, benchmark-agents.md et comparatif.json contre les sources. Produire seulement execution/controle-qualite.md et verdict-qa.json selon le schéma demandé. Ne modifier ni plan ni rapport ni comparatif.\n'
    return text

def validate():
    data=json.loads((OUT/'comparatif.json').read_text())
    ids={r['doc_id'] for r in frozen_sources()['documents']}
    if set(data)!={'mission_id','actors','recommendations','publication_authorized'} or data['mission_id']!=MISSION or data['publication_authorized'] is not False:raise ValueError('Comparatif hors schéma')
    if len(data['actors'])!=7 or len(data['recommendations'])!=5:raise ValueError('Couverture du comparatif incorrecte')
    for actor in data['actors']:
        if set(actor)!={'name','role','source_ids','observations','unknowns'} or not actor['source_ids'] or not set(actor['source_ids'])<=ids:raise ValueError('Acteur sans source autorisée')
    for row in data['recommendations']:
        if set(row)!={'priority','action','evidence_ids','hypothesis','validation'} or row['hypothesis'] is not True or not row['evidence_ids'] or not set(row['evidence_ids'])<=ids:raise ValueError('Recommandation invalide')
    result=json.loads((OUT/'verdict-qa.json').read_text())
    if set(result)!={'verdict','report_sha256','comparison_sha256','findings','publication_authorized'} or result['publication_authorized'] is not False or result['verdict'] not in {'PASS','NEEDS_REVISION','BLOCKED'} or not isinstance(result['findings'],list):raise ValueError('Verdict invalide')
    if result['report_sha256']!=sha(OUT/'benchmark-agents.md') or result['comparison_sha256']!=sha(OUT/'comparatif.json'):raise ValueError('Verdict sur des fichiers différents')
    if result['verdict']=='PASS' and result['findings']:raise ValueError('PASS avec défauts')
    return result

def comment(issue,text):c.r.api('POST','/issues/'+issue+'/comments',{'body':text})

def main():
    resume='--resume-git-preflight' in sys.argv[1:]
    previous=json.loads(STATE.read_text()) if STATE.exists() else None
    if previous:
        failed=previous.get('steps',{}).get('CMO',{})
        if not resume or previous['status']!='STOPPED_REVIEW_REQUIRED' or set(previous['steps'])!={'CMO'} or failed.get('status')!='failed' or not failed.get('restored_and_paused') or 'has no .git metadata' not in failed.get('error',''):
            raise SystemExit('Reprise automatique interdite : revue opérateur nécessaire.')
        run=c.r.api('GET','/heartbeat-runs/'+failed['run_id'])
        if run['status']!='failed' or 'has no .git metadata' not in (run.get('error') or ''):raise RuntimeError('Échec différent de la précondition Git')
    elif resume:raise RuntimeError('Aucun état à reprendre')
    frozen_sources()
    if not (WORK/'contexte-rag.json').exists():raise RuntimeError('Contexte RAG absent')
    OUT.mkdir(exist_ok=True)
    if any(OUT.iterdir()):raise RuntimeError('Dossier de sortie non vide')
    PRIVATE.mkdir(mode=0o700,exist_ok=True)
    protected=[p for p in WORK.rglob('*') if p.is_file() and OUT not in p.parents and '.git' not in p.parts and p!=STATE]
    protected+=list((ROOT/'agents').glob('*.md'))
    protected+=list((ROOT/'projects/campaign-demo/recette-n8n-001').glob('*'))
    protected=[p for p in protected if p.is_file()]
    baseline={str(p):sha(p) for p in protected}
    agents=c.r.api('GET','/companies/'+c.r.COMPANY+'/agents')
    if not all(a['status']=='paused' for a in agents):raise RuntimeError('Des agents sont déjà actifs')
    parent=c.r.api('GET','/issues/'+PARENT)
    if parent['projectId']!=PROJECT:raise RuntimeError('Projet parent incorrect')
    c.OUT=OUT;c.STATE=STATE;c.PRIVATE=PRIVATE;c.TEST=MISSION;c.ADAPTER_CWD=WORK
    c.INCOMING={'brief_id':BRIEF_ID};c.instructions=instructions
    c.state={'mission_id':MISSION,'brief_id':BRIEF_ID,'parent_issue_id':PARENT,'parent_identifier':'LAB-29','status':'RUNNING','steps':{},'human_decision':'PENDING','publication_authorized':False,'source_manifest_sha256':sha(WORK/'sources-manifest.json'),'agency_profiles_sha256':sha(WORK/'profils/MANIFEST.json'),'dispatch':'n8n -> supervisor -> sequential Paperclip agents; no agent network delegation'}
    if previous:
        if c.state['source_manifest_sha256']!=previous['source_manifest_sha256'] or c.state['agency_profiles_sha256']!=previous['agency_profiles_sha256']:raise RuntimeError('Entrées modifiées depuis le précontrôle')
        c.state['incidents']=[{'previous_state':previous,'recovery':'Création du dépôt Git local, reprise opérateur explicite du même CMO avant appel modèle ; tâches conservées.'}]
    c.save()
    with traced('benchmark.agents.chain',{'brief.id':BRIEF_ID,'paperclip.issue_id':PARENT,'openinference.span.kind':'CHAIN'},traceparent=os.environ.get('CHAIN_TRACEPARENT')) as span:
        try:
            c.r.api('PATCH','/issues/'+PARENT,{'status':'in_progress','assigneeUserId':'local-board','description':'Mission réelle en cours via n8n, Qdrant/Ollama, CMO → Writer → QA Paperclip et Phoenix. Le rapport initial BENCHMARK.md était une préparation manuelle ; il ne vaut pas résultat des agents. Les vrais livrables seront ajoutés ici après contrôle. Sources publiques bornées ; aucune publication.'})
            tasks={}
            for role in ['CMO','WRITER','QA']:
                if previous:
                    task=c.r.api('GET','/issues/'+previous['tasks'][role]['id'])
                    if task['projectId']!=PROJECT or task['parentId']!=PARENT or task['assigneeAgentId']!=c.AGENTS[role]:raise RuntimeError('Tâche de reprise différente')
                    c.update(task['id'],'backlog');tasks[role]=task
                else:
                    tasks[role]=c.r.api('POST','/companies/'+c.r.COMPANY+'/issues',{'projectId':PROJECT,'parentId':PARENT,'assigneeAgentId':c.AGENTS[role],'status':'backlog','title':'Benchmark réel La Belle Table — '+role,'description':'Mission réelle LBT-BENCHMARK-001. Lire BRIEF-AGENTS.md, les sources autorisées et les instructions temporaires adaptées Agency Agents. Sorties dans execution/. Pas de publication. Lancement et transmission par superviseur.'})
            c.state['tasks']={role:{'id':task['id'],'identifier':task['identifier']} for role,task in tasks.items()};c.save()
            for role in ['CMO','WRITER','QA']:
                if role=='QA':before={p.name:sha(p) for p in OUT.iterdir() if p.is_file()}
                c.launch(role,tasks[role])
                if role=='QA' and any(sha(OUT/name)!=digest for name,digest in before.items()):raise RuntimeError('QA a modifié un livrable amont')
                name={'CMO':'plan-cmo.md','WRITER':'benchmark-agents.md','QA':'controle-qualite.md'}[role]
                artifact=OUT/name
                if not artifact.is_file():raise RuntimeError('Livrable absent : '+name)
                comment(tasks[role]['id'],'## Livrable réel '+role+'\n\n'+artifact.read_text()+'\n\nRun : '+c.state['steps'][role]['run_id'])
                comment(PARENT,role+' terminé : '+tasks[role]['identifier']+'. Run '+c.state['steps'][role]['run_id']+'. Livrable visible dans le commentaire de la sous-tâche.')
            result=validate()
            if result['verdict']=='NEEDS_REVISION':
                for name in ['benchmark-agents.md','comparatif.json','controle-qualite.md','verdict-qa.json']:(OUT/('initial-'+name)).write_bytes((OUT/name).read_bytes())
                c.launch('WRITER_REVISION',tasks['WRITER'])
                before={name:sha(OUT/name) for name in ['benchmark-agents.md','comparatif.json','plan-cmo.md']}
                c.launch('QA_RECHECK',tasks['QA'])
                if any(sha(OUT/name)!=digest for name,digest in before.items()):raise RuntimeError('QA a modifié la correction')
                result=validate()
                comment(tasks['WRITER']['id'],'## Version corrigée\n\n'+(OUT/'benchmark-agents.md').read_text())
                comment(tasks['QA']['id'],'## Relecture de la correction\n\n'+(OUT/'controle-qualite.md').read_text())
            c.state['qa_verdict']=result;c.state['status']='PASS_AWAITING_HUMAN' if result['verdict']=='PASS' else 'REVIEW_REQUIRED'
            for role,task in tasks.items():c.update(task['id'],'done' if result['verdict']=='PASS' else 'in_review')
            c.r.api('PATCH','/issues/'+PARENT,{'status':'in_review','description':'# Benchmark exécuté par les agents — '+result['verdict']+'\n\n'+(OUT/'benchmark-agents.md').read_text()+'\n\n## Contrôle indépendant\n\n'+(OUT/'controle-qualite.md').read_text()+'\n\nValidation humaine encore attendue. Aucun envoi ou publication. Préparation manuelle conservée séparément dans BENCHMARK.md.'})
        except Exception as exc:
            c.state.update(status='STOPPED_REVIEW_REQUIRED',error=type(exc).__name__+': '+str(exc));c.update(PARENT,'in_review')
            comment(PARENT,'Arrêt contrôlé de la mission réelle : '+c.state['error']+'. Aucune réussite globale déclarée ; voir les sous-tâches et runs réellement exécutés.')
            from opentelemetry.trace import Status,StatusCode
            span.set_status(Status(StatusCode.ERROR))
        finally:
            c.state['trace_id']=trace_id(span)
            c.state['inputs_unchanged']=all(sha(Path(p))==h for p,h in baseline.items())
            c.state['all_agents_paused']=all(a['status']=='paused' for a in c.r.api('GET','/companies/'+c.r.COMPANY+'/agents'))
            if not c.state['inputs_unchanged'] or not c.state['all_agents_paused']:
                c.state['status']='STOPPED_REVIEW_REQUIRED'
                c.state['error']='Postconditions de conservation des entrées ou de pause non satisfaites'
                comment(PARENT,c.state['error']+' : aucune réussite globale déclarée.')
            c.state['artifact_hashes']={p.name:sha(p) for p in OUT.iterdir() if p.is_file()};c.save()
    flush()
    print(json.dumps({'status':c.state['status'],'steps':list(c.state['steps']),'error':c.state.get('error')},ensure_ascii=False),flush=True)

if __name__=='__main__':main()
