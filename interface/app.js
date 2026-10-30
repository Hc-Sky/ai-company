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
function missionRow(m){const a=el('a','mission-row');a.href=missionHref(m);a.append(el('strong','',m.title),badge(m),el('small','',[m.identifier,contextName(m.context)].filter(Boolean).join(' · ')));return a;}
const columns=[['Brouillons',m=>m.draft],['Cadrage',m=>!m.draft&&['QUEUED','FRAMING','PREPARING'].includes(m.status)],['À valider',m=>attention.has(m.status)],['Production',m=>m.status==='EXECUTING'],['Terminées',m=>done.has(m.status)||m.status==='CANCELLED']];
function renderHome(rows){
  const fill=(id,list,empty)=>{const n=$(id);n.replaceChildren();if(!list.length)n.append(el('p','empty',empty));for(const m of list)n.append(missionRow(m));};
  const waiting=rows.filter(m=>attention.has(m.status)),working=rows.filter(m=>active.has(m.status)),finished=rows.filter(m=>done.has(m.status)).slice(0,4);
  fill('#home-attention',waiting,'Rien ne vous attend.');fill('#home-active',working,'Aucune mission en cours.');fill('#home-done',finished,'Aucune mission terminée.');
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
  for(const [title,test] of columns){const list=filtered.filter(test),col=el('section','board-column'+(title==='À valider'?' is-attention':''));const h=el('h2','',title);h.append(el('small','',String(list.length)));col.append(h);
    for(const m of list){const c=el('a','board-card');c.href=missionHref(m);const meta=el('span');meta.append(el('i','',m.identifier),el('i','',contextName(m.context)));c.append(el('strong','',m.title),meta);col.append(c);}board.append(col);}
  const table=$('#mission-list');table.replaceChildren();const head=el('div','table-row table-head');for(const t of ['Mission','Activité','Équipe','Statut'])head.append(el('span','',t));table.append(head);
  if(!filtered.length)table.append(el('p','empty','Aucune mission dans cette vue.'));
  for(const m of filtered){const r=el('a','table-row');r.href=missionHref(m);const t=el('span');t.append(el('strong','',m.title),el('small','',m.identifier));const b=el('span');b.append(badge(m));r.append(t,el('span','',contextName(m.context)),el('span','',teamNames(m)),b);table.append(r);}
}
const crew={'CEO IA':['Alex, CEO','Direction'],'CMO IA':['Léa, CMO','Cadrage des missions'],'Content Writer IA':['Iris, rédactrice','Rédaction'],'QA et Brand Reviewer':['Sam, QA','Contrôle qualité'],'Recherche concurrentielle IA':['Noé, recherche','Recherche et benchmarks'],'Atelier local Ollama':['Milo, essais','Essais locaux, sans quota Codex']};
function displayName(a){return crew[a.name]?.[0]||a.name;}
function jobTitle(a){return crew[a.name]?.[1]||a.title||a.role||'';}
function agentState(a){const live=state.online&&a.live_runs.some(r=>['running','queued'].includes(r.status));return !state.online?'État non actualisé':live?'En mission':a.status==='pending_approval'?'Recrutement à approuver':a.status==='terminated'?'Désactivé':'Disponible';}
function agentCard(a){
  const row=el('button','agent-row');row.type='button';const name=el('span','agent-name');name.append(el('strong','',displayName(a)),el('small','',jobTitle(a)));
  const live=agentState(a)==='En mission';row.append(el('span','avatar',displayName(a).slice(0,1).toUpperCase()),name,el('span','agent-status'+(live?' live':''),agentState(a)));
  row.addEventListener('click',()=>window.atelierOffice?.showAgent(a.id));return row;
}
const agentView={id:null,key:null,timer:null};
async function loadActivity(){
  if(!agentView.id)return;const id=agentView.id;
  try{const value=await api('/agents/'+id+'/activity');if(agentView.id!==id)return;const key=JSON.stringify(value);if(key!==agentView.key){agentView.key=key;renderActivity(value);}
    clearTimeout(agentView.timer);if(['running','queued'].includes(value.run?.status))agentView.timer=setTimeout(loadActivity,3000);}
  catch(error){if(agentView.id===id)$('#activity-body').replaceChildren(el('p','empty',error.message));}
}
function renderActivity(value){
  const agent=state.snapshot.agents.find(a=>a.id===agentView.id),host=$('#activity-body'),live=['running','queued'].includes(value.run?.status);host.replaceChildren();
  $('#activity-state').textContent=live?'En direct':value.run?'Dernier travail'+(value.run.finishedAt?', '+date(value.run.finishedAt):''):agentState(agent);$('#activity-state').className='agent-status'+(live?' live':'');
  if(value.mission){const a=el('a','activity-mission',value.mission.identifier);a.href='/atelier/mission?mission='+encodeURIComponent(value.mission.id);host.append(a);}
  if(!value.items.length)host.append(el('p','empty',value.run?'Aucun message enregistré pour ce travail.':'Cet agent n’a encore rien fait.'));
  for(const item of value.items)host.append(el(item.kind==='action'?'p':'blockquote','activity-'+item.kind,item.text));
  if(live)host.scrollTop=host.scrollHeight;
}
function showActivity(id){
  const a=state.snapshot?.agents.find(x=>x.id===id);if(!a)return;
  if(agentView.id===id){loadActivity();return;}
  agentView.id=id;agentView.key=null;const box=$('#agent-activity');box.replaceChildren();box.hidden=false;$('#team-full').hidden=true;
  const back=el('button','view-link','Toute l’équipe');back.type='button';back.onclick=()=>{agentView.id=null;clearTimeout(agentView.timer);box.hidden=true;$('#team-full').hidden=false;document.querySelectorAll('.office-pin.selected').forEach(p=>p.classList.remove('selected'));};
  const head=el('div','activity-head'),who=el('div');who.append(el('h2','',displayName(a)),el('small','',jobTitle(a)));const stateNode=el('span','agent-status',agentState(a));stateNode.id='activity-state';head.append(who,stateNode);
  const body=el('div','activity-body');body.id='activity-body';body.append(el('p','empty','Chargement…'));box.append(back,head,body);loadActivity();
}
addEventListener('atelier:agent',e=>showActivity(e.detail.id));
function renderAgents(){if(!state.snapshot)return;const key=JSON.stringify([state.snapshot.agents,state.online]);if(state.agentKey===key)return;state.agentKey=key;const n=$('#team-full');n.replaceChildren();for(const a of state.snapshot.agents)n.append(agentCard(a));}
function renderCapabilities(){const key=JSON.stringify(state.snapshot.capabilities);if(state.capKey===key)return;state.capKey=key;const n=$('#capability-list');n.replaceChildren();for(const c of state.snapshot.capabilities.capabilities){const card=el('article','capability-card');card.append(el('span','badge '+(c.status==='active'?'done':''),c.status==='active'?'Disponible':'À préparer'),el('h2','',c.name),el('p','',c.description));if(c.team.length)card.append(chain(c.team));const list=el('ul');for(const t of c.limitations)list.append(el('li','',t));card.append(list);n.append(card);}}
async function refresh(){
  if(state.refreshing)return;state.refreshing=true;
  try{
    const snapshot=await api('/snapshot');state.snapshot=snapshot;state.online=true;document.body.classList.remove('offline');
    $('#connection').textContent=snapshot.maintenance?'Maintenance':'Système connecté';
    $('#last-update').textContent='Dernière actualisation · '+date(snapshot.updated_at);
    $('#notice').classList.toggle('hidden',!snapshot.maintenance);$('#notice').textContent=snapshot.maintenance?'Maintenance en cours. Vous pouvez consulter les missions ; les nouvelles actions sont suspendues.':'';
    renderMissions();renderAgents();renderCapabilities();renderStudio();
    window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot,online:true}}));
  }catch(error){state.online=false;document.body.classList.add('offline');$('#connection').textContent='Connexion interrompue';$('#notice').classList.remove('hidden');$('#notice').textContent=error.message+' Les informations affichées sont le dernier état connu.';renderAgents();renderStudio();window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot:state.snapshot,online:false}}));}finally{state.refreshing=false;}
}
function selectMission(id){location.href='/atelier/mission?mission='+encodeURIComponent(id);}
document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b===button));document.querySelectorAll('.view').forEach(v=>v.classList.toggle('hidden',v.id!==button.dataset.view+'-view'));window.scrollTo({top:0,behavior:'auto'});}));
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{state.filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===button));renderMissions();}));
$('#include-tests').addEventListener('change',renderMissions);
window.atelier={selectMission,displayName};
$('#new-request').addEventListener('click',()=>{location.href='/atelier/mission?nouveau=1';});
document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();showCommands();}});
function renderStudio(){if(!state.snapshot)return;const missions=state.snapshot.missions.filter(m=>!m.technical);const waiting=missions.filter(m=>attention.has(m.status)).length;const working=missions.filter(m=>active.has(m.status)).length;$('#bureau-title').textContent=!state.online?'Connexion interrompue.':waiting?(waiting>1?waiting+' décisions vous attendent.':'Une décision vous attend.'):working?(working>1?working+' missions sont en cours.':'Une mission est en cours.'):'Rien à décider pour l’instant.';}
function showCommands(){const dialog=$('#command-menu');if(!dialog.open)dialog.showModal();$('#command-search').value='';renderCommands();$('#command-search').focus();}
function renderCommands(){const q=$('#command-search').value.toLocaleLowerCase('fr');const host=$('#command-results');host.replaceChildren();const add=(title,subtitle,action)=>{if(q&&!(title+' '+subtitle).toLocaleLowerCase('fr').includes(q))return;const b=el('button','command-item');b.type='button';b.append(el('strong','',title),el('small','',subtitle));b.onclick=()=>{$('#command-menu').close();action();};host.append(b);};add('Nouvelle demande','Préparer une mission avec l’assistant',()=>$('#new-request').click());add('Toutes les missions','Tableau et liste',()=>document.querySelector('[data-view=work]').click());add('Équipe','Personnes et activité',()=>document.querySelector('[data-view=team]').click());for(const m of state.snapshot?.missions||[])if(!m.technical)add(m.title,m.identifier+' · '+m.label,()=>selectMission(m.id));if(!host.children.length)host.append(el('p','empty','Aucun dossier trouvé. Essayez un autre mot.'));}
$('#quick-open').onclick=showCommands;$('#command-search').oninput=renderCommands;$('#command-close').onclick=()=>$('#command-menu').close();
for(const [id,list] of [['show-board',false],['show-list',true]])$('#'+id).onclick=()=>{document.body.classList.toggle('work-list',list);$('#show-board').classList.toggle('active',!list);$('#show-list').classList.toggle('active',list);};
function openFromHash(){const target={'#equipe':'team','#missions':'work'}[location.hash];if(target)document.querySelector('[data-view='+target+']').click();}
openFromHash();addEventListener('hashchange',openFromHash);
const replayId=new URLSearchParams(location.search).get('revoir');if(replayId){document.querySelector('[data-view=team]').click();addEventListener('atelier:snapshot',()=>window.atelierOffice?.replay(replayId),{once:true});}
refresh();setInterval(refresh,5000);
