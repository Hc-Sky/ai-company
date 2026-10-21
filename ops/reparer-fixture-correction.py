"""Réparations opérateur bornées du cadrage de test, sans nouvelle rédaction."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
spec=importlib.util.spec_from_file_location('correction',ROOT/'ops/tester-correction-reelle.py')
t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
from observability.tracing import traced,trace_id,flush


def main():
    c=t.c;c.TEST=t.TEST;c.OUT=t.OUT;c.STATE=t.STATE;c.PRIVATE=c.r.PRIVATE/'correction-001'
    c.INCOMING={'brief_id':t.BRIEF};c.state=json.loads(t.STATE.read_text())
    calendar_only='--calendar-only' in sys.argv
    expected={'QA','WRITER_REVISION','QA_RECHECK'}|({'QA_FIXTURE_RECHECK'} if calendar_only else set())
    if c.state['status']!='REVIEW_REQUIRED' or set(c.state['steps'])!=expected:
        raise SystemExit('État de réparation inattendu : aucune nouvelle revue lancée.')
    verdict=c.state['final_qa_verdict']
    if verdict['verdict']!='NEEDS_REVISION' or [x.get('id') for x in verdict['findings']]!=['QA-002']:
        raise RuntimeError('Un autre défaut demande une revue opérateur')
    if calendar_only and 'quatre livrables Writer' not in verdict['findings'][0].get('extrait',''):
        raise RuntimeError('Le dernier défaut ne concerne pas le calendrier attendu')
    for name,digest in c.state['artifact_hashes'].items():
        if t.sha(t.OUT/name)!=digest:raise RuntimeError('Artefact modifié depuis le dernier contrôle')
    baseline={str(p.relative_to(ROOT)):t.sha(p) for name in ['recette-chaine-001','recette-n8n-001']
              for p in (ROOT/'projects/campaign-demo'/name).iterdir() if p.is_file()}
    suffix='-avant-alignement-calendrier' if calendar_only else '-avant-reparation-fixture'
    for name in ['plan-cmo.md','controle-qualite.md','verdict-qa.json']:
        (t.OUT/(Path(name).stem+suffix+Path(name).suffix)).write_bytes((t.OUT/name).read_bytes())
    before=t.sha(t.OUT/'plan-cmo.md')
    (t.OUT/'plan-cmo.md').write_text(t.prepare_plan((t.SOURCE/'plan-cmo.md').read_text()))
    draft=t.sha(t.OUT/'brouillons-linkedin.md')
    record={
        'reason':'Le superviseur avait copié les chemins et livrables de LAB-22 dans le nouveau cas de test.',
        'scope':'Normalisation du cadrage de test ; aucun angle, fait, brouillon approuvé ou texte corrigé modifié.',
        'plan_before_sha256':before,'plan_after_sha256':t.sha(t.OUT/'plan-cmo.md'),
        'additional_qa_runs_allowed':1}
    c.state['calendar_alignment' if calendar_only else 'fixture_repair']=record
    c.state['status']='RUNNING'
    c.save()
    c.r.api('POST','/issues/'+c.state['parent_issue_id']+'/comments',{'body':'Le QA a corrigiblement rejeté le ton injecté, puis a maintenu le rejet à cause de références héritées dans la préparation du test. Le Writer a respecté son périmètre. Le superviseur corrige uniquement ces références dans la copie du plan, conserve les preuves et autorise une seule revue QA supplémentaire. Aucun nouveau Writer ni changement des textes approuvés.'})
    with traced('recette.fixture-repair',{'brief.id':t.BRIEF,'paperclip.issue_id':c.state['parent_issue_id'],
                'test.scenario':t.TEST,'openinference.span.kind':'CHAIN'}) as span:
        try:
            qa=c.r.api('GET','/issues/'+c.state['steps']['QA']['issue_id'])
            c.launch('QA_CADRAGE_FINAL' if calendar_only else 'QA_FIXTURE_RECHECK',qa)
            if t.sha(t.OUT/'brouillons-linkedin.md')!=draft:raise RuntimeError('QA a modifié les brouillons')
            final=c.verdict();c.state['final_qa_verdict']=final
            if final['verdict']!='PASS':raise RuntimeError('Défaut restant après la réparation unique du cas de test')
            if t.DEFECT in (t.OUT/'brouillons-linkedin.md').read_text():raise RuntimeError('Défaut éditorial toujours présent')
            c.state.update(status='PASS_REJECTION_CORRECTION',error=None)
            for role in ['QA','WRITER_REVISION']:c.update(c.state['steps'][role]['issue_id'],'done')
            c.update(c.state['parent_issue_id'],'done')
        except Exception as exc:
            c.state.update(status='REVIEW_REQUIRED',error=str(exc))
            c.update(c.state['parent_issue_id'],'in_review')
            from opentelemetry.trace import Status,StatusCode
            span.set_status(Status(StatusCode.ERROR))
        finally:
            c.state['calendar_alignment_trace_id' if calendar_only else 'fixture_repair_trace_id']=trace_id(span)
            c.state['approved_artifacts_unchanged']=all(t.sha(ROOT/name)==digest for name,digest in baseline.items())
            c.state['all_lab_agents_paused']=all(a['status']=='paused' for a in c.r.api('GET','/companies/'+c.r.COMPANY+'/agents'))
            c.state['artifact_hashes']={p.name:t.sha(p) for p in t.OUT.iterdir() if p.is_file()};c.save()
    flush()
    print(json.dumps({'status':c.state['status'],'error':c.state.get('error')},ensure_ascii=False),flush=True)
    if c.state['status']!='PASS_REJECTION_CORRECTION':raise SystemExit(1)


if __name__=='__main__':main()
