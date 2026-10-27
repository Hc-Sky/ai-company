'use strict';
const $=s=>document.querySelector(s);
const state={snapshot:null,selected:null,detail:null,detailKey:null,filter:'all',requestId:crypto.randomUUID(),dirty:false,busy:false,doc:null,online:false,detailBusy:false};
const token=$('meta[name="atelier-token"]').content;
const attention=new Set(['AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT','PLAN_REJECTED','RESULT_REJECTED','REVIEW_REQUIRED','SOURCE_UNAVAILABLE','CAPABILITY_UNAVAILABLE','STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW','NEEDS_INFORMATION']);
const active=new Set(['FRAMING','EXECUTING','QUEUED','PREPARING']);
const done=new Set(['APPROVED','TECHNICAL_RECIPE_COMPLETE','CLOSED','CANCELLED','DEFERRED_BY_USER']);
const roles={CMO:'Cadrage',WRITER:'Rédaction',RESEARCH:'Recherche',QA:'Contrôle qualité'};
const stepLabels={succeeded:'Terminé',RUNNING:'En cours',running:'En cours',PREPARED:'Préparation',failed:'Échec',cancelled:'Annulé'};
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
function badge(m){return el('span','badge '+(attention.has(m.status)?'attention':active.has(m.status)?'running':done.has(m.status)?'done':'error'),m.label);}
function date(value){if(!value)return '';return new Intl.DateTimeFormat('fr-FR',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Paris'}).format(new Date(value));}
async function api(path,options={}){
  const r=await fetch('/atelier/api'+path,{...options,headers:{'Content-Type':'application/json','X-Atelier-Token':token,...(options.headers||{})},credentials:'same-origin'});
  let data;try{data=await r.json();}catch{throw Error('Réponse illisible. Actualisez la page avant de réessayer.');}
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Vérifiez les champs de votre demande.');
  return data;
}
function feedback(node,text,error=false){node.textContent=text;node.className='feedback '+(error?'error':'success');}
function chain(team){const n=el('div','team-chain');team.forEach((r,i)=>{if(i)n.append(el('span','chain-arrow','→'));n.append(el('span','chain-role',roles[r]||r));});return n;}
function rich(node,text){
  const tokens=/(\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>]+)/g;
  let cursor=0;
  for(const match of text.matchAll(tokens)){
    node.append(document.createTextNode(text.slice(cursor,match.index)));const value=match[0];
    if(value.startsWith('**')){const strong=el('strong');rich(strong,value.slice(2,-2));node.append(strong);}
    else{const link=value.match(/^\[([^\]]+)\]\((.+)\)$/);const address=link?link[2]:value;const anchor=el('a','source-link',link?link[1]:address);anchor.href=address;anchor.target='_blank';anchor.rel='noopener noreferrer';node.append(anchor);}
    cursor=match.index+value.length;
  }
  node.append(document.createTextNode(text.slice(cursor)));
}
function downloadFile(name,text,type){const url=URL.createObjectURL(new Blob([text],{type}));const a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function resultView(d,name){
  const text=d.documents[name].text;const root=el('section','result-workspace');
  const toolbar=el('div','result-toolbar'),info=el('div');info.append(el('span','eyebrow',d.identifier+' · version '+d.version+' · '+d.label),el('strong','',name==='livrable.md'?'Analyse et recommandations':name==='cadrage.md'?'Cadrage de la mission':'Contrôle qualité'));
  const actions=el('div','result-tools');const read=el('button','secondary','Lecture confortable ↗');read.type='button';read.addEventListener('click',()=>document.querySelector('.bureau-assistant').classList.add('expanded'));
  const print=el('button','secondary','Imprimer / PDF');print.type='button';print.addEventListener('click',()=>window.print());
  const save=el('button','text-button','Télécharger le texte');save.type='button';save.addEventListener('click',()=>downloadFile(d.identifier+'-'+name,text,'text/markdown;charset=utf-8'));
  actions.append(read,print,save);toolbar.append(info,actions);root.append(toolbar);
  const article=markdown(text);const headings=[...article.querySelectorAll('h2,h3,h4')];
  if(headings.length){const outline=el('details','result-outline');outline.append(el('summary','','Parcourir le document · '+headings.length+' rubriques'));const nav=el('nav');nav.setAttribute('aria-label','Sommaire du document');headings.forEach((h,i)=>{h.id='result-section-'+i;const button=el('button','text-button',h.textContent);button.type='button';button.addEventListener('click',()=>h.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'}));nav.append(button);});outline.append(nav);root.append(outline);}
  for(const [index,table] of [...article.querySelectorAll('table')].entries()){
    const exportTable=el('button','table-export','Exporter ce tableau · CSV');exportTable.type='button';exportTable.addEventListener('click',()=>{
      const csv=[...table.rows].map(row=>[...row.cells].map(cell=>'"'+(/^[\s]*[=+@-]/.test(cell.textContent)?"'"+cell.textContent:cell.textContent).replace(/"/g,'""')+'"').join(';')).join('\r\n');downloadFile(d.identifier+'-tableau-'+(index+1)+'.csv','\ufeff'+csv,'text/csv;charset=utf-8');
    });table.parentElement.prepend(exportTable);
  }
  root.append(article);return root;
}
function markdown(text){
  const root=el('article','document');const lines=text.split('\n');let paragraph=[];
  const flush=()=>{if(paragraph.length){const p=el('p');rich(p,paragraph.join('\n'));root.append(p);paragraph=[];}};
  for(let i=0;i<lines.length;i++){
    const line=lines[i];
    if(line.startsWith('|')&&lines[i+1]&&/^\|[\s:|\-]+\|$/.test(lines[i+1])){
      flush();const wrap=el('div','table-scroll'),table=el('table');let first=true;
      while(i<lines.length&&lines[i].startsWith('|')){
        if(!/^\|[\s:|\-]+\|$/.test(lines[i])){const tr=el('tr');for(const cell of lines[i].split('|').slice(1,-1)){const td=el(first?'th':'td');rich(td,cell.trim());tr.append(td);}table.append(tr);first=false;}i++;
      }i--;wrap.append(table);root.append(wrap);continue;
    }
    const heading=line.match(/^(#{1,4})\s+(.+)/);
    if(heading){flush();const h=el('h'+Math.min(heading[1].length+1,4));rich(h,heading[2]);root.append(h);}
    else if(/^\s*[-*]\s+|^\d+\.\s/.test(line)){flush();const p=el('p','document-bullet');rich(p,'• '+line.replace(/^\s*[-*]\s+|^\d+\.\s/,''));root.append(p);}
    else if(!line.trim())flush();else paragraph.push(line);
  }flush();return root;
}
function renderMissions(){
  const s=state.snapshot;if(!s)return;
  const rows=s.missions.filter(m=>$('#include-tests').checked||!m.technical);
  $('#mission-count').textContent=rows.length+' mission'+(rows.length>1?'s':'');
  const count=rows.filter(m=>attention.has(m.status)).length;$('#attention-count').textContent=count?'('+count+')':'';
  const filtered=rows.filter(m=>state.filter==='all'||(state.filter==='attention'&&attention.has(m.status))||(state.filter==='active'&&active.has(m.status))||(state.filter==='done'&&done.has(m.status)));
  const key=JSON.stringify([filtered,state.selected]);if(state.listKey===key)return;state.listKey=key;
  const list=$('#mission-list');list.replaceChildren();
  if(!filtered.length)list.append(el('p','empty','Aucune mission dans cette vue.'));
  for(const m of filtered){const button=el('button','mission-row'+(m.id===state.selected?' selected':''));button.type='button';button.dataset.missionId=m.id;
    const meta=el('span','row-meta');meta.append(el('span','',m.identifier),badge(m));button.append(meta,el('strong','',m.title));
    button.addEventListener('click',()=>selectMission(m.id));list.append(button);
  }
}
function agentCard(a){
  const live=state.online&&a.live_runs.some(r=>['running','queued'].includes(r.status));
  const card=el('article','agent-card'+(live?' live':''));const top=el('div','agent-top');
  const initials=a.name.split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase();
  const identity=el('div');identity.append(el('h3','',a.name),el('small','',a.title||a.role||''));top.append(el('span','avatar',initials),identity);
  const label=!state.online?'État non actualisé':live?'En mission':a.status==='paused'?'En attente d’une mission':a.status==='pending_approval'?'Recrutement à approuver':a.status==='idle'?'Au repos':a.status==='terminated'?'Désactivé':'État à vérifier';
  card.append(top,el('div','agent-state',label));return card;
}
function renderAgents(){if(!state.snapshot)return;const key=JSON.stringify([state.snapshot.agents,state.online]);if(state.agentKey===key)return;state.agentKey=key;for(const target of ['#team-preview','#team-full']){const n=$(target);n.replaceChildren();for(const a of state.snapshot.agents)n.append(agentCard(a));}}
function renderCapabilities(){const key=JSON.stringify(state.snapshot.capabilities);if(state.capKey===key)return;state.capKey=key;const n=$('#capability-list');n.replaceChildren();for(const c of state.snapshot.capabilities.capabilities){const card=el('article','capability-card');card.append(el('span','badge '+(c.status==='active'?'done':''),c.status==='active'?'Disponible':'À préparer'),el('h2','',c.name),el('p','',c.description));if(c.team.length)card.append(chain(c.team));const list=el('ul');for(const t of c.limitations)list.append(el('li','',t));card.append(list);n.append(card);}}
async function refresh(){
  if(state.refreshing)return;state.refreshing=true;
  try{
    const snapshot=await api('/snapshot');state.snapshot=snapshot;state.online=true;document.body.classList.remove('offline');
    $('#connection').textContent=snapshot.maintenance?'Maintenance':'Système connecté';
    $('#last-update').textContent='Dernière actualisation · '+date(snapshot.updated_at);
    $('#notice').classList.toggle('hidden',!snapshot.maintenance);$('#notice').textContent=snapshot.maintenance?'Maintenance en cours. Vous pouvez consulter les missions ; les nouvelles actions sont suspendues.':'';
    const context=$('#context');if(context.dataset.loaded!=='yes'){for(const c of snapshot.contexts){const o=el('option','',c.name);o.value=c.id;context.append(o);}context.dataset.loaded='yes';}
    $('#submit-mission').disabled=state.busy||snapshot.maintenance;
    renderMissions();renderAgents();renderCapabilities();
    window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot,online:true}}));
    if(state.selected&&!state.dirty&&!state.busy)await loadDetail(state.selected);
  }catch(error){state.online=false;document.body.classList.add('offline');$('#connection').textContent='Connexion interrompue';$('#notice').classList.remove('hidden');$('#notice').textContent=error.message+' Les informations affichées sont le dernier état connu.';$('#submit-mission').disabled=true;renderAgents();window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot:state.snapshot,online:false}}));}finally{state.refreshing=false;}
}
async function selectMission(id){state.selected=id;state.dirty=false;state.doc=null;state.detailKey=null;renderMissions();await loadDetail(id,true);if(window.innerWidth<820)$('#mission-detail').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});}
async function loadDetail(id,force=false){
  if(state.detailBusy)return;state.detailBusy=true;
  try{const d=await api('/missions/'+id);if(state.selected!==id)return;const key=JSON.stringify(d);state.detail=d;if(force||key!==state.detailKey){state.detailKey=key;renderDetail(d);}}
  catch(error){$('#mission-detail').replaceChildren(el('p','empty',error.message));}finally{state.detailBusy=false;}
}
function renderDetail(d){
  const n=$('#mission-detail');n.replaceChildren();const head=el('div','detail-head'),meta=el('div','detail-meta');
  meta.append(el('span','',d.identifier+(d.version?' · version '+d.version:'')),badge(d));head.append(meta,el('h2','',d.title));
  const actions=el('div','detail-actions'),native=el('a','','Détails dans Paperclip ↗');native.href=d.paperclip_url;native.target='_blank';native.rel='noopener';
  const reload=el('button','text-button','Actualiser');reload.type='button';reload.addEventListener('click',()=>{state.dirty=false;loadDetail(d.id,true);});actions.append(native,reload);head.append(actions);n.append(head);
  const content=el('div','detail-content');n.append(content);
  const conversation=el('details','mission-conversation');conversation.append(el('summary','','Votre demande et les précisions échangées'),el('p','',d.description));
  if(d.clarifications)conversation.append(el('p','',d.clarifications));content.append(conversation);
  if((state.snapshot?.office?.events||[]).some(e=>e.id.split(':')[0]===d.id)){
    const replay=el('button','replay-link','↺ Revoir le parcours enregistré');replay.type='button';replay.addEventListener('click',()=>window.atelierOffice?.replay(d.id));content.append(replay);
  }
  if(d.team.length){content.append(el('div','section-label','ÉQUIPE DE LA MISSION'),chain(d.team));}
  if(d.brief_matches===false)content.append(el('p','notice','La demande a changé. Un nouveau cadrage est nécessaire ; les anciennes validations ne s’appliquent plus.'));
  if(d.card)content.append(decisionCard(d));
  else if(d.decision_recorded)content.append(el('p','notice','Votre réponse est enregistrée. La suite démarrera automatiquement.'));
  if(d.can_revise)content.append(revisionForm(d));
  if(d.steps.length){content.append(el('div','section-label','ACTIVITÉ ENREGISTRÉE'));const list=el('ul','timeline');for(const s of d.steps){const row=el('li');row.append(el('span','',roles[s.stage]||s.stage),el('small','',(stepLabels[s.status]||s.status)+(s.finished_at?' · '+date(s.finished_at):'')));list.append(row);}content.append(list);}
  const names=Object.keys(d.documents);if(names.length){
    const labels={'cadrage.md':'Cadrage','livrable.md':d.result_matches_review?'Résultat contrôlé':'Brouillon','controle-qualite.md':'Contrôle qualité'};
    state.doc=names.includes(state.doc)?state.doc:(names.includes('livrable.md')?'livrable.md':names[0]);
    const tabs=el('div','document-tabs'),body=el('div');
    for(const name of names){const button=el('button','document-tab'+(state.doc===name?' active':''),labels[name]);button.type='button';button.addEventListener('click',()=>{state.doc=name;tabs.querySelectorAll('button').forEach(b=>b.classList.toggle('active',b===button));body.replaceChildren(resultView(d,name));});tabs.append(button);}
    content.append(tabs,body);body.append(resultView(d,state.doc));
  }else if(!d.decision_recorded)content.append(el('p','empty',d.status==='AWAITING_INFORMATION'?'L’équipe attend votre réponse pour cadrer la mission.':'Le cadrage apparaîtra ici dès sa préparation.'));
  if(d.usage&&Number.isFinite(d.usage.reported_tokens_known)){const u=d.usage;content.append(el('p','usage',u.agent_runs_or_reservations+' lancement(s) ou réservation(s) · '+Number(u.reported_tokens_known).toLocaleString('fr-FR')+' tokens déclarés'+(u.usage_complete?'':' · mesure partielle')+'. Coût monétaire et quota restant non disponibles.'));}
}
function decisionCard(d){
  const card=el('form','card');card.append(el('h3','',d.card.title||'Votre décision'));const feedbackNode=el('p','feedback');
  card.addEventListener('input',()=>state.dirty=true);card.addEventListener('change',()=>state.dirty=true);
  if(d.card.kind==='ask_user_questions'){
    const questions=d.card.payload.questionSet?.questions||[];
    for(const q of questions){const id='answer-'+q.id,label=el('label','',q.prompt);label.htmlFor=id;let field;
      if(q.answerMode==='single_select'){field=el('select');field.append(el('option','','Choisir…'));field.firstChild.value='';for(const o of q.options){const op=el('option','',o.label);op.value=o.id;field.append(op);}}
      else {field=el('textarea');field.rows=3;field.maxLength=2000;}field.id=id;field.name=q.id;field.required=true;card.append(label,field);
    }
    const button=el('button','primary','Envoyer mes réponses');button.type='submit';card.append(button,feedbackNode);
    card.addEventListener('submit',async e=>{e.preventDefault();const answers=questions.map(q=>({questionId:q.id,optionIds:q.answerMode==='single_select'?[card.elements[q.id].value]:[],...(q.answerMode==='single_select'?{}:{otherText:card.elements[q.id].value})}));await decide(d,{action:'answer',answers},card,feedbackNode);});
  }else{
    card.append(markdown(d.card.payload.detailsMarkdown||''));
    const label=el('label','','Si une modification est nécessaire');label.htmlFor='revision-reason';const reason=el('textarea');reason.id='revision-reason';reason.rows=2;reason.maxLength=1000;reason.placeholder='Décrivez ce qu’il faut revoir (facultatif).';card.append(label,reason);
    const buttons=el('div','card-buttons'),accept=el('button','primary',d.card.payload.acceptLabel||'Valider'),reject=el('button','secondary',d.card.payload.rejectLabel||'À revoir');accept.type='submit';reject.type='button';
    if(d.status==='AWAITING_RESULT'&&!d.result_matches_review){accept.disabled=true;card.append(el('p','feedback error','Le résultat ne correspond plus au contrôle. Ouvrez Paperclip pour le vérifier.'));}
    reject.addEventListener('click',()=>decide(d,{action:'reject',reason:reason.value},card,feedbackNode));buttons.append(accept,reject);card.append(buttons,feedbackNode);
    card.addEventListener('submit',async e=>{e.preventDefault();await decide(d,{action:'accept'},card,feedbackNode);});
  }return card;
}
async function decide(d,payload,form,feedbackNode){
  if(state.busy)return;state.busy=true;form.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{const result=await api('/missions/'+d.id+'/decision',{method:'POST',body:JSON.stringify({...payload,card_id:d.card.id,version:d.version,brief_sha256:d.brief_sha256})});state.dirty=false;feedback(feedbackNode,result.message);$('#notice').textContent=result.message;$('#notice').classList.remove('hidden');await loadDetail(d.id,true);}
  catch(error){feedback(feedbackNode,error.message,true);form.querySelectorAll('button').forEach(b=>b.disabled=false);}
  finally{state.busy=false;}
}
function revisionForm(d){
  const form=el('form','card');form.append(el('h3','','Adapter la demande'),el('p','','Le cadrage et les validations précédents seront conservés dans l’historique. Une nouvelle version sera préparée.'));
  const label=el('label','','Résultat attendu et modifications');label.htmlFor='revised-brief';const text=el('textarea');text.id='revised-brief';text.rows=7;text.minLength=15;text.maxLength=5000;text.required=true;
  text.value=d.description.replace(/^\s*(?:Contexte|Entreprise)\s*:[^\n]+\n*/i,'')+(d.clarifications?'\n\nPrécisions déjà fournies :\n'+d.clarifications:'')+(d.revision_reason?'\n\nModifications demandées : '+d.revision_reason:'');
  const select=el('select');select.id='revised-context';select.append(el('option','','Contexte à préciser'));select.firstChild.value='';
  for(const c of state.snapshot.contexts){const o=el('option','',c.name);o.value=c.id;select.append(o);}select.value=d.context||'';
  const contextLabel=el('label','','Activité');contextLabel.htmlFor=select.id;
  const button=el('button','primary','Préparer une nouvelle version');button.type='submit';const message=el('p','feedback');form.append(label,text,contextLabel,select,button,message);
  form.addEventListener('input',()=>state.dirty=true);form.addEventListener('change',()=>state.dirty=true);
  form.addEventListener('submit',async e=>{e.preventDefault();if(state.busy)return;state.busy=true;button.disabled=true;
    try{const result=await api('/missions/'+d.id,{method:'PATCH',body:JSON.stringify({description:text.value,context:select.value||null,version:d.version,brief_sha256:d.brief_sha256})});state.dirty=false;feedback(message,result.message);await loadDetail(d.id,true);}
    catch(error){feedback(message,error.message,true);}finally{state.busy=false;button.disabled=false;}
  });return form;
}
$('#mission-form').addEventListener('submit',async e=>{
  e.preventDefault();if(state.busy)return;state.busy=true;$('#submit-mission').disabled=true;feedback($('#form-feedback'),'Enregistrement…');
  try{const result=await api('/missions',{method:'POST',body:JSON.stringify({request_id:state.requestId,description:$('#brief').value,context:$('#context').value||null})});feedback($('#form-feedback'),result.identifier+' · '+result.message);state.requestId=crypto.randomUUID();$('#brief').value='';await refresh();await selectMission(result.id);}
  catch(error){feedback($('#form-feedback'),error.message,true);}
  finally{state.busy=false;$('#submit-mission').disabled=!!state.snapshot?.maintenance;}
});
$('#mission-form').addEventListener('reset',()=>{state.requestId=crypto.randomUUID();feedback($('#form-feedback'),'');});
document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b===button));document.querySelectorAll('.view').forEach(v=>v.classList.toggle('hidden',v.id!==button.dataset.view+'-view'));$('#breadcrumb').textContent='ESPACE DE TRAVAIL / '+button.textContent.trim().replace(/^[^A-Za-zÀ-ÿ]+/,'').toUpperCase();window.scrollTo({top:0,behavior:'auto'});}));
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{state.filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===button));renderMissions();}));
$('#include-tests').addEventListener('change',renderMissions);
window.atelier={selectMission};
$('#new-request').addEventListener('click',()=>{state.selected=null;state.detail=null;state.detailKey=null;state.dirty=false;renderMissions();$('#mission-detail').replaceChildren(el('div','assistant-welcome','Décrivez votre objectif ci-dessous. L’équipe préparera son cadrage et posera les questions utiles dans cette conversation.'));$('#brief').focus();if(innerWidth<761)document.querySelector('.bureau-assistant').scrollIntoView({behavior:'smooth',block:'start'});});
$('#assistant-expand').addEventListener('click',()=>{const box=document.querySelector('.bureau-assistant');box.classList.toggle('expanded');$('#assistant-expand').setAttribute('aria-label',box.classList.contains('expanded')?'Réduire les résultats':'Agrandir les résultats');});
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.querySelector('.bureau-assistant').classList.remove('expanded');});
refresh();setInterval(refresh,5000);
