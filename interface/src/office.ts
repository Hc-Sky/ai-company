/* L’Atelier ↔ Pixel Agents. Only authenticated portal snapshots drive work. */
import {OfficeState} from '../../vendor/pixel-agents/webview-ui/src/office/engine/officeState';
import {renderFrame} from '../../vendor/pixel-agents/webview-ui/src/office/engine/renderer';
import {setCharacterTemplates} from '../../vendor/pixel-agents/webview-ui/src/office/sprites/spriteData';
import {setFloorSprites} from '../../vendor/pixel-agents/webview-ui/src/office/floorTiles';
import {setWallSprites} from '../../vendor/pixel-agents/webview-ui/src/office/wallTiles';
import {buildDynamicCatalog} from '../../vendor/pixel-agents/webview-ui/src/office/layout/furnitureCatalog';
import {findPath} from '../../vendor/pixel-agents/webview-ui/src/office/layout/tileMap';
import {CharacterState,Direction,TILE_SIZE} from '../../vendor/pixel-agents/webview-ui/src/office/types';
const $=(s:string)=>document.querySelector(s) as HTMLElement;
const base='/atelier/pixel/';
let office:OfficeState,latest:any=null,online=false,initialized=false,lastEventIds:Set<string>|null=null;
const identities=new Map<string,number>(),pins=new Map<number,HTMLButtonElement>(),lastStates=new Map<string,string>();
let nextId=1,focus:string|null=null,replay:any=null,motionPaused=matchMedia('(prefers-reduced-motion: reduce)').matches;
let lastSaved=0,lastReceived=0,ageExpired=false,raf=0,lastFrame=0,pendingRelays:any[]=[];
const motions=new Map<number,{until:number,label:string}>();
const labels:Record<string,string>={CMO:'Cadrage',WRITER:'Rédaction',RESEARCH:'Recherche',QA:'Qualité'};
function element(tag:string,text?:string,cls?:string){const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;}
function select(id:string){(window as any).atelier?.selectMission(id);}
async function imageData(file:string){const image=new Image();image.src=base+file;await image.decode();const c=document.createElement('canvas');c.width=image.width;c.height=image.height;const ctx=c.getContext('2d')!;ctx.drawImage(image,0,0);return {width:c.width,height:c.height,data:ctx.getImageData(0,0,c.width,c.height).data};}
function sprite(img:any,x:number,y:number,w:number,h:number){return Array.from({length:h},(_,r)=>Array.from({length:w},(_,c)=>{const i=((y+r)*img.width+x+c)*4;const a=img.data[i+3];if(a<2)return '';return '#'+Array.from(img.data.slice(i,i+(a===255?3:4))).map((v:any)=>v.toString(16).padStart(2,'0')).join('')}));}
async function assets(){
 const res=await fetch(base+'catalog.json');if(!res.ok)throw Error('Catalogue Pixel Agents indisponible');const catalog=await res.json();
 const sprites:Record<string,any>={};await Promise.all(catalog.map(async(a:any)=>{const img=await imageData(a.file);sprites[a.id]=sprite(img,0,0,img.width,img.height)}));buildDynamicCatalog({catalog,sprites});
 const characters=await Promise.all(Array.from({length:6},async(_,i)=>{const img=await imageData('characters/char_'+i+'.png');const data:any={};['down','up','right'].forEach((dir,row)=>{data[dir]=Array.from({length:7},(_,frame)=>sprite(img,frame*16,row*32,16,32))});return data}));setCharacterTemplates(characters);
 setFloorSprites(await Promise.all(Array.from({length:9},async(_,i)=>{const img=await imageData('floors/floor_'+i+'.png');return sprite(img,0,0,16,16)})));
 const wall=await imageData('walls/wall_0.png');setWallSprites([Array.from({length:16},(_,i)=>sprite(wall,(i%4)*16,Math.floor(i/4)*32,16,32))]);
}
// Plan du bureau en trois niveaux, comme l'organigramme : décision, production, puis métiers et postes à pourvoir.
const rooms=[
 {name:'Direction',col:1,row:1,w:14,h:8,tile:5,color:{h:18,s:34,b:-22,c:-6,colorize:true}},
 {name:'Cadrage',col:16,row:1,w:18,h:8,tile:1,color:{h:34,s:30,b:2,c:-10,colorize:true}},
 {name:'Salle de pause',col:35,row:1,w:11,h:8,tile:1,color:{h:172,s:22,b:-14,c:-8,colorize:true}},
 {name:'Recherche',col:1,row:10,w:14,h:8,tile:3,color:{h:205,s:26,b:-4,c:-8,colorize:true}},
 {name:'Rédaction',col:16,row:10,w:14,h:8,tile:2,color:{h:135,s:16,b:-6,c:-8,colorize:true}},
 {name:'Qualité',col:31,row:10,w:15,h:8,tile:4,color:{h:45,s:10,b:6,c:-12,colorize:true}},
 {name:'Relation client',col:1,row:19,w:7,h:9,tile:2,color:{h:330,s:18,b:-6,c:-8,colorize:true}},
 {name:'Propositions',col:9,row:19,w:7,h:9,tile:3,color:{h:24,s:24,b:-4,c:-8,colorize:true}},
 {name:'Contenus',col:17,row:19,w:7,h:9,tile:1,color:{h:262,s:18,b:-4,c:-8,colorize:true}},
 {name:'SEO',col:25,row:19,w:7,h:9,tile:4,color:{h:150,s:20,b:-4,c:-8,colorize:true}},
 {name:'Studio visuel',col:33,row:19,w:7,h:9,tile:6,color:{h:285,s:18,b:-6,c:-8,colorize:true}},
 {name:'Dév.',note:'à recruter',col:41,row:19,w:5,h:9,tile:7,color:{h:222,s:22,b:-24,c:-4,colorize:true}},
];
// Le mur du bas masque la dernière rangée de sol d'une pièce : seuls les passages de portes y restent ouverts.
function blockHiddenTiles(){
 for(const z of rooms){const r=z.row+z.h-1;for(let c=z.col;c<z.col+z.w;c++)if(!office.tileMap[r+1]||office.tileMap[r+1][c]===0)office.blockedTiles.add(c+','+r);}
 for(const tile of ['15,5','34,5','15,14','30,14'])office.blockedTiles.add(tile);
}
const seatsByAgent:Record<string,string>={'CEO IA':'seat-ceo','CMO IA':'seat-cmo','Content Writer IA':'seat-writer','QA et Brand Reviewer':'seat-qa','Recherche concurrentielle IA':'seat-research','Relation client IA':'seat-relation','Propositions IA':'seat-propositions','Contenus IA':'seat-contenus','Studio visuel IA':'seat-ux','SEO IA':'seat-seo'};
function layout(){
 const cols=47,rows=29,tiles:number[]=[],tileColors:any[]=[],furniture:any[]=[];
 const wallColor={h:215,s:10,b:-14,c:0,colorize:true};
 const doors=new Set(['15,4','15,5','34,4','34,5','22,9','23,9','15,13','15,14','30,13','30,14','4,18','5,18','12,18','13,18','20,18','21,18','28,18','29,18','36,18','37,18','43,18','44,18']);
 const inside=(c:number,r:number)=>doors.has(c+','+r)||rooms.some(z=>c>=z.col&&c<z.col+z.w&&r>=z.row&&r<z.row+z.h);
 for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){
  const room=rooms.find(z=>c>=z.col&&c<z.col+z.w&&r>=z.row&&r<z.row+z.h);
  if(room){tiles.push(room.tile);tileColors.push(room.color);}
  else if(doors.has(c+','+r)){tiles.push(1);tileColors.push({h:30,s:8,b:-12,c:-8,colorize:true});}
  else if([-1,0,1].some(y=>[-1,0,1].some(x=>inside(c+x,r+y)))){tiles.push(0);tileColors.push(wallColor);}
  else{tiles.push(255);tileColors.push(null);}
 }
 const put=(type:string,col:number,row:number,uid=type+'-'+furniture.length)=>furniture.push({uid,type,col,row});
 const desk=(col:number,row:number,seat:string)=>{put('DESK_FRONT',col,row);put('PC_BACK',col+1,row-1);put('WOODEN_CHAIR_BACK',col+1,row+1,seat);};
 // Direction : bibliothèque et coin salon.
 put('DOUBLE_BOOKSHELF',2,1);put('LARGE_PAINTING',6,1);put('CLOCK',10,1);put('BOOKSHELF',12,1);desk(7,4,'seat-ceo');put('COFFEE_TABLE',2,5);put('SOFA_FRONT',2,7);put('LARGE_PLANT',12,5);put('PLANT',1,3);
 // Cadrage : tableau, table de réunion et poste.
 put('WHITEBOARD',20,1);put('SMALL_PAINTING',25,1);put('BOOKSHELF',32,1);put('TABLE_FRONT',19,3);put('WOODEN_CHAIR_SIDE',18,4);put('WOODEN_CHAIR_SIDE',22,4);desk(28,4,'seat-cmo');put('PLANT_2',25,2);put('BIN',16,2);
 // Salle de pause : canapés, tables basses, café.
 put('LARGE_PAINTING',37,1);put('HANGING_PLANT',41,1);put('SOFA_FRONT',36,3,'pause-a');put('COFFEE_TABLE',36,4);put('COFFEE',37,4);put('SOFA_FRONT',40,3,'pause-b');put('COFFEE_TABLE',40,4);put('COFFEE',40,4);put('CUSHIONED_BENCH',38,7,'pause-c');put('PLANT',44,5);put('PLANT_2',35,6);
 // Recherche : les rayonnages.
 put('DOUBLE_BOOKSHELF',1,10);put('BOOKSHELF',3,10);put('DOUBLE_BOOKSHELF',5,10);put('PLANT',9,11);desk(5,13,'seat-research');put('SMALL_TABLE_FRONT',9,13);put('COFFEE',9,13);put('CACTUS',1,15);
 // Rédaction : lecture et plantes.
 put('BOOKSHELF',16,10);put('SMALL_PAINTING_2',18,10);put('HANGING_PLANT',26,10);put('BOOKSHELF',28,10);desk(20,13,'seat-writer');put('SOFA_SIDE',16,15);put('LARGE_PLANT',25,14);put('PLANT_2',28,16);
 // Qualité : poste de contrôle.
 put('WHITEBOARD',33,10);put('CLOCK',41,10);desk(37,13,'seat-qa');put('SMALL_TABLE_FRONT',32,13);put('PLANT',44,12);put('BIN',44,16);
 // Métiers : une pièce et un poste par agent.
 put('BOOKSHELF',1,19);put('PLANT',7,21);desk(2,22,'seat-relation');put('PLANT_2',1,25);
 put('BOOKSHELF',9,19);put('PLANT',15,21);desk(10,22,'seat-propositions');put('CACTUS',9,25);
 put('LARGE_PAINTING',17,19);put('PLANT_2',23,21);desk(18,22,'seat-contenus');put('POT',23,26);
 put('BOOKSHELF',25,19);put('PLANT',31,21);desk(26,22,'seat-seo');put('CACTUS',25,25);
 put('LARGE_PAINTING',33,19);desk(34,22,'seat-ux');put('PLANT_2',39,21);put('POT',33,25);
 put('BOOKSHELF',41,19);desk(41,22,'seat-dev');put('PLANT',45,20);put('POT',45,26);
 return {version:1,cols,rows,tiles,tileColors,furniture} as any;
}
function shortName(a:any,m:any){return (window as any).atelier?.displayName(a)||a.name;}
// Le rôle d'abord, le prénom en petit dessous : on sait qui fait quoi sans rien retenir.
function setPinLabel(pin:HTMLElement,a:any,m:any){const label=pin.querySelector('span')!,role=(window as any).atelier?.displayRole?.(a),name=shortName(a,m);if(label.dataset.key===role+'|'+name)return;label.dataset.key=role+'|'+name;if(role)label.replaceChildren(element('b',role),element('small',name));else label.replaceChildren(element('b',name));}
function visibleRequest(m:any){return m?.requests?.filter((r:any)=>(document.querySelector('#include-tests') as HTMLInputElement).checked||!r.technical)||[];}
function memberFor(id:string){return latest?.office?.members.find((m:any)=>m.agent_id===id);}
// Cycle de repos, purement décoratif : poste, quelques pas dans sa pièce, salle de pause. Travail, relais et demandes passent avant.
const restPlan=new Map<number,{stage:'seat'|'room'|'pause',until:number,moves:number,target?:string}>();
const between=(low:number,high:number)=>low+Math.random()*(high-low);
function sit(ch:any,seat:any){ch.state=CharacterState.TYPE;ch.dir=seat.facingDir;ch.frame=0;ch.seatTimer=1e6;}
function stand(ch:any){if(ch.state===CharacterState.TYPE){ch.state=CharacterState.IDLE;ch.frame=0;}ch.wanderTimer=99999;}
function walkTo(ch:any,col:number,row:number){
 const key=col+','+row,own=office.blockedTiles.delete(key),path=findPath(ch.tileCol,ch.tileRow,col,row,office.tileMap,office.blockedTiles);
 if(own)office.blockedTiles.add(key);
 if(!path.length)return false;
 stand(ch);ch.path=path;ch.moveProgress=0;ch.state=CharacterState.WALK;ch.frame=0;ch.frameTimer=0;return true;
}
const at=(ch:any,seat:any)=>ch.tileCol===seat.seatCol&&ch.tileRow===seat.seatRow;
function freePauseSeat(){const taken=new Set([...restPlan.values()].map(p=>p.target));return [...office.seats.keys()].filter((id:string)=>id.startsWith('pause')&&!taken.has(id)).sort(()=>Math.random()-.5)[0];}
// L'état du bureau survit au changement de page, le temps de l'onglet.
const SAVE_KEY='atelier.office.v2';
function readSaved(){try{const v=JSON.parse(sessionStorage.getItem(SAVE_KEY)||'null');return v&&Date.now()-v.at<3600000?v:null;}catch{return null;}}
const saved=readSaved();
function saveOffice(){
 if(!initialized)return;
 const agents:any={};
 for(const [aid,n] of identities){const ch=office.characters.get(n);if(!ch)continue;const plan=restPlan.get(n);
  agents[aid]={col:ch.tileCol,row:ch.tileRow,dir:ch.dir,sitting:ch.state===CharacterState.TYPE,plan:plan&&{stage:plan.stage,left:plan.until-performance.now(),moves:plan.moves,target:plan.target}};}
 try{sessionStorage.setItem(SAVE_KEY,JSON.stringify({at:Date.now(),agents}));}catch{}
}
function restore(aid:string,id:number){
 const was=saved?.agents?.[aid],ch=office.characters.get(id);if(!was||!ch)return;
 const key=was.col+','+was.row,seatTile=[...office.seats.values()].some((v:any)=>v.seatCol===was.col&&v.seatRow===was.row);
 if(office.tileMap[was.row]?.[was.col]===undefined||office.tileMap[was.row][was.col]===0||(office.blockedTiles.has(key)&&!seatTile))return;
 ch.tileCol=was.col;ch.tileRow=was.row;ch.x=was.col*16+8;ch.y=was.row*16+8;ch.dir=was.dir;ch.path=[];ch.frame=0;ch.wanderTimer=99999;
 if(was.sitting){ch.state=CharacterState.TYPE;ch.seatTimer=1e6;}else ch.state=CharacterState.IDLE;
 if(was.plan)restPlan.set(id,{stage:was.plan.stage,until:performance.now()+was.plan.left,moves:was.plan.moves,target:was.plan.target});
}
function atRest(ch:any){
 const own=office.seats.get(ch.seatId);if(!own)return;
 if(ch.isActive){restPlan.delete(ch.id);if(ch.state===CharacterState.TYPE&&!at(ch,own))ch.state=CharacterState.IDLE;return;}
 if(motions.has(ch.id)||!online||motionPaused)return;
 if(ch.state===CharacterState.TYPE)ch.seatTimer=1e6;
 if(ch.state===CharacterState.WALK)return;
 ch.wanderTimer=99999;
 const now=performance.now(),aid=[...identities].find(([,v])=>v===ch.id)?.[0],stay=!!replay||visibleRequest(memberFor(aid||'')).length>0;
 let plan=restPlan.get(ch.id);if(!plan){plan={stage:'seat',until:now+between(30000,90000),moves:0};restPlan.set(ch.id,plan);}
 if(stay&&plan.stage!=='seat')plan={stage:'seat',until:now+between(30000,90000),moves:0},restPlan.set(ch.id,plan);
 if(plan.stage==='seat'){
  if(!at(ch,own)){if(!walkTo(ch,own.seatCol,own.seatRow))sit(ch,own);return;}
  if(ch.state!==CharacterState.TYPE)sit(ch,own);
  if(!stay&&now>plan.until){plan.stage='room';plan.moves=2+Math.floor(Math.random()*2);plan.until=0;}
  return;
 }
 if(plan.stage==='room'){
  if(now<plan.until)return;
  if(plan.moves>0){
   const room=rooms.find(z=>own.seatCol>=z.col&&own.seatCol<z.col+z.w&&own.seatRow>=z.row&&own.seatRow<z.row+z.h)!;
   for(let tries=0;tries<12;tries++){const c=room.col+Math.floor(Math.random()*room.w),r=room.row+Math.floor(Math.random()*room.h);if(!office.blockedTiles.has(c+','+r)&&walkTo(ch,c,r))break;}
   plan.moves--;plan.until=now+between(3000,8000);return;
  }
  plan.target=freePauseSeat();plan.stage=plan.target?'pause':'seat';plan.until=now+between(30000,90000);return;
 }
 const seat=office.seats.get(plan.target);if(!seat){restPlan.delete(ch.id);return;}
 if(!at(ch,seat)){if(!walkTo(ch,seat.seatCol,seat.seatRow))restPlan.delete(ch.id);else plan.until=0;return;}
 if(ch.state!==CharacterState.TYPE){sit(ch,seat);plan.until=now+between(60000,120000);}
 if(now>plan.until){restPlan.set(ch.id,{stage:'seat',until:now+between(30000,90000),moves:0});}
}
function moveTo(id:number,col:number,row:number,label:string,duration=14000){
 const ch=office.characters.get(id);if(!ch)return;const path=findPath(ch.tileCol,ch.tileRow,col,row,office.tileMap,office.blockedTiles);if(!path.length)return;
 office.setAgentActive(id,false);ch.path=path;ch.moveProgress=0;ch.state=CharacterState.WALK;ch.frame=0;ch.frameTimer=0;motions.set(id,{until:performance.now()+duration,label});
}
function relay(event:any){const from=identities.get(event.from_agent_id),to=identities.get(event.agent_id);if(!from||!to)return;const a=office.characters.get(from),b=office.characters.get(to);if(!a||!b||a.isActive)return;
 const targets=[{col:b.tileCol-1,row:b.tileRow},{col:b.tileCol+1,row:b.tileRow},{col:b.tileCol,row:b.tileRow+1}];for(const target of targets){if(findPath(a.tileCol,a.tileRow,target.col,target.row,office.tileMap,office.blockedTiles).length){moveTo(from,target.col,target.row,'Relais · '+event.identifier);break;}}
}
function reconcile(snapshot:any,isOnline:boolean,fresh=false){latest=snapshot;online=isOnline;if(isOnline&&fresh){lastReceived=performance.now();ageExpired=false;}if(!initialized||!snapshot)return;
 const liveIds=new Set(snapshot.agents.filter((a:any)=>a.status!=='terminated').map((a:any)=>a.id));
 for(const [id,n] of identities){if(!liveIds.has(id)){office.removeAgent(n);pins.get(n)?.remove();pins.delete(n);identities.delete(id);lastStates.delete(id);}}
 for(const a of snapshot.agents){if(a.status==='terminated')continue;let id=identities.get(a.id);if(!id){id=nextId++;identities.set(a.id,id);office.addAgent(id,(id-1)%6,0,seatsByAgent[a.name]||'seat-ux',true);restore(a.id,id);office.setAgentActive(id,false);const ch=office.characters.get(id)!;ch.state=CharacterState.IDLE;ch.dir=Direction.DOWN;ch.wanderTimer=2+id;
 const pin=element('button') as HTMLButtonElement;pin.className='office-pin';pin.append(element('span'));pin.onclick=()=>{focus=a.id;showAgent(a.id)};$('#office-pins').append(pin);pins.set(id,pin);}
 const m=memberFor(a.id),waiting=visibleRequest(m),key=JSON.stringify([online,m?.running,m?.queued,waiting,a.status]);const ch=office.characters.get(id)!;
 if(!replay&&lastStates.get(a.id)!==key){lastStates.set(a.id,key);motions.delete(id);office.setAgentActive(id,online&&!!m?.running);office.clearPermissionBubble(id);ch.bubbleType=null;
 if(online&&waiting.length&&!m?.running)office.showPermissionBubble(id);atRest(ch);}
 const pin=pins.get(id)!;const live=online&&m?.running;pin.className='office-pin'+(live?' running':'')+(online&&waiting.length?' waiting':'');setPinLabel(pin,a,m);pin.setAttribute('aria-label',a.name+' · '+(!online?'État non actualisé':live?'En mission':m?.queued?'En file':waiting.length?'Attend votre réponse':'Au repos'));pin.title=a.name;
 }
 const events=snapshot.office?.events||[];
 if(lastEventIds&&online&&!replay){for(const e of events)if(!lastEventIds.has(e.id)&&e.kind==='handoff'&&Date.now()-Date.parse(e.at)<120000)pendingRelays.push(e)}
 lastEventIds=new Set(events.map((e:any)=>e.id));if(!online){motions.clear();pendingRelays=[];stopReplay(false);}
 renderOverview();renderEvents();if(focus)showAgent(focus,false);
}
function renderOverview(){if(!latest)return;const members=latest.office?.members||[];const work=members.filter((m:any)=>m.running).length;const requests=members.reduce((n:number,m:any)=>n+visibleRequest(m).length,0);
 $('#office-live').textContent=replay?'Relecture · '+replay.name+' · aucun lancement':!online?'Hors connexion · mouvements arrêtés':latest.maintenance?'Maintenance · consultation disponible':work?work+' agent(s) en mission réelle':'En direct · équipe au repos';
 $('#office-summary').textContent=!online?'Dernier état connu. Le bureau attend la reconnexion.':work?work+' agent(s) au travail · '+requests+' demande(s) pour vous.':requests?requests+' demande(s) attendent votre avis.':'Aucune exécution en cours. L’équipe est disponible pour une mission.';
 const overview=$('#assistant-overview');if(overview){overview.replaceChildren();for(const m of members)for(const r of visibleRequest(m)){const b=element('button',r.identifier+' · '+(r.kind==='question'?'Répondre aux questions':'Donner mon avis'),'secondary');b.onclick=()=>select(r.id);overview.append(b)}}
}
function showAgent(id:string,scroll=true){if(!latest)return;const a=latest.agents.find((a:any)=>a.id===id);if(!a)return;window.dispatchEvent(new CustomEvent('atelier:agent',{detail:{id,scroll}}));for(const [aid,n] of identities)pins.get(n)?.classList.toggle('selected',aid===id);return;const m=memberFor(id),box=$('#office-agent-detail');box.classList.remove('hidden');box.replaceChildren();const close=element('button','×','focus-close');close.setAttribute('aria-label','Fermer la fiche agent');close.onclick=()=>{focus=null;box.classList.add('hidden')};box.append(close,element('h3',shortName(a,m)),element('p',a.title||a.name||a.role||''));
 box.append(element('p',!online?'État non actualisé.':m?.running?'Exécution réelle en cours.':m?.queued?'Une exécution est en file.':visibleRequest(m).length?'Une décision ou une précision vous attend.':'Au repos. Ses déplacements dans le bureau sont une illustration de sa disponibilité.'));
 for(const entry of [...(m?.missions||[]),...visibleRequest(m)]){const b=element('button',entry.identifier+' · '+entry.title);b.onclick=()=>select(entry.id);box.append(b)}
 if(!(m?.missions?.length||visibleRequest(m).length)){const seen=new Set();const history=[...(latest.office?.events||[])].reverse().filter((e:any)=>e.agent_id===id&&(!e.technical||(document.querySelector('#include-tests') as HTMLInputElement).checked));for(const e of history){if(seen.has(e.id.split(':')[0]))continue;seen.add(e.id.split(':')[0]);const b=element('button','Dernière mission · '+e.identifier);b.onclick=()=>select(e.id.split(':')[0]);box.append(b);break;}}
 if(scroll&&innerWidth<761)box.scrollIntoView({behavior:'smooth',block:'nearest'});
}
function renderEvents(){const rows=(latest?.office?.events||[]).filter((e:any)=>e.kind==='handoff'&&(!e.technical||(document.querySelector('#include-tests') as HTMLInputElement).checked)).slice(-5).reverse();const host=$('#office-events');const key=JSON.stringify(rows);if(host.dataset.key===key)return;host.dataset.key=key;host.replaceChildren();if(!rows.length)host.append(element('p','Les passages de relais apparaîtront après les premières étapes exécutées.','empty'));for(const e of rows){const b=element('button',e.identifier+' · '+(labels[e.from_role]||e.from_role)+' → '+(labels[e.stage]||e.stage),'office-event');b.append(element('small',new Intl.DateTimeFormat('fr-FR',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Paris'}).format(new Date(e.at))+' · '+e.title));b.onclick=()=>select(e.id.split(':')[0]);host.append(b)}}
function replayMission(id:string){if(!online)return;restPlan.clear();const events=(latest?.office?.events||[]).filter((e:any)=>e.id.split(':')[0]===id);if(!events.length)return;motions.clear();pendingRelays=[];for(const n of identities.values()){office.setAgentActive(n,false);const ch=office.characters.get(n)!;ch.bubbleType=null;atRest(ch)}replay={events,index:0,nextAt:performance.now(),name:events[0].identifier};$('#replay-banner').classList.remove('hidden');$('#replay-label').textContent='RELECTURE · '+replay.name+' · événements enregistrés';renderOverview();$('.pixel-room').scrollIntoView({block:'center',behavior:'smooth'});}
function stopReplay(reset=true){replay=null;$('#replay-banner').classList.add('hidden');motions.clear();lastStates.clear();if(reset&&latest)reconcile(latest,online)}
function tickReplay(now:number){if(!replay||now<replay.nextAt)return;if(replay.index>=replay.events.length){stopReplay();return}const e=replay.events[replay.index++],id=identities.get(e.agent_id);if(id){if(e.kind==='start')office.setAgentActive(id,true);if(e.kind==='complete'||e.kind==='failure'){office.setAgentActive(id,false);atRest(office.characters.get(id));}if(e.kind==='handoff')relay(e);}
 $('#replay-label').textContent='RELECTURE · '+e.identifier+' · '+(e.kind==='start'?'Début':e.kind==='handoff'?'Relais':e.kind==='failure'?'Arrêt':'Fin')+' · '+(labels[e.stage]||e.stage)+' · '+new Date(e.at).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'});replay.nextAt=now+(e.kind==='handoff'?6000:4500);}
function frame(time:number){raf=requestAnimationFrame(frame);if(document.hidden)return;const dt=Math.min(.05,lastFrame?(time-lastFrame)/1000:0);if(time-lastFrame<32)return;lastFrame=time;if(time-lastSaved>1000){lastSaved=time;saveOffice();}
 if(online&&time-lastReceived>20000){ageExpired=true;reconcile(latest,false);}
 if(online)tickReplay(time);
 if(online&&!motionPaused){if(pendingRelays.length)relay(pendingRelays.shift());
 for(const [n,motion] of motions){const ch=office.characters.get(n)!;if(time>motion.until){motions.delete(n);if(!replay){const aid=[...identities].find(([,v])=>v===n)?.[0];office.setAgentActive(n,!!memberFor(aid||'')?.running)}}else if(ch.state!==CharacterState.WALK){ch.state=CharacterState.IDLE;ch.wanderTimer=99999;}}
 // Only running agents may type or leave their seat.
 for(const n of identities.values())atRest(office.characters.get(n)!);
 office.update(dt);
 for(const ch of office.characters.values())atRest(ch);
 }
 draw(time);
}
function draw(time:number){const canvas=$('#office-canvas') as HTMLCanvasElement;const stage=$('#office-stage');const rect=stage.getBoundingClientRect(),dpr=2;const width=Math.round(rect.width*dpr),height=Math.round(rect.height*dpr);if(width<1||height<1)return;if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
 const zoom=Math.max(1,Math.floor(Math.min(width/(office.layout.cols*16),height/(office.layout.rows*16))));const chars=office.getCharacters().map(ch=>ch.state===CharacterState.TYPE?(ch.isActive&&online&&!motionPaused?ch:{...ch,frame:0}):!online||motionPaused?{...ch,state:CharacterState.IDLE,frame:0}:ch);const {offsetX,offsetY}=renderFrame(canvas.getContext('2d')!,width,height,office.tileMap,office.furniture,chars,zoom,0,0,undefined,undefined,office.layout.tileColors,office.layout.cols,office.layout.rows);
 for(const [i,z] of rooms.entries()){let tag=document.querySelector('[data-room="'+i+'"]') as HTMLElement;if(!tag){tag=element('span',z.name,'room-tag'+(z.note?' is-empty':''));tag.dataset.room=String(i);if(z.note)tag.append(element('small',z.note));$('#office-pins').append(tag);}tag.style.left=((offsetX+(z.col+.25)*16*zoom)/dpr)+'px';tag.style.top=((offsetY+(z.row-.85)*16*zoom)/dpr)+'px';tag.style.maxWidth=(((z.w-.5)*16*zoom)/dpr)+'px';}
 for(const [aid,n] of identities){const ch=office.characters.get(n),pin=pins.get(n);if(!ch||!pin)continue;pin.classList.toggle('is-asleep',restPlan.get(n)?.stage==='pause'&&ch.state===CharacterState.TYPE&&!ch.isActive);pin.style.left=((offsetX+ch.x*zoom)/dpr)+'px';pin.style.top=((offsetY+(ch.y-15)*zoom)/dpr)+'px';pin.style.height=Math.max(28,30*zoom/dpr)+'px';pin.style.width=Math.max(26,20*zoom/dpr)+'px';const m=memberFor(aid),requests=visibleRequest(m);if(replay){pin.classList.toggle('running',ch.isActive);pin.classList.remove('waiting');const agent=latest.agents.find((a:any)=>a.id===aid);pin.setAttribute('aria-label',agent.name+' · Relecture du parcours');}let text='';if(online&&!replay)text=motions.get(n)?.label||(m?.running?'En mission':m?.queued?'En file':requests.length?(requests[0].kind==='question'?'Une précision ?':'Votre avis ?'):'');let bubble=pin.querySelector('i');if(text){if(!bubble){bubble=element('i');pin.append(bubble)}bubble.textContent=text}else bubble?.remove();}
}
addEventListener('pagehide',saveOffice);
async function init(){try{if(saved)$('#office-loading').classList.add('hidden');await assets();office=new OfficeState(layout());blockHiddenTiles();initialized=true;$('#office-loading').classList.add('hidden');if(latest)reconcile(latest,online);raf=requestAnimationFrame(frame);}catch(error){$('#office-loading').textContent='Le décor n’a pas pu être chargé. Les missions restent disponibles. Rechargez la page.';console.error('Pixel Agents initialization failed',error)}}
window.addEventListener('atelier:snapshot',((e:CustomEvent)=>reconcile(e.detail.snapshot,e.detail.online,true)) as EventListener);
$('#include-tests').addEventListener('change',()=>{lastStates.clear();if(latest)reconcile(latest,online)});
$('#motion-toggle').onclick=()=>{motionPaused=!motionPaused;updateMotion()};function updateMotion(){const b=$('#motion-toggle');b.textContent=motionPaused?'Reprendre les mouvements':'Suspendre les mouvements';b.setAttribute('aria-pressed',String(motionPaused));document.body.classList.toggle('motion-paused',motionPaused)}updateMotion();
$('#room-fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('.pixel-room').requestFullscreen()}catch{$('#office-live').textContent='Agrandissez le panneau du navigateur pour voir le bureau en grand.'}};
$('#replay-stop').onclick=()=>stopReplay();
function setBubble(agentId:string,text:string){const id=identities.get(agentId);const pin=id?pins.get(id):null;if(!pin)return;let bubble=pin.querySelector('em');if(!text){bubble?.remove();return;}if(!bubble){bubble=document.createElement('em');bubble.className='office-bubble';pin.prepend(bubble);}bubble.textContent=text;}
(window as any).atelierOffice={setBubble,replay:replayMission,showAgent:(id:string)=>{focus=id;showAgent(id)},clearFocus:()=>{focus=null}};init();
