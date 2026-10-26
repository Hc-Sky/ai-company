"""Questions natives et réponses humaines, liées à une version de mission."""
import re

MAX_ROUNDS=2

def natural_context(issue,cfg,select,normalize):
    text=(issue.get('description') or '')
    if not text.strip() or len(text)>6000 or len(issue['title'])>200:raise ValueError('Décrire une demande courte pour commencer.')
    if re.search(r'(?im)^\s*(?:Entreprise|Contexte)\s*:',text):return select(issue,cfg)
    body=normalize(issue['title']+' '+text);matches=[]
    for key,row in cfg['contexts'].items():
        names=[key,row['name'],*row.get('aliases',[])]
        if any(re.search(r'(?<!\w)'+re.escape(normalize(name))+r'(?!\w)',body) for name in names):matches.append(key)
    if len(matches)==1:
        key=matches[0]
        if not cfg['contexts'][key].get('enabled',True):raise ValueError('Ce contexte n’est pas activé.')
        return key
    return None

def ask(job,questions,api,save,purpose='clarify',cfg=None):
    round_id=len(job.get('dialogue',[]))+1
    if purpose=='clarify' and sum(x['purpose']=='clarify' for x in job.get('dialogue',[]))>=MAX_ROUNDS:raise ValueError('Deux échanges de clarification ont déjà eu lieu : revue opérateur nécessaire.')
    prompts=[q.strip() for q in questions if isinstance(q,str) and q.strip()]
    if not 1<=len(prompts)<=3 or len(set(prompts))!=len(prompts) or any(len(q)>600 for q in prompts):raise ValueError('Poser entre une et trois questions distinctes.')
    entries=[{'id':'q'+str(i+1),'prompt':text,'required':True,'answerMode':'text','textValidation':{'minLength':1,'maxLength':2000}} for i,text in enumerate(prompts)]
    if purpose=='context':
        options=[{'id':key,'label':row['name']} for key,row in cfg['contexts'].items() if row.get('enabled',True)]
        if not options:raise ValueError('Aucun contexte actif disponible.')
        entries=[{'id':'context','prompt':prompts[0],'required':True,'answerMode':'single_select','options':options}]
    response=api('POST','/issues/'+job['issue_id']+'/interactions',{'kind':'ask_user_questions','resolverPolicy':'human_only',
        'continuationPolicy':'none','idempotencyKey':f"dialogue:{job['issue_id']}:v{job['version']}:r{round_id}",
        'title':'Précisons votre demande','payload':{'version':1,'questionSet':{'schema':'paperclip.question_set.v1','questions':entries}}})
    job.setdefault('dialogue',[]).append({'interaction_id':response['id'],'purpose':purpose,'questions':entries,'answers':None})
    job['question_interaction_id']=response['id'];job['status']='AWAITING_INFORMATION';save(job)

def consume(job,card,cfg):
    if not card or card['status']=='pending':return None
    if card['id']!=job.get('question_interaction_id') or card.get('issueId')!=job['issue_id'] or card.get('kind')!='ask_user_questions':raise ValueError('Réponse hors de cette mission.')
    if card['status']!='answered':job['status']='INFORMATION_DECLINED';return None
    if not card.get('resolvedByUserId') or card.get('resolvedByAgentId'):raise ValueError('Une réponse humaine est requise.')
    result=card.get('result') or {}
    if result.get('outcome') or result.get('cancelled') or result.get('expirationReason'):raise ValueError('Questions expirées ou annulées : revue nécessaire.')
    turn=job['dialogue'][-1]
    if turn['interaction_id']!=card['id'] or turn['answers'] is not None:raise ValueError('Réponse déjà consommée ou ancien échange.')
    rows=result.get('answers',[])
    if not isinstance(rows,list) or len(rows)!=len(turn['questions']):raise ValueError('Réponses incomplètes.')
    answers={}
    for row in rows:
        key=row.get('questionId')
        if key in answers:raise ValueError('Réponse dupliquée.')
        answers[key]=row
    if set(answers)!={q['id'] for q in turn['questions']}:raise ValueError('Réponses incompatibles avec les questions.')
    if turn['purpose']=='context':
        selected=answers['context'].get('optionIds',[])
        if len(selected)!=1 or selected[0] not in {o['id'] for o in turn['questions'][0]['options']} or selected[0] not in cfg['contexts'] or not cfg['contexts'][selected[0]].get('enabled',True):raise ValueError('Contexte non autorisé.')
        # Configured contexts default to enabled, as in the mission catalogue.
        job['context']=selected[0]
    else:
        for row in answers.values():
            text=row.get('otherText')
            if not isinstance(text,str) or not 1<=len(text.strip())<=2000 or row.get('optionIds'):raise ValueError('Réponse écrite manquante ou trop longue.')
    turn['answers']=rows;turn['resolved_at']=card.get('resolvedAt')
    return 'frame' if turn['purpose']=='context' else 'clarify'

def transcript(job):
    parts=[]
    for turn in job.get('dialogue',[]):
        if not turn.get('answers'):continue
        if turn['purpose']=='context':
            selected=turn['answers'][0].get('optionIds',[])
            labels={o['id']:o['label'] for o in turn['questions'][0]['options']}
            if len(selected)==1 and selected[0] in labels:parts.append('Contexte de travail choisi par l’utilisateur : '+labels[selected[0]])
            continue
        by_id={a['questionId']:a for a in turn['answers']}
        for q in turn['questions']:parts.append('Question : '+q['prompt']+'\nRéponse utilisateur : '+by_id[q['id']]['otherText'])
    return '\n\n'.join(parts)
