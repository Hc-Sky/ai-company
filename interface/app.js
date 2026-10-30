'use strict';
const $=s=>document.querySelector(s);
const state={snapshot:null,selected:null,detail:null,detailKey:null,filter:'all',requestId:crypto.randomUUID(),dirty:false,busy:false,doc:null,online:false,detailBusy:false};
const token=$('meta[name="atelier-token"]').content;
const attention=new Set(['AWAITING_INFORMATION','AWAITING_LAUNCH','AWAITING_RESULT','PLAN_REJECTED','RESULT_REJECTED','REVIEW_REQUIRED','SOURCE_UNAVAILABLE','CAPABILITY_UNAVAILABLE','STOPPED_REVIEW_REQUIRED','INTERRUPTED_REQUIRES_REVIEW','NEEDS_INFORMATION']);
const active=new Set(['FRAMING','EXECUTING','QUEUED','PREPARING']);
const done=new Set(['APPROVED','TECHNICAL_RECIPE_COMPLETE','CLOSED','CANCELLED','DEFERRED_BY_USER']);
function chain(team){const n=el('div','team-chain');team.forEach((r,i)=>{if(i)n.append(el('span','chain-arrow','→'));n.append(el('span','chain-role',roles[r]||r));});return n;}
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
function missionHref(m){return '/atelier/mission?'+(m.draft?'dossier=':'mission=')+encodeURIComponent(m.id);}
function contextName(id){return state.snapshot?.contexts.find(c=>c.id===id)?.name||'';}
function teamNames(m){return (m.team||[]).map(r=>roles[r]||r).join(' → ');}
function statusMark(m){const [ic,color]=attention.has(m.status)?['alert','t-orange']:active.has(m.status)?['bolt','t-blue']:done.has(m.status)?['check','t-green']:['circle','t-gray'];return tile(ic,color);}
function missionRow(m){const a=el('a','mission-row');a.href=missionHref(m);const text=el('span','row-text');text.append(el('strong','',m.title),el('small','',[m.identifier,contextName(m.context)].filter(Boolean).join(' · ')));a.append(statusMark(m),text,badge(m));return a;}
const columns=[['Brouillons',m=>m.draft],['Cadrage',m=>!m.draft&&['QUEUED','FRAMING','PREPARING'].includes(m.status)],['À valider',m=>attention.has(m.status)],['Production',m=>m.status==='EXECUTING'],['Terminées',m=>done.has(m.status)||m.status==='CANCELLED']];
function renderHome(rows){
  const fill=(id,list,empty)=>{const n=$(id);n.replaceChildren();if(!list.length)n.append(el('p','empty',empty));for(const m of list)n.append(missionRow(m));};
  const waiting=rows.filter(m=>attention.has(m.status)),working=rows.filter(m=>active.has(m.status)),finished=rows.filter(m=>done.has(m.status)).slice(0,4);
  fill('#home-attention',waiting,'Rien ne vous attend.');fill('#home-active',working,'Aucune mission en cours.');fill('#home-done',finished,'Aucune mission terminée.');
  $('#count-attention').textContent=waiting.length;$('#count-active').textContent=working.length;$('#count-done').textContent=rows.filter(m=>done.has(m.status)).length;
  $('#attention-total').textContent=waiting.length||'';$('#active-total').textContent=working.length||'';$('#block-attention').classList.toggle('is-attention',waiting.length>0);
}
function renderMissions(){
  const s=state.snapshot;if(!s)return;
  const drafts=(s.drafts||[]).map(d=>({id:d.id,draft:true,identifier:'Brouillon',title:d.title,label:'En préparation',status:'PREPARING',context:d.context,team:[]}));
  const rows=[...drafts,...s.missions.filter(m=>$('#include-tests').checked||(!m.technical&&m.status!=='CANCELLED'&&m.status!=='DEFERRED_BY_USER'))];
  $('#mission-count').textContent=rows.length||'';
  const count=rows.filter(m=>attention.has(m.status)).length;$('#attention-count').textContent=count?'('+count+')':'';
  const filtered=rows.filter(m=>state.filter==='all'||(state.filter==='attention'&&attention.has(m.status))||(state.filter==='active'&&active.has(m.status))||(state.filter==='done'&&done.has(m.status)));
  const key=JSON.stringify([rows,filtered]);if(state.listKey===key)return;state.listKey=key;
  renderHome(rows);
  const board=$('#work-board');board.replaceChildren();
  for(const [title,test] of columns){const list=filtered.filter(test),col=el('section','board-column'+(title==='À valider'?' is-attention':''));const h=el('h2');const lead=el('span');lead.append(el('i','column-dot c-'+columns.findIndex(c=>c[0]===title)),document.createTextNode(title));h.append(lead,el('small','',String(list.length)));col.append(h);
    for(const m of list){const c=el('a','board-card');c.href=missionHref(m);const meta=el('span');meta.append(el('i','',m.identifier),el('i','',contextName(m.context)));c.append(el('strong','',m.title),meta);col.append(c);}board.append(col);}
  const table=$('#mission-list');table.replaceChildren();const head=el('div','table-row table-head');for(const t of ['Mission','Activité','Équipe','Statut'])head.append(el('span','',t));table.append(head);
  if(!filtered.length)table.append(el('p','empty','Aucune mission dans cette vue.'));
  for(const m of filtered){const r=el('a','table-row');r.href=missionHref(m);const t=el('span','table-title');t.append(statusMark(m));const tt=el('span');tt.append(el('strong','',m.title),el('small','',m.identifier));t.append(tt);const b=el('span');b.append(badge(m));r.append(t,el('span','',contextName(m.context)),el('span','',teamNames(m)),b);table.append(r);}
}
const crew={'CEO IA':['Alex, CEO','Direction'],'CMO IA':['Léa, CMO','Cadrage des missions'],'Content Writer IA':['Iris, rédactrice','Rédaction'],'QA et Brand Reviewer':['Sam, QA','Contrôle qualité'],'Recherche concurrentielle IA':['Noé, recherche','Recherche et benchmarks'],'Atelier local Ollama':['Milo, essais','Essais locaux, sans quota Codex']};
function displayName(a){return crew[a.name]?.[0]||a.name;}
function jobTitle(a){return crew[a.name]?.[1]||a.title||a.role||'';}
function agentState(a){const live=state.online&&a.live_runs.some(r=>['running','queued'].includes(r.status));return !state.online?'État non actualisé':live?'Au travail':a.status==='pending_approval'?'Recrutement à approuver':a.status==='terminated'?'Désactivé':'Au repos';}
function agentCard(a){
  const row=el('button','agent-row');row.type='button';const name=el('span','agent-name');name.append(el('strong','',displayName(a)),el('small','',jobTitle(a)));
  const live=agentState(a)==='Au travail';const av=el('span','avatar crew-'+(({'CMO IA':'CMO','Content Writer IA':'WRITER','QA et Brand Reviewer':'QA','Recherche concurrentielle IA':'RESEARCH','CEO IA':'CEO'})[a.name]||''),displayName(a).slice(0,1).toUpperCase());row.append(av,name,el('span','agent-status'+(live?' live':''),agentState(a)));
  row.addEventListener('click',()=>window.atelierOffice?.showAgent(a.id));return row;
}
const agentView={id:null,key:null,timer:null};
async function loadActivity(){
  if(!agentView.id)return;const id=agentView.id;
  try{const value=await api('/agents/'+id+'/activity');if(agentView.id!==id)return;const key=JSON.stringify(value);if(key!==agentView.key){agentView.key=key;renderActivity(value);}
    clearTimeout(agentView.timer);if(['running','queued'].includes(value.run?.status))agentView.timer=setTimeout(loadActivity,3000);}
  catch(error){if(agentView.id===id)$('#activity-body').replaceChildren(el('p','empty',error.message));}
}
function memberOf(id){return state.snapshot?.office?.members?.find(m=>m.agent_id===id);}
function timeline(items){const f=document.createDocumentFragment();for(const item of items){const row=el(item.kind==='action'?'p':'blockquote','activity-'+item.kind);if(item.kind==='action')row.append(window.atelierIcon('chevron'));row.append(document.createTextNode(item.text));f.append(row);}return f;}
function renderActivity(value){
  const agent=state.snapshot.agents.find(a=>a.id===agentView.id),host=$('#activity-body'),live=['running','queued'].includes(value.run?.status),waiting=memberOf(agentView.id)?.requests||[],name=displayName(agent).split(',')[0];host.replaceChildren();
  const pill=$('#activity-state');pill.textContent=live?'Au travail':waiting.length?'Attend votre décision':'Au repos';pill.className='agent-status'+(live?' live':waiting.length?' waiting':'');
  if(live){
    const now=el('div','activity-now');now.append(el('small','','En ce moment'),el('strong','',currentAction(value.items)||'Démarre son travail'));host.append(now);
    if(value.mission){const a=el('a','activity-mission','Mission '+value.mission.identifier);a.href='/atelier/mission?mission='+encodeURIComponent(value.mission.id);host.append(a);}
    host.append(timeline(value.items));host.scrollTop=host.scrollHeight;return;
  }
  const rest=el('div','activity-rest');rest.append(tile(waiting.length?'alert':'moon',waiting.length?'t-orange':'t-gray'),el('p','',waiting.length?name+' attend votre réponse.':name+' n’a rien en cours.'));host.append(rest);
  for(const w of waiting){const a=el('a','activity-mission','Répondre : '+w.identifier);a.href='/atelier/mission?mission='+encodeURIComponent(w.id);host.append(a);}
  if(value.run&&value.items.length){const past=el('details','activity-past');const when=value.run.finishedAt?date(value.run.finishedAt):'';past.append(el('summary','','Dernier travail terminé'+(value.mission?' · '+value.mission.identifier:'')+(when?' · '+when:'')));
    if(value.mission){const a=el('a','activity-mission','Ouvrir la mission');a.href='/atelier/mission?mission='+encodeURIComponent(value.mission.id);past.append(a);}past.append(timeline(value.items));host.append(past);}
  else if(!value.run)host.append(el('p','empty',name+' n’a encore travaillé sur aucune mission.'));
}
function currentAction(items){const last=[...items].reverse().find(i=>i.kind==='action'||i.kind==='message');if(!last)return '';const first=last.text.split(/(?<=[.!?:])\s/)[0];return first.length>70?first.slice(0,69)+'…':first;}
const bubbles={busy:false};
async function refreshBubbles(){
  if(bubbles.busy||!state.snapshot||$('#team-view').classList.contains('hidden')||!window.atelierOffice?.setBubble)return;bubbles.busy=true;
  try{for(const a of state.snapshot.agents){const running=state.online&&a.live_runs.some(r=>r.status==='running');
    if(!running){window.atelierOffice.setBubble(a.id,'');continue;}
    try{const value=await api('/agents/'+a.id+'/activity');window.atelierOffice.setBubble(a.id,currentAction(value.items)||'Démarre son travail');}catch{}}}
  finally{bubbles.busy=false;}
}
setInterval(refreshBubbles,4000);
function showActivity(id){
  const a=state.snapshot?.agents.find(x=>x.id===id);if(!a)return;
  if(agentView.id===id){loadActivity();return;}
  agentView.id=id;agentView.key=null;try{sessionStorage.setItem('atelier.team.agent',id);}catch{}const box=$('#agent-activity');box.replaceChildren();box.hidden=false;$('#team-full').hidden=true;
  const back=el('button','view-link','Toute l’équipe');back.type='button';back.onclick=()=>{agentView.id=null;try{sessionStorage.removeItem('atelier.team.agent');}catch{}clearTimeout(agentView.timer);box.hidden=true;$('#team-full').hidden=false;document.querySelectorAll('.office-pin.selected').forEach(p=>p.classList.remove('selected'));};
  const head=el('div','activity-head'),who=el('div');who.append(el('h2','',displayName(a)),el('small','',jobTitle(a)));const stateNode=el('span','agent-status',agentState(a));stateNode.id='activity-state';head.append(who,stateNode);
  const body=el('div','activity-body');body.id='activity-body';body.append(el('p','empty','Chargement…'));box.append(back,head,body);loadActivity();
}
addEventListener('atelier:agent',e=>showActivity(e.detail.id));
function renderAgents(){if(!state.snapshot)return;const key=JSON.stringify([state.snapshot.agents,state.online]);if(state.agentKey===key)return;state.agentKey=key;const n=$('#team-full');n.replaceChildren();for(const a of state.snapshot.agents)n.append(agentCard(a));}
const capabilityStyle={analyse:['chart','t-blue'],benchmark:['scale','t-orange'],contenu:['pen','t-purple'],'support-visuel':['slides','t-pink'],developpement:['code','t-teal'],'actions-metier':['link','t-green']};
const crewNames={CMO:'Léa',WRITER:'Iris',RESEARCH:'Noé',QA:'Sam'};
function tile(name,color){const t=el('span','tile '+color);t.append(window.atelierIcon(name));return t;}
function renderCapabilities(){
  const key=JSON.stringify(state.snapshot.capabilities);if(state.capKey===key)return;state.capKey=key;const n=$('#capability-list');n.replaceChildren();
  const all=state.snapshot.capabilities.capabilities;
  for(const [title,list,active] of [['Disponible maintenant',all.filter(c=>c.status==='active'),true],['À venir',all.filter(c=>c.status!=='active'),false]]){
    if(!list.length)continue;n.append(el('h2','capability-group',title));const grid=el('div','capability-grid'+(active?'':' is-planned'));
    for(const c of list){const [ic,color]=capabilityStyle[c.id]||['idea','t-gray'];const card=el('article','capability-card');card.append(tile(ic,color),el('h3','',c.name),el('p','',c.description));
      if(c.team.length){const team=el('div','capability-team');for(const r of c.team)team.append(el('span','crew-dot crew-'+r,(crewNames[r]||r).slice(0,1)));team.append(el('small','',c.team.map(r=>crewNames[r]||r).join(', ')));card.append(team);}
      const more=el('details','capability-limits');more.append(el('summary','',active?'Ce que ça ne fait pas':'Ce qu’il reste à préparer'));const ul=el('ul');for(const t of c.limitations)ul.append(el('li','',t));more.append(ul);card.append(more);
      if(active){const go=el('a','capability-start','Démarrer une demande');go.href='/atelier/mission?nouveau=1&type='+encodeURIComponent(c.id);card.append(go);}
      grid.append(card);}
    n.append(grid);
  }
}
async function refresh(){
  if(state.refreshing)return;state.refreshing=true;
  try{
    const snapshot=await api('/snapshot');state.snapshot=snapshot;state.online=true;try{sessionStorage.setItem('atelier.team',JSON.stringify({agents:snapshot.agents,office:snapshot.office}));}catch{}document.body.classList.remove('offline');
    $('#connection').textContent=snapshot.maintenance?'Maintenance':'Système connecté';
    $('#last-update').textContent='Dernière actualisation · '+date(snapshot.updated_at);
    $('#notice').classList.toggle('hidden',!snapshot.maintenance);$('#notice').textContent=snapshot.maintenance?'Maintenance en cours. Vous pouvez consulter les missions ; les nouvelles actions sont suspendues.':'';
    renderMissions();renderAgents();renderCapabilities();renderStudio();
    window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot,online:true}}));
  }catch(error){state.online=false;document.body.classList.add('offline');$('#connection').textContent='Connexion interrompue';$('#notice').classList.remove('hidden');$('#notice').textContent=error.message+' Les informations affichées sont le dernier état connu.';renderAgents();renderStudio();window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot:state.snapshot,online:false}}));}finally{state.refreshing=false;}
}
function selectMission(id){location.href='/atelier/mission?mission='+encodeURIComponent(id);}
document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b===button));document.querySelectorAll('.view').forEach(v=>v.classList.toggle('hidden',v.id!==button.dataset.view+'-view'));history.replaceState(null,'',location.pathname+location.search+({team:'#equipe',work:'#missions'}[button.dataset.view]||''));window.scrollTo({top:0,behavior:'auto'});}));
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{state.filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===button));renderMissions();}));
$('#include-tests').addEventListener('change',renderMissions);
window.atelier={selectMission,displayName};
$('#new-request').addEventListener('click',()=>{location.href='/atelier/mission?nouveau=1';});
document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();showCommands();}});
function renderStudio(){if(!state.snapshot)return;const missions=state.snapshot.missions.filter(m=>!m.technical);const waiting=missions.filter(m=>attention.has(m.status)).length;const working=missions.filter(m=>active.has(m.status)).length;$('#bureau-title').textContent=!state.online?'Connexion interrompue.':waiting?(waiting>1?waiting+' décisions vous attendent.':'Une décision vous attend.'):working?(working>1?working+' missions sont en cours.':'Une mission est en cours.'):'Rien à décider pour l’instant.';}
function showCommands(){const dialog=$('#command-menu');if(!dialog.open)dialog.showModal();$('#command-search').value='';renderCommands();$('#command-search').focus();}
function renderCommands(){
  const q=$('#command-search').value.toLocaleLowerCase('fr');const host=$('#command-results');host.replaceChildren();
  const add=(title,subtitle,ic,color,action)=>{if(q&&!(title+' '+subtitle).toLocaleLowerCase('fr').includes(q))return;const b=el('button','command-item');b.type='button';const text=el('span');text.append(el('strong','',title),el('small','',subtitle));b.append(tile(ic,color),text);b.onclick=()=>{$('#command-menu').close();action();};host.append(b);};
  add('Nouvelle demande','Préparer une mission avec l’assistant','plus','t-blue',()=>$('#new-request').click());
  add('Toutes les missions','Tableau et liste','board','t-orange',()=>document.querySelector('[data-view=work]').click());
  add('Bibliothèque','Vos documents et sources','library','t-green',()=>{location.href='/atelier/bibliotheque';});
  add('Équipe','Le bureau et les agents','people','t-purple',()=>document.querySelector('[data-view=team]').click());
  for(const a of state.snapshot?.agents||[])add(displayName(a),jobTitle(a),'people','t-gray',()=>{document.querySelector('[data-view=team]').click();window.atelierOffice?.showAgent(a.id);});
  for(const m of state.snapshot?.missions||[])if(!m.technical&&m.status!=='CANCELLED'&&m.status!=='DEFERRED_BY_USER')add(m.title,m.identifier+' · '+m.label,'doc','t-gray',()=>selectMission(m.id));
  for(const d of state.snapshot?.drafts||[])add(d.title,'Brouillon','doc','t-gray',()=>{location.href='/atelier/mission?dossier='+encodeURIComponent(d.id);});
  if(!host.children.length)host.append(el('p','empty','Aucun résultat. Essayez un autre mot.'));
  host.querySelector('.command-item')?.classList.add('is-active');
}
$('#command-search').addEventListener('keydown',e=>{const items=[...$('#command-results').querySelectorAll('.command-item')];const i=items.findIndex(x=>x.classList.contains('is-active'));
  if(e.key==='Enter'){e.preventDefault();items[i]?.click();}
  else if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!items.length)return;items[i]?.classList.remove('is-active');const next=items[(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length];next.classList.add('is-active');next.scrollIntoView({block:'nearest'});}});
