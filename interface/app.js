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
function renderMissions(){
  const s=state.snapshot;if(!s)return;
  const drafts=(s.drafts||[]).map(d=>({id:d.id,draft:true,identifier:'Brouillon',title:d.title,label:'En préparation',status:'PREPARING'}));
  const rows=[...drafts,...s.missions.filter(m=>$('#include-tests').checked||(!m.technical&&m.status!=='CANCELLED'&&m.status!=='DEFERRED_BY_USER'))];
  $('#mission-count').textContent=rows.length+' mission'+(rows.length>1?'s':'');
  const count=rows.filter(m=>attention.has(m.status)).length;$('#attention-count').textContent=count?'('+count+')':'';
  const filtered=rows.filter(m=>state.filter==='all'||(state.filter==='attention'&&attention.has(m.status))||(state.filter==='active'&&active.has(m.status))||(state.filter==='done'&&done.has(m.status)));
  const key=JSON.stringify([filtered,state.selected]);if(state.listKey===key)return;state.listKey=key;
  const list=$('#mission-list');list.replaceChildren();
  if(!filtered.length)list.append(el('p','empty','Aucune mission dans cette vue.'));
  for(const m of filtered){const button=el('button','mission-row'+(m.id===state.selected?' selected':''));button.type='button';button.dataset.missionId=m.id;
    const meta=el('span','row-meta');meta.append(el('span','',m.identifier),badge(m));button.append(meta,el('strong','',m.title));
    button.addEventListener('click',()=>{location.href=m.draft?'/atelier/mission?dossier='+encodeURIComponent(m.id):'/atelier/mission?mission='+encodeURIComponent(m.id);});list.append(button);
  }
}
const crew={'CEO IA':['Alex, CEO','Direction'],'CMO IA':['Léa, CMO','Cadrage des missions'],'Content Writer IA':['Iris, rédactrice','Rédaction'],'QA et Brand Reviewer':['Sam, QA','Contrôle qualité'],'Recherche concurrentielle IA':['Noé, recherche','Recherche et benchmarks'],'Atelier local Ollama':['Milo, essais','Essais locaux, sans quota Codex']};
function displayName(a){return crew[a.name]?.[0]||a.name;}
function jobTitle(a){return crew[a.name]?.[1]||a.title||a.role||'';}
function agentCard(a){
  const live=state.online&&a.live_runs.some(r=>['running','queued'].includes(r.status));
  const card=el('article','agent-card'+(live?' live':''));const top=el('div','agent-top');
  const initials=displayName(a).slice(0,1).toUpperCase();
  const identity=el('div');identity.append(el('h3','',displayName(a)),el('small','',jobTitle(a)));top.append(el('span','avatar',initials),identity);
  const label=!state.online?'État non actualisé':live?'En mission':a.status==='paused'?'En attente d’une mission':a.status==='pending_approval'?'Recrutement à approuver':a.status==='idle'?'Au repos':a.status==='terminated'?'Désactivé':'État à vérifier';
  card.append(top,el('div','agent-state',label));const inspect=el('button','secondary','Voir son activité ↗');inspect.type='button';inspect.addEventListener('click',()=>{document.querySelector('[data-view=missions]').click();window.atelierOffice?.showAgent(a.id);});card.append(inspect);return card;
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
    renderMissions();renderAgents();renderCapabilities();renderStudio();
    window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot,online:true}}));
  }catch(error){state.online=false;document.body.classList.add('offline');$('#connection').textContent='Connexion interrompue';$('#notice').classList.remove('hidden');$('#notice').textContent=error.message+' Les informations affichées sont le dernier état connu.';renderAgents();renderStudio();window.dispatchEvent(new CustomEvent('atelier:snapshot',{detail:{snapshot:state.snapshot,online:false}}));}finally{state.refreshing=false;}
}
function selectMission(id){location.href='/atelier/mission?mission='+encodeURIComponent(id);}
document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b===button));document.querySelectorAll('.view').forEach(v=>v.classList.toggle('hidden',v.id!==button.dataset.view+'-view'));$('#breadcrumb').textContent='ESPACE DE TRAVAIL / '+button.textContent.trim().replace(/^[^A-Za-zÀ-ÿ]+/,'').toUpperCase();window.scrollTo({top:0,behavior:'auto'});}));
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{state.filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===button));renderMissions();}));
$('#include-tests').addEventListener('change',renderMissions);
window.atelier={selectMission,displayName};
$('#new-request').addEventListener('click',()=>{location.href='/atelier/mission?nouveau=1';});
document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='k'){e.preventDefault();showCommands();}});
function renderStudio(){if(!state.snapshot)return;const missions=state.snapshot.missions.filter(m=>!m.technical);const waiting=missions.filter(m=>attention.has(m.status)).length;const working=missions.filter(m=>active.has(m.status)).length;$('#bureau-title').textContent=!state.online?'Connexion interrompue.':waiting?(waiting>1?waiting+' décisions vous attendent.':'Une décision vous attend.'):working?(working>1?working+' missions sont en cours.':'Une mission est en cours.'):'Rien à décider pour l’instant.';$('#studio-pulse').textContent=!state.online?'Connexion interrompue · dernier état connu':waiting?waiting+' mission(s) attendent votre avis':working?working+' mission(s) en mouvement':'Tout est à jour';}
function showCommands(){const dialog=$('#command-menu');if(!dialog.open)dialog.showModal();$('#command-search').value='';renderCommands();$('#command-search').focus();}
function renderCommands(){const q=$('#command-search').value.toLocaleLowerCase('fr');const host=$('#command-results');host.replaceChildren();const add=(title,subtitle,action)=>{if(q&&!(title+' '+subtitle).toLocaleLowerCase('fr').includes(q))return;const b=el('button','command-item');b.type='button';b.append(el('strong','',title),el('small','',subtitle));b.onclick=()=>{$('#command-menu').close();action();};host.append(b);};add('Nouvelle demande','Préparer une mission avec l’assistant',()=>$('#new-request').click());add('Retrouver l’équipe','Personnes et activité',()=>document.querySelector('[data-view=team]').click());for(const m of state.snapshot?.missions||[])if(!m.technical)add(m.title,m.identifier+' · '+m.label,()=>selectMission(m.id));if(!host.children.length)host.append(el('p','empty','Aucun dossier trouvé. Essayez un autre mot.'));}
$('#quick-open').onclick=showCommands;$('#command-search').oninput=renderCommands;$('#command-close').onclick=()=>$('#command-menu').close();
for(const [id,board] of [['space-view',false],['board-view',true]])$('#'+id).onclick=()=>{document.body.classList.toggle('board-mode',board);$('#space-view').classList.toggle('active',!board);$('#board-view').classList.toggle('active',board);};
if(location.hash==='#equipe')document.querySelector('[data-view=team]').click();
const replayId=new URLSearchParams(location.search).get('revoir');if(replayId)addEventListener('atelier:snapshot',()=>window.atelierOffice?.replay(replayId),{once:true});
refresh();setInterval(refresh,5000);
