'use strict';
const $=s=>document.querySelector(s),token=$('meta[name="atelier-token"]').content;
const fields=['objective','deliverable','scope','constraints'];
const {markdown,resultView}=window.atelierDocuments;
let standalone=null,standaloneMission=null,current=null,data=null,list=[],contexts=[],busy=false,briefDirty=false,missionDirty=false,missionKey='',selectedDoc=null,openGeneration=0,requirements=null,requirementsDirty=false,requirementsLoading=false,requirementsError=false;
const roleNames={CMO:'Léa, CMO',RESEARCH:'Noé, recherche',WRITER:'Iris, rédactrice',QA:'Sam, QA'};
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
function note(text){$('#notice').textContent=text;}
function stored(key){try{return localStorage.getItem(key);}catch{return null;}}
function store(key,value){try{if(value===null)localStorage.removeItem(key);else localStorage.setItem(key,value);}catch{note('La conservation du brouillon dans le navigateur est indisponible.');}}
function draftKey(){return 'atelier.assistant.draft.'+(current||'new');}
async function api(path,options={}){
  const response=await fetch('/atelier/api'+path,{...options,credentials:'same-origin',headers:{'Content-Type':'application/json',...options.headers,'X-Atelier-Token':token}});
  let value;try{value=await response.json();}catch{throw Error('Le serveur n’a pas confirmé la réception. Actualisez le dossier avant de poursuivre.');}
  if(!response.ok)throw Error(typeof value.detail==='string'?value.detail:'Vérifiez les informations saisies.');return value;
}
function setBusy(value){busy=value;controls();}
function controls(){
  window.atelierContext?.controls();
  const workspace=data?.workspace,linked=workspace&&workspace.status!=='draft';
  const running=data?.turns.some(t=>t.status==='running');
  $('#message').disabled=busy||!!linked||running;$('#send').disabled=busy||!!linked||briefDirty||requirementsDirty||window.atelierContext.dirty||running;
  $('#new-context').disabled=!!current||busy;
  $('#save-brief').disabled=busy||!!linked||!current;$('#edit-brief').disabled=busy||!!linked||!current;
  for(const field of fields)$('#'+field).disabled=busy||!!linked;
  $('#launch').disabled=busy||briefDirty||requirementsDirty||window.atelierContext.dirty||requirementsLoading||requirementsError||!workspace?.ready||workspace.status!=='draft'||!!(requirements&&!requirements.ready);
  for(const id of ['mission-kind','site-source','offer-source','save-requirements','seo-suggest'])$('#'+id).disabled=busy||requirementsLoading||!!linked||briefDirty;
  $('#message').placeholder=current?'Répondez à l’assistant…':'Décrivez ce que vous voulez obtenir…';$('#composer-status').textContent=busy?'L’assistant réfléchit…':briefDirty?'Enregistrez le récapitulatif avant d’écrire':'';$('#attach-doc').disabled=busy;
}
function sidebar(){}
async function listing(){const value=await api('/assistant');list=value.conversations.filter(c=>!/^recette\b/i.test(c.title||''));contexts=value.contexts;const select=$('#new-context');if(!select.options.length){for(const c of contexts)select.append(new Option(c.name,c.id));if(contexts.some(c=>c.id==='la-belle-table'))select.value='la-belle-table';}renderPills();sidebar();}
function renderPills(){const host=$('#activity-pills');host.replaceChildren();for(const c of contexts.filter(c=>!/présentation/i.test(c.name)||$('#new-context').value===c.id)){const b=el('button',c.name,'activity-pill'+($('#new-context').value===c.id?' active':''));b.type='button';b.setAttribute('aria-pressed',String($('#new-context').value===c.id));b.onclick=()=>{$('#new-context').value=c.id;renderPills();};host.append(b);}}
function selectUrl(id){const url=new URL(location.href);url.search='';if(id)url.searchParams.set('dossier',id);historyReplace(url);}
function historyReplace(url){window.history.replaceState(null,'',url);}
function resetMission(){window.atelierContext.reset();requirements=null;requirementsDirty=false;requirementsError=false;requirementsLoading=false;missionKey='';selectedDoc=null;$('#mission-title').textContent='';$('#mission-status').textContent='Chargement du suivi…';$('#native-link').removeAttribute('href');for(const id of ['mission-actions','mission-documents','mission-activity'])$('#'+id).replaceChildren();}
async function open(id,updateUrl=true){
  const generation=++openGeneration;const value=await api('/assistant/'+encodeURIComponent(id));if(generation!==openGeneration)return;resetMission();current=id;data=value;$('#brief-form').hidden=true;$('#edit-brief').setAttribute('aria-expanded','false');missionKey='';selectedDoc=null;briefDirty=false;missionDirty=false;
  store('atelier.assistant.current',id);if(updateUrl)selectUrl(id);$('#message').value=stored(draftKey())||'';
  $('#new-context').value=data.context;sidebar();render();if(data.workspace?.status==='linked')await loadMission();else if(data.workspace)await loadRequirements();if(data.workspace?.status==='linked')await window.atelierContext.load();
}
function welcome(){
  $('#messages').replaceChildren();
}
function render(){
  const workspace=data?.workspace,linked=workspace&&workspace.status!=='draft';
  const hasBrief=workspace&&(data.turns.length||fields.some(k=>workspace.brief[k]));
  document.body.classList.toggle('mode-empty',!current&&!standalone);document.body.classList.toggle('mode-draft',!!current&&!linked);document.body.classList.toggle('mode-linked',!!linked);
  $('#mission-props').hidden=!linked;document.body.classList.toggle('no-turns',!data?.turns?.length);
  const missing=(workspace?.missing||[]).map(k=>({objective:'l’objectif',deliverable:'le résultat attendu',scope:'le périmètre'})[k]||k);$('#launch-missing').textContent=workspace&&missing.length?'Il manque '+missing.join(', ')+' : répondez à l’assistant ou complétez le récapitulatif.':(requirements&&!requirements.ready?'Choisissez les documents requis dans « Type de travail et sources ».':'');
  $('#welcome').hidden=!!hasBrief||!!linked;$('#brief-panel').hidden=!current||!!linked;$('#mission-panel').hidden=!linked;
  $('#context-locked').hidden=true;$('#activity-pills').hidden=!!current;if(!linked){const named=hasBrief&&data?.title&&data.title!=='Nouvelle conversation'?data.title:'';$('#page-title').textContent=named||(current?'Nouvelle demande':'Que voulez-vous faire avancer ?');$('#crumb').textContent=named||'Nouvelle demande';}$('#close-mission').hidden=!current;$('#close-mission').textContent=linked?'Fermer cette mission':'Retirer ce brouillon';
  $('#context-label').textContent=current?(contexts.find(c=>c.id===data.context)?.name||data.context):'On commence par votre besoin.';
  if(!linked)setStage(workspace?.ready||hasBrief?'docs':'need');
  if(workspace&&!briefDirty){for(const field of fields)$('#'+field).value=workspace.brief[field];}
  const summary=$('#brief-summary');summary.replaceChildren();const labels={objective:'L’objectif',deliverable:'Le résultat attendu',scope:'Le périmètre',constraints:'À prendre en compte'};let filled=0;for(const key of fields){const value=workspace?.brief[key];const required=key!=='constraints';if(value&&required)filled++;const item=el('div',undefined,value?'is-filled':required?'is-empty':'is-optional');const mark=el('span',undefined,'brief-mark');mark.append(window.atelierIcon(value?'check':'circle'));const body=el('div');body.append(el('dt',labels[key]),el('dd',value||(required?'À préciser':'Facultatif')));item.append(mark,body);summary.append(item);}$('#brief-progress').textContent=filled+' sur 3';
  if(workspace){$('#brief-state').textContent=workspace.ready?'Prêt à relire':'À préciser';$('#brief-question').textContent='';}
  else if(current){$('#brief-question').textContent='Vous pouvez organiser cet échange en complétant la fiche ou continuer la discussion.';}
  if(!data?.turns.length)welcome();else renderTurns();
  const guide=$('#chat-guidance');guide.hidden=!workspace;guide.textContent=linked?(workspace.status==='linked'?'Votre préparation reste ci-dessus. Les questions et validations de l’équipe apparaissent dans la mission.':'La réception du cadrage doit être vérifiée. Actualisez le suivi ; aucun second dépôt ne sera effectué.'):workspace?.question||'La fiche est prête à être relue. Le cadrage attend votre décision.';
  $('#chat-form').hidden=!!linked;$('#chat-phase-note').textContent=linked?'Les échanges de préparation sont conservés. Utilisez les demandes de l’équipe dans la mission pour poursuivre.':'Votre demande et la fiche sont conservées dans ce dossier. La préparation ne lance aucun spécialiste.';
  if(linked&&workspace.status!=='linked'){$('#mission-status').textContent='Réception à vérifier';$('#next-action').textContent='Actualisez pour rechercher la confirmation. Le système bloque un second dépôt de ce dossier.';}
  const contextPanel=$('#context-panel');if(linked)$('#mission-panel').append(contextPanel);else $('#brief-panel').insertBefore(contextPanel,$('#requirements-panel'));
  renderRequirements();controls();
}
function renderTurns(){
  const host=$('#messages');host.replaceChildren();let input=0,output=0,unknown=0;
  for(const t of data.turns){const user=el('article',undefined,'user');user.append(el('strong','Vous'),el('div',t.question,'body'));host.append(user);
    const answer=el('article');answer.append(el('strong','Assistant'));
    if(t.status==='complete'){
      answer.append(el('div',t.answer,'body'));
      if(t.sources.length){const details=el('details');details.append(el('summary',t.sources.length+' sources consultées'));for(const s of t.sources){const box=el('div',undefined,'source');box.append(el('strong','['+s.label+'] '+s.doc_id),el('small','Observation : '+(s.observed_at||'date absente')),el('p',s.text));try{const url=new URL(s.url);if(['http:','https:'].includes(url.protocol)){const link=el('a','Ouvrir la source ↗');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';box.append(link);}}catch{}details.append(box);}answer.append(details);}
    }else answer.append(el('div',t.error||(t.status==='running'?'Une réponse est en préparation.':'Réponse indisponible.'),'body'));
    host.append(answer);if(t.input_tokens==null||t.output_tokens==null)unknown++;else{input+=t.input_tokens;output+=t.output_tokens;}
  }
  $('#metrics').textContent=input.toLocaleString('fr-FR')+' tokens d’entrée\n'+output.toLocaleString('fr-FR')+' tokens de sortie'+(unknown?'\n'+unknown+' mesure(s) incomplète(s)':'')+'\nCalcul local ; ce n’est pas une facture.';
}

async function loadRequirements(){
  if(!current||!data?.workspace||data.workspace.status!=='draft')return;
  const cid=current;requirementsLoading=true;controls();
  try{const value=await api('/assistant/'+cid+'/requirements');if(current!==cid)return;requirements=value;requirementsError=false;renderRequirements();await window.atelierContext.load();}
  catch(error){if(current===cid){requirementsError=true;$('#requirements-panel').hidden=false;$('#requirements-feedback').textContent=error.message;}}
  finally{if(current===cid){requirementsLoading=false;controls();}}
}
function renderRequirements(){
  const panel=$('#requirements-panel');panel.hidden=!current||!data?.workspace||data.workspace.status!=='draft';
  if(!requirements)return;
  if(!requirementsDirty){$('#mission-kind').value=requirements.kind;for(const [id,key] of [['site-source','site_doc_id'],['offer-source','offer_doc_id']]){const select=$('#'+id);select.replaceChildren(new Option('Choisir un document disponible…',''));for(const source of requirements.sources){select.append(new Option(source.id+' · '+(source.title||source.url||'Document local')+' · '+(source.date||'date inconnue').slice(0,10)+(source.status==='partial'?' · lecture partielle':''),source.id));}select.value=requirements.selection[key]||'';}}
  const seo=requirements.kind!=='general';if(seo)$('#kind-details').open=true;$('#seo-source-fields').hidden=!seo;$('#profession-label').hidden=!seo;$('#profession-label').textContent='Expertise SEO · portée par Iris, avec cadrage et contrôle qualité · pilote documentaire';
  $('#seo-suggest').hidden=seo||!/(seo|arborescence|sémantique|semantique)/i.test(Object.values(data.workspace.brief).join(' '));
  const checks=$('#requirements-checks');checks.replaceChildren();for(const check of requirements.checks){const row=el('div',undefined,'requirement-row');row.append(el('span',check.status==='available'?(check.key==='scope'?'Décrit dans votre besoin':'Disponible'):check.status==='unassigned'?'À désigner':'À fournir',check.status==='available'?'available':'missing'),el('strong',check.label),el('p',check.why));if(check.source_id)row.append(el('small',check.source_id+' · contenu à vérifier au cadrage'));checks.append(row);}
  if(seo&&!requirements.ready){$('#brief-state').textContent='Données à préparer';const missing=requirements.checks.find(c=>c.status!=='available');const question=requirements.kind==='seo-audit'?'L’audit complet reste à qualifier. Vous pouvez préparer ses données ou choisir une architecture documentaire.':missing?.status==='unassigned'?'Choisissez le document qui décrit '+missing.label.toLocaleLowerCase('fr')+'. Son contenu sera vérifié au cadrage.':missing?missing.why:'Actualisez la préparation avant de confier le cadrage.';$('#brief-question').textContent=question;$('#chat-guidance').textContent=question;}
  $('#requirements-limit').textContent=seo?requirements.limit:'Le parcours général reste disponible. Le profil spécialisé et les données nécessaires apparaissent lorsque vous choisissez un travail SEO.';
  if(!requirements.binding_current&&seo)$('#requirements-feedback').textContent='Les sources ou le profil ont changé. Désignez à nouveau les documents et vérifiez la préparation.';
}
async function saveRequirements(){
  if(busy||briefDirty||!current)return;setBusy(true);$('#requirements-feedback').textContent='Vérification des documents du contexte…';
  try{const selection={kind:$('#mission-kind').value,site_doc_id:$('#site-source').value,offer_doc_id:$('#offer-source').value};if(selection.kind==='general'){selection.site_doc_id='';selection.offer_doc_id='';}
    requirements=await api('/assistant/'+current+'/requirements',{method:'PATCH',body:JSON.stringify({revision:data.workspace.revision,selection})});data=await api('/assistant/'+current);requirementsDirty=false;requirementsError=false;render();$('#requirements-feedback').textContent=requirements.ready?'Préparation enregistrée. Les documents seront vérifiés par l’équipe.':'Il reste des données à fournir ou un périmètre à adapter.';
  }catch(error){$('#requirements-feedback').textContent=error.message;}finally{setBusy(false);}
}
$('#requirements-form').onsubmit=e=>{e.preventDefault();saveRequirements();};
$('#mission-kind').onchange=()=>{requirementsDirty=true;saveRequirements();};
for(const id of ['site-source','offer-source'])$('#'+id).onchange=()=>{requirementsDirty=true;$('#requirements-feedback').textContent='Choix à vérifier avant de confier le cadrage.';controls();};
$('#seo-suggest').onclick=()=>{$('#mission-kind').value='seo-architecture';requirementsDirty=true;saveRequirements();};

async function start(){const c=await api('/assistant',{method:'POST',body:JSON.stringify({context:$('#new-context').value,purpose:'mission'})});const text=$('#message').value;await listing();await open(c.id,false);$('#message').value=text;store(draftKey(),text);store('atelier.assistant.draft.new','');}
$('#chat-form').onsubmit=async event=>{
  event.preventDefault();if(busy||briefDirty)return;const text=$('#message').value.trim();if(text.length<2)return;setBusy(true);note('L’assistant précise votre besoin à partir de vos propos…');
  try{if(!current)await start();setBusy(true);let pending;try{pending=JSON.parse(stored('atelier.pending.'+current)||'null');}catch{}
    if(!pending||pending.text!==text)pending={request_id:crypto.randomUUID(),text};store('atelier.pending.'+current,JSON.stringify(pending));
    const value=await api('/assistant/'+current,{method:'POST',body:JSON.stringify(pending)});
    if(value.status!=='running')store('atelier.pending.'+current,null);
    if(value.status==='complete'){store(draftKey(),'');$('#message').value='';note('Le besoin a été précisé. Relisez la fiche ou répondez à la prochaine question.');}else note(value.error||'La réponse est en cours.');
    data=await api('/assistant/'+current);await listing();render();await loadRequirements();$('#messages').scrollTop=$('#messages').scrollHeight;selectUrl(current);
  }catch(error){note(error.message+' Vous pouvez actualiser sans relancer de travail.');}
  finally{setBusy(false);}
};
$('#message').oninput=()=>store(draftKey(),$('#message').value);
$('#edit-brief').onclick=()=>{const form=$('#brief-form');if(briefDirty){note('Enregistrez les changements avant de fermer la fiche.');return;}form.hidden=!form.hidden;$('#edit-brief').setAttribute('aria-expanded',String(!form.hidden));if(!form.hidden)$('#objective').focus();};
$('#brief-form').oninput=()=>{briefDirty=true;$('#save-state').textContent='Modifications à enregistrer';controls();};
$('#brief-form').onsubmit=async event=>{
  event.preventDefault();if(busy||!current)return;setBusy(true);
  try{const brief=Object.fromEntries(fields.map(k=>[k,$('#'+k).value]));data=await api('/assistant/'+current+'/brief',{method:'PATCH',body:JSON.stringify({revision:data.workspace?.revision||0,brief})});briefDirty=false;$('#brief-form').hidden=true;$('#edit-brief').setAttribute('aria-expanded','false');render();await loadRequirements();$('#save-state').textContent='Précisions enregistrées';note('La fiche est conservée dans ce dossier. Aucun appel IA pour cette modification.');}
  catch(error){note(error.message);}finally{setBusy(false);}
};
$('#launch').onclick=async()=>{
  if(busy||briefDirty||requirementsDirty||window.atelierContext.dirty||requirementsLoading||requirementsError||!data?.workspace?.ready)return;setBusy(true);note('Transmission du cadrage à l’équipe…');
  try{data=await api('/assistant/'+current+'/launch',{method:'POST',body:JSON.stringify({revision:data.workspace.revision})});render();await loadMission();await window.atelierContext.load();note('Le cadrage a été confié. Vous retrouverez les étapes et les validations dans ce dossier.');}
  catch(error){note(error.message);try{data=await api('/assistant/'+current);render();}catch{}}
  finally{setBusy(false);}
};
const nextMessages={QUEUED:'Votre cadrage a été reçu. L’équipe le prendra en charge automatiquement.',FRAMING:'Léa prépare le cadrage. Les questions et le plan apparaîtront ici.',AWAITING_INFORMATION:'Une précision est nécessaire. Répondez ci-dessous pour poursuivre.',AWAITING_LAUNCH:'Le cadrage est prêt. Relisez-le avant de décider de lancer la production.',EXECUTING:'L’équipe produit le résultat. Vous pouvez retrouver les étapes enregistrées ci-dessous.',AWAITING_RESULT:'Le résultat est prêt à être relu. Consultez-le avant de donner votre avis.',APPROVED:'Cette version a été validée. Le résultat et ses exports restent disponibles.',PLAN_REJECTED:'Le cadrage est à adapter. Précisez les changements souhaités.',RESULT_REJECTED:'Le résultat est à reprendre. Précisez la prochaine version.',SOURCE_UNAVAILABLE:'Une source n’est pas accessible. Consultez le détail avant de reprendre.'};
async function loadMission(force=false){
  if(standalone){try{const mission=await api('/missions/'+standalone);standaloneMission=mission;const key=JSON.stringify(mission);if((key!==missionKey&&!missionDirty)||force){missionKey=key;renderMission(mission);}}catch(error){note('Le suivi ne peut pas être actualisé : '+error.message);}return;}
  if(!current||data?.workspace?.status!=='linked'||missionDirty&&!force)return;
  try{const cid=current;const mission=await api('/assistant/'+cid+'/mission');if(current!==cid||data?.workspace?.mission?.id!==mission.id||missionDirty&&!force)return;const key=JSON.stringify(mission);if(key!==missionKey||force){missionKey=key;renderMission(mission);}}
  catch(error){note('Le suivi ne peut pas être actualisé : '+error.message+' Les éléments visibles sont le dernier état connu.');}
}
function renderMission(d){
  $('#mission-reference').textContent=d.identifier+(d.version?' · version '+d.version:'');$('#mission-title').textContent=d.title;$('#mission-status').textContent=d.label;
  $('#next-action').textContent=nextMessages[d.status]||'Consultez le dernier état enregistré et les éventuelles demandes de l’équipe.';
  if(d.stop_reason)$('#next-action').textContent=/seuil|UsageBlocked/i.test(d.stop_reason)?'Mission arrêtée par le plafond de consommation avant la fin du contrôle qualité. Le brouillon ci-dessous n’a pas été entièrement contrôlé.':'Mission arrêtée, à examiner : '+d.stop_reason;
  if(d.brief_matches===false)$('#next-action').textContent='La demande a changé. Les validations de la version précédente ne s’appliquent plus.';
  setStage(['AWAITING_RESULT','APPROVED','RESULT_REJECTED','CLOSED'].includes(d.status)?'result':d.status==='EXECUTING'?'make':'frame');$('#page-title').textContent=d.title;$('#crumb').textContent=d.identifier;$('#mission-props').hidden=false;$('#prop-status').replaceChildren(el('span',d.label,'pill'+(d.card?' attention':'')));$('#prop-reference').textContent=d.identifier+(d.version?' · v'+d.version:'');$('#prop-context').textContent=contexts.find(c=>c.id===d.context)?.name||d.context||'—';$('#prop-team').textContent=(d.team||[]).map(r=>roleNames[r]||r).join(' → ')||'—';$('#prop-usage').textContent=d.usage?Number(d.usage.reported_tokens_known||0).toLocaleString('fr-FR')+' tokens déclarés':'—';$('#close-mission').hidden=['APPROVED','CLOSED','CANCELLED','DEFERRED_BY_USER','TECHNICAL_RECIPE_COMPLETE','FRAMING','EXECUTING'].includes(d.status);$('#close-mission').textContent='Fermer cette mission';$('#replay-link').hidden=!d.steps.length;$('#replay-link').href='/atelier?revoir='+encodeURIComponent(d.id);
  $('#mission-profession').hidden=!d.profession;$('#mission-profession').textContent=d.profession?d.profession.name+' · porté par le rôle de production · '+d.profession.qualification:'';$('#native-link').href=d.paperclip_url;const actions=$('#mission-actions');actions.replaceChildren();
  if(d.card)actions.append(decisionForm(d));else if(d.decision_recorded)actions.append(el('p','Votre réponse est enregistrée. La suite sera prise en charge automatiquement.','guidance'));
  if(d.can_revise)actions.append(revisionForm(d));
  const activity=$('#mission-activity');activity.replaceChildren();if(!d.steps.length)activity.append(el('p','Aucune étape exécutée n’est encore enregistrée.'));
  for(const step of d.steps){const row=el('p');const status=({succeeded:'Terminé',running:'En cours',RUNNING:'En cours',PREPARED:'Préparé',failed:'Échec',cancelled:'Annulé'})[step.status]||step.status;row.append(el('strong',roleNames[step.stage]||step.stage),el('small',' · '+status+(step.finished_at?' · '+new Date(step.finished_at).toLocaleString('fr-FR'):'')));activity.append(row);}
  if(d.team?.length)activity.append(el('p','Équipe affectée : '+d.team.map(r=>roleNames[r]||r).join(' → ')));
  if(d.usage)activity.append(el('p',Number(d.usage.reported_tokens_known||0).toLocaleString('fr-FR')+' tokens déclarés'+(d.usage.usage_complete?'':' · mesure partielle')+'. Coût et quota de compte inconnus.','note'));
  const host=$('#mission-documents');host.replaceChildren();const names=Object.keys(d.documents);if(!names.length){host.append(el('p','Les premiers documents apparaîtront ici dès qu’ils seront disponibles.','note'));return;}
  selectedDoc=names.includes(selectedDoc)?selectedDoc:names.includes('livrable.md')?'livrable.md':names[0];const tabs=el('div',undefined,'document-tabs'),body=el('div');
  const labels={'cadrage.md':'Le cadrage','livrable.md':d.result_matches_review?'Résultat contrôlé':'Brouillon','controle-qualite.md':'Contrôle qualité'};
  for(const name of names){const b=el('button',labels[name],name===selectedDoc?'active':'');b.onclick=()=>{selectedDoc=name;tabs.querySelectorAll('button').forEach(n=>n.classList.toggle('active',n===b));body.replaceChildren(resultView(d,name));};tabs.append(b);}host.append(tabs,body);body.append(resultView(d,selectedDoc));
}
function decisionForm(d){
  const form=el('form',undefined,'decision'),feedback=el('p',undefined,'feedback');const draft='atelier.card.'+d.id+'.'+d.version+'.'+d.card.id;form.append(el('h3',d.card.title||'Votre avis est demandé'));form.oninput=()=>{missionDirty=true;store(draft,JSON.stringify(Object.fromEntries([...form.elements].filter(n=>n.name).map(n=>[n.name,n.value]))));};form.onchange=form.oninput;
  if(d.card.kind==='ask_user_questions'){
    const questions=d.card.payload.questionSet?.questions||[];
    for(const q of questions){const label=el('label',q.prompt);label.htmlFor='answer-'+q.id;let field;if(q.answerMode==='single_select'){field=el('select');field.append(new Option('Choisir…',''));for(const o of q.options)field.append(new Option(o.label,o.id));}else{field=el('textarea');field.rows=3;field.maxLength=2000;}field.id=label.htmlFor;field.name=q.id;field.required=true;form.append(label,field);}
    const submit=el('button','Transmettre mes précisions','primary');submit.type='submit';form.append(submit,feedback);
    form.onsubmit=e=>{e.preventDefault();const answers=questions.map(q=>({questionId:q.id,optionIds:q.answerMode==='single_select'?[form.elements[q.id].value]:[],...(q.answerMode==='single_select'?{}:{otherText:form.elements[q.id].value})}));decide(d,{action:'answer',answers},form,feedback);};
  }else{
    form.append(markdown(d.card.payload.detailsMarkdown||''));const label=el('label','Un point à revoir ?');label.htmlFor='decision-reason';const reason=el('textarea');reason.id=label.htmlFor;reason.name='reason';reason.rows=2;reason.maxLength=1000;reason.placeholder='Précisez ce qui devrait changer…';form.append(label,reason);
    const accept=el('button',d.card.payload.acceptLabel||'Valider','primary'),reject=el('button',d.card.payload.rejectLabel||'À revoir');accept.type='submit';reject.type='button';
    if(d.status==='AWAITING_RESULT'&&!d.result_matches_review){accept.disabled=true;form.append(el('p','Le résultat ne correspond plus au contrôle. Une vérification est nécessaire.','feedback error'));}
    reject.onclick=()=>decide(d,{action:'reject',reason:reason.value},form,feedback);form.onsubmit=e=>{e.preventDefault();if(!accept.disabled)decide(d,{action:'accept'},form,feedback);};form.append(accept,reject,feedback);
  }try{const saved=JSON.parse(stored(draft)||'{}');for(const [name,value] of Object.entries(saved)){const field=form.elements.namedItem(name);if(field&&typeof value==='string'){field.value=value;if(value)missionDirty=true;}}}catch{}return form;
}
async function decide(d,payload,form,feedback){
  if(busy)return;setBusy(true);const buttons=[...form.querySelectorAll('button')],disabled=buttons.map(b=>b.disabled);buttons.forEach(b=>b.disabled=true);
  try{const result=await api('/missions/'+d.id+'/decision',{method:'POST',body:JSON.stringify({...payload,card_id:d.card.id,version:d.version,brief_sha256:d.brief_sha256})});missionDirty=false;store('atelier.card.'+d.id+'.'+d.version+'.'+d.card.id,null);note(result.message);await loadMission(true);}
  catch(error){feedback.textContent=error.message;feedback.classList.add('error');buttons.forEach((b,i)=>b.disabled=disabled[i]);}finally{setBusy(false);}
}
function revisionForm(d){
  const form=el('form',undefined,'decision');form.append(el('h3','Préparer la prochaine version'));const text=el('textarea');text.rows=7;text.minLength=15;text.maxLength=5000;text.required=true;text.id='revision-brief';const label=el('label','Résultat attendu et changements');label.htmlFor=text.id;
  text.value=d.description.replace(/^\s*(?:Contexte|Entreprise)\s*:[^\n]+\n*/i,'')+(d.clarifications?'\n\nPrécisions fournies :\n'+d.clarifications:'')+(d.revision_reason?'\n\nChangements demandés : '+d.revision_reason:'');const submit=el('button','Proposer une nouvelle version','primary');submit.type='submit';const feedback=el('p',undefined,'feedback');form.append(label,text,submit,feedback);form.oninput=()=>{missionDirty=true;};
  form.onsubmit=async e=>{e.preventDefault();if(busy)return;setBusy(true);submit.disabled=true;try{const result=await api('/missions/'+d.id,{method:'PATCH',body:JSON.stringify({description:text.value,context:d.context||data?.context,version:d.version,brief_sha256:d.brief_sha256})});missionDirty=false;note(result.message);await loadMission(true);}catch(error){feedback.textContent=error.message;}finally{setBusy(false);submit.disabled=false;}};return form;
}
async function poll(){if(standalone){if(!busy&&!document.hidden&&!missionDirty)await loadMission();return;}if(busy||briefDirty||requirementsDirty||missionDirty||!current||document.hidden)return;try{const cid=current;const fresh=await api('/assistant/'+cid);if(current!==cid||busy||briefDirty||requirementsDirty||missionDirty)return;if(JSON.stringify(fresh)!==JSON.stringify(data)){data=fresh;render();if(data.workspace?.status==='draft')await loadRequirements();}if(data.workspace?.status==='linked')await loadMission();}catch(error){note(error.message+' Le dernier état visible peut être ancien.');}}
async function refreshNow(){
  if(busy)return;
  if(briefDirty){note('Enregistrez vos précisions avant d’actualiser la fiche.');return;}
  if(requirementsDirty){
    const choices={kind:$('#mission-kind').value,site:$('#site-source').value,offers:$('#offer-source').value};
    try{data=await api('/assistant/'+current);requirementsDirty=false;render();if(data.workspace?.status!=='draft'){await loadMission(true);note('Le cadrage est déjà confié. Vos choix non enregistrés n’ont pas été appliqués.');return;}
      await loadRequirements();$('#mission-kind').value=choices.kind;$('#site-source').value=choices.site;$('#offer-source').value=choices.offers;requirementsDirty=true;controls();note('Version actuelle chargée. Vos choix restent dans les champs : relisez-les, puis vérifiez les documents pour les enregistrer.');
    }catch(error){requirementsDirty=true;note(error.message);}return;
  }
  if(missionDirty){note('Vos réponses sont conservées pour cette carte. Vérification de la version actuelle…');missionDirty=false;await loadMission(true);}
  else{await poll();if(data?.workspace?.status==='draft')await loadRequirements();}
}
const contextRefresh=refreshNow;refreshNow=async()=>{await contextRefresh();await window.atelierContext.load();};
window.atelierContext.init({api,controls,state:()=>({cid:current,context:data?.context,workspace:data?.workspace,busy,dirty:briefDirty||requirementsDirty||missionDirty}),busy:setBusy,changed:async()=>{data=await api('/assistant/'+current);render();await loadRequirements();}});
$('#attach-doc').onclick=async()=>{if(busy)return;setBusy(true);try{if(!current)await start();location.href='/atelier/bibliotheque?context='+encodeURIComponent(data.context)+'&dossier='+encodeURIComponent(current)+'&ajouter=1';}catch(error){note(error.message);setBusy(false);}};
const starterTexts={analyse:'Je veux analyser ',benchmark:'Je veux comparer ',contenu:'Je veux rédiger '};
$('#close-mission').onclick=async()=>{
  if(busy)return;const missionId=standalone||data?.workspace?.mission?.id;const dossier=!missionId;
  if(!confirm(dossier?'Retirer ce brouillon de vos missions ? Il reste conservé.':'Fermer cette mission ? Le travail en attente est abandonné, ses données restent conservées.'))return;
  setBusy(true);try{await api(dossier?'/assistant/'+current+'/archive':'/missions/'+missionId+'/close',{method:'POST',body:'{}'});store('atelier.assistant.current',null);location.href='/atelier';}catch(error){note(error.message);setBusy(false);}
};
for(const b of document.querySelectorAll('[data-example]'))b.onclick=()=>{if(busy)return;$('#message').value=b.dataset.example;store(draftKey(),$('#message').value);$('#message').focus();};
window.addEventListener('beforeunload',e=>{if(briefDirty||requirementsDirty||missionDirty||window.atelierContext.dirty){e.preventDefault();e.returnValue='';}});
function setStage(name){const order=['need','docs','frame','make','result'];const at=order.indexOf(name);order.forEach((id,i)=>{const n=$('#stage-'+id);n.classList.toggle('done',i<at);if(i===at)n.setAttribute('aria-current','step');else n.removeAttribute('aria-current');});}
async function openStandalone(iid){
  const mission=await api('/missions/'+encodeURIComponent(iid));
  if(mission.conversation_id){await listing();await open(mission.conversation_id);return;}
  standalone=iid;document.body.classList.add('mission-only');document.body.classList.remove('mode-empty');try{const value=await api('/assistant');contexts=value.contexts;}catch{}$('#welcome').hidden=true;$('#brief-panel').hidden=true;$('#mission-panel').hidden=false;missionKey=JSON.stringify(mission);renderMission(mission);
}
(async()=>{try{const params=new URLSearchParams(location.search);if(params.get('mission')){await openStandalone(params.get('mission'));return;}await listing();const id=params.has('nouveau')?null:params.get('dossier');let opened=false;if(id){try{await open(id);opened=true;}catch{current=null;data=null;}}if(!opened){$('#message').value=starterTexts[params.get('type')]||stored(draftKey())||'';render();if(params.get('type'))$('#message').focus();if(id)note('Ce dossier n’est plus accessible. Vous pouvez commencer une nouvelle demande.');}}catch(error){note(error.message);}})();
setInterval(poll,5000);