document.querySelectorAll('[data-goto]').forEach(b=>b.addEventListener('click',()=>{document.querySelector('[data-view=work]').click();document.querySelector('[data-filter='+b.dataset.goto+']').click();}));
if(new URLSearchParams(location.search).has('recherche'))addEventListener('atelier:snapshot',showCommands,{once:true});
$('#quick-open').onclick=showCommands;$('#command-search').oninput=renderCommands;$('#command-close').onclick=()=>$('#command-menu').close();
for(const [id,list] of [['show-board',false],['show-list',true]])$('#'+id).onclick=()=>{document.body.classList.toggle('work-list',list);$('#show-board').classList.toggle('active',!list);$('#show-list').classList.toggle('active',list);};
function openFromHash(){const target={'#equipe':'team','#missions':'work'}[location.hash];if(target)document.querySelector('[data-view='+target+']').click();}
openFromHash();addEventListener('hashchange',openFromHash);
// Retour sur Équipe : le dernier état connu s'affiche tout de suite, puis l'actualisation prend le relais.
if(location.hash==='#equipe'){try{
  const known=JSON.parse(sessionStorage.getItem('atelier.team')||'null'),agent=sessionStorage.getItem('atelier.team.agent');
  if(known&&!state.snapshot){state.snapshot=known;state.online=true;renderAgents();window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot:known,online:true}}));}
  if(agent&&state.snapshot?.agents.some(a=>a.id===agent))window.atelierOffice?.showAgent(agent);
}catch{}}
document.body.classList.add('view-ready');
const replayId=new URLSearchParams(location.search).get('revoir');if(replayId){document.querySelector('[data-view=team]').click();addEventListener('atelier:snapshot',()=>window.atelierOffice?.replay(replayId),{once:true});}
refresh();setInterval(refresh,5000);
