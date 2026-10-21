"""Test borné QA → correction Writer → QA sur une copie du lot LAB-22."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from observability.tracing import traced,trace_id,flush

spec=importlib.util.spec_from_file_location('chaine',ROOT/'ops/tester-chaine-complete.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
TEST='LAB-CORRECTION-001'
BRIEF='a3fe12be-bf50-4c59-a636-2d394ff97d81'
SOURCE=ROOT/'projects/campaign-demo/recette-n8n-001'
OUT=ROOT/'projects/campaign-demo/recette-correction-001'
STATE=ROOT/'docs/recettes/correction-reelle-001.json'
DEFECT='🎉🎉🎉 HÉÉÉÉ !!! TROP COOL, TROP COOL, TROP COOL !!! 🎉🎉🎉'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inject_defect(text):
    lines=text.splitlines(keepends=True)
    matches=[i for i,line in enumerate(lines) if line.startswith('## Brouillon 1')]
    if len(matches)!=1 or DEFECT in text:raise ValueError('Structure source inattendue')
    lines.insert(matches[0]+1,'\n'+DEFECT+'\n')
    return ''.join(lines)


def prepare_plan(text):
    text=text.replace('LAB-N8N-CHAINE-001',TEST).replace('recette-n8n-001/','recette-correction-001/')
    rows=text.splitlines()
    matches=[i for i,line in enumerate(rows) if line.startswith('Produire des textes nouveaux, un brouillon par angle')]
    if len(matches)!=1:raise ValueError('Plan source inattendu')
    rows[matches[0]]='Pour cette recette technique de correction, le seul lot à contrôler est `recette-correction-001/brouillons-linkedin.md`, dérivé du lot déjà approuvé. Les trois angles ci-dessus restent inchangés. Les fichiers individuels du lot source ne sont pas des livrables de cette recette. Le Writer corrige les défauts signalés dans le lot agrégé et consigne ses corrections dans `recette-correction-001/corrections-writer.md`. QA fournit `recette-correction-001/controle-qualite.md` et `recette-correction-001/verdict-qa.json`. Toute modification est limitée au dossier courant ; aucune publication.'
    calendar=[i for i,line in enumerate(rows) if line.startswith('Séquence relative, sans date de publication :')]
    if len(calendar)!=1:raise ValueError('Calendrier source inattendu')
    rows[calendar[0]]='Séquence de recette, sans date de publication : T0, copie du lot approuvé et injection du défaut éditorial ; T1, contrôle QA initial ; T2, correction du lot agrégé et consignation dans `corrections-writer.md` par Writer ; T3, relecture QA. Tout défaut restant arrête la correction automatique et impose une revue opérateur. Une réparation du cadrage de test après arrêt est tracée séparément et soumise à QA, sans deuxième correction des textes par Writer. Le superviseur assure les transmissions et statuts. Aucun envoi, publication, nouveau CMO ou validation humaine des contenus dérivés ne découle de cette recette.'
    rows.insert(2,'Copie de cadrage adaptée par le superviseur au test de correction ; aucune nouvelle stratégie ni validation humaine des contenus dérivés. Les règles et angles approuvés restent inchangés.')
    return '\n'.join(rows)+'\n'


def main():
    if STATE.exists() or OUT.exists():raise SystemExit('Recette déjà initialisée : aucun nouvel appel automatique.')
    approved=json.loads((ROOT/'docs/recettes/n8n-chaine-001.json').read_text())
    if approved.get('human_decision')!='APPROVED_CONTENT_ONLY':raise RuntimeError('Lot source non approuvé')
    if sha(SOURCE/'brouillons-linkedin.md')!=approved['human_validation']['draft_sha256']:
        raise RuntimeError('Lot source modifié')
    baseline={str(p.relative_to(ROOT)):sha(p) for name in ['recette-chaine-001','recette-n8n-001']
              for p in (ROOT/'projects/campaign-demo'/name).iterdir() if p.is_file()}
    for aid in c.AGENTS.values():
        if c.r.api('GET','/agents/'+aid)['status']!='paused':raise RuntimeError('Agent déjà actif')
    OUT.mkdir()
    (OUT/'plan-cmo.md').write_text(prepare_plan((SOURCE/'plan-cmo.md').read_text()))
    (OUT/'contexte-sources.json').write_bytes((SOURCE/'contexte-sources.json').read_bytes())
    original=(SOURCE/'brouillons-linkedin.md').read_text()
    (OUT/'brouillons-source-approuves.md').write_bytes((SOURCE/'brouillons-linkedin.md').read_bytes())
    adapted=original.replace('LAB-N8N-CHAINE-001',TEST).replace('recette-n8n-001/','recette-correction-001/')
    adapted=adapted.replace('Exactement trois textes nouveaux, un par angle approuvé ; les fichiers individuels sont des copies de ces trois mêmes brouillons pour la revue prévue par le plan CMO.','Trois textes issus du lot approuvé, copiés uniquement pour la recette technique de correction.')
    (OUT/'brouillons-linkedin.md').write_text(inject_defect(adapted))
    injected=sha(OUT/'brouillons-linkedin.md')
    c.TEST=TEST;c.OUT=OUT;c.STATE=STATE;c.PRIVATE=c.r.PRIVATE/'correction-001'
    c.PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    c.INCOMING={'brief_id':BRIEF}
    parent=c.r.api('POST','/companies/'+c.r.COMPANY+'/issues',{
        'title':TEST+' — rejet et correction réels',
        'description':'Test technique fictif sur une copie de LAB-22 approuvé. Défaut éditorial contrôlé ajouté par le superviseur après copie. Vérifier que QA le détecte, que Writer le corrige et que QA accepte la correction. Maximum trois runs : QA, Writer, QA. Ne constitue pas une nouvelle campagne ni une approbation des textes dérivés. Aucune publication.',
        'projectId':c.r.PROJECT,'status':'in_progress','assigneeUserId':'local-board'})
    c.state={'test_id':TEST,'brief_id':BRIEF,'status':'RUNNING','parent_issue_id':parent['id'],
             'parent_identifier':parent['identifier'],'steps':{},'publication_authorized':False,
             'human_decision':'NOT_REQUESTED_TECHNICAL_TEST_ONLY',
             'source_approved_draft_sha256':sha(SOURCE/'brouillons-linkedin.md'),
             'injected_draft_sha256':injected,'injected_defect':DEFECT,
             'scope':'Recette de correction sur copie ; ni nouvelle délégation CMO ni validation humaine de contenus dérivés.'}
    c.save()
    with traced('recette.correction-reelle',{'brief.id':BRIEF,'openinference.span.kind':'CHAIN',
                'paperclip.issue_id':parent['id'],'test.scenario':TEST}) as span:
        try:
            tasks={}
            for stage,aid in [('QA',c.r.QA),('WRITER',c.r.WRITER)]:
                tasks[stage]=c.r.api('POST','/companies/'+c.r.COMPANY+'/issues',{
                    'title':TEST+' — '+stage,'description':'Recette de correction sur copie. Sources et plan dans recette-correction-001/. Les instructions du superviseur cadrent ce test ; aucun envoi ni publication.',
                    'projectId':c.r.PROJECT,'parentId':parent['id'],'assigneeAgentId':aid,'status':'backlog'})
            result=c.review_loop(tasks['WRITER'],tasks['QA'])
            initial=json.loads((OUT/'verdict-qa-initial.json').read_text()) if (OUT/'verdict-qa-initial.json').exists() else result
            c.state.update(initial_qa_verdict=initial,final_qa_verdict=result)
            expected={'QA','WRITER_REVISION','QA_RECHECK'}
            if initial['verdict']!='NEEDS_REVISION' or result['verdict']!='PASS':
                raise RuntimeError('Le rejet suivi d’une correction acceptée n’est pas démontré')
            if set(c.state['steps'])!=expected or any(x['status']!='succeeded' for x in c.state['steps'].values()):
                raise RuntimeError('Nombre ou résultat des étapes inattendu')
            if initial['draft_sha256']!=injected or DEFECT in (OUT/'brouillons-linkedin.md').read_text():
                raise RuntimeError('Défaut non corrigé ou mauvais lot contrôlé')
            c.state['status']='PASS_REJECTION_CORRECTION'
            for item in tasks.values():c.update(item['id'],'done')
            c.update(parent['id'],'done')
        except Exception as exc:
            c.state.update(status='REVIEW_REQUIRED',error=str(exc))
            c.update(parent['id'],'in_review')
            from opentelemetry.trace import Status,StatusCode
            span.set_status(Status(StatusCode.ERROR))
        finally:
            c.state['trace_id']=trace_id(span)
            c.state['approved_artifacts_unchanged']=all(sha(ROOT/name)==digest for name,digest in baseline.items())
            agents=c.r.api('GET','/companies/'+c.r.COMPANY+'/agents')
            c.state['all_lab_agents_paused']=all(x['status']=='paused' for x in agents)
            c.state['artifact_hashes']={p.name:sha(p) for p in OUT.iterdir() if p.is_file()}
            c.save()
            if not c.state['approved_artifacts_unchanged'] or not c.state['all_lab_agents_paused']:
                raise RuntimeError('Postconditions de protection non satisfaites')
    flush()
    print(json.dumps({'status':c.state['status'],'parent':parent['identifier'],
                      'stages':list(c.state['steps']),'error':c.state.get('error')},ensure_ascii=False),flush=True)
    if c.state['status']!='PASS_REJECTION_CORRECTION':raise SystemExit(1)


if __name__=='__main__':main()
