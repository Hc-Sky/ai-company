/**
 * Isolated Pixel Agents scene for the interactive design prototype.
 * All stages and activity labels are illustrative. No mission API is called.
 * The production adapter in office.ts is deliberately not imported here.
 */
import {OfficeState} from '../../vendor/pixel-agents/webview-ui/src/office/engine/officeState';
import {renderFrame} from '../../vendor/pixel-agents/webview-ui/src/office/engine/renderer';
import {setCharacterTemplates} from '../../vendor/pixel-agents/webview-ui/src/office/sprites/spriteData';
import {setFloorSprites} from '../../vendor/pixel-agents/webview-ui/src/office/floorTiles';
import {setWallSprites} from '../../vendor/pixel-agents/webview-ui/src/office/wallTiles';
import {buildDynamicCatalog} from '../../vendor/pixel-agents/webview-ui/src/office/layout/furnitureCatalog';
import {findPath} from '../../vendor/pixel-agents/webview-ui/src/office/layout/tileMap';
import {CharacterState, Direction, TILE_SIZE} from '../../vendor/pixel-agents/webview-ui/src/office/types';
import type {Character, OfficeLayout, SpriteData} from '../../vendor/pixel-agents/webview-ui/src/office/types';

type Stage = 'brief' | 'analysis' | 'structure' | 'review' | 'ready';
type AgentId = 'alex' | 'lea' | 'noe' | 'iris' | 'sam' | 'milo';
type Point = {col:number; row:number};
const agents: Array<{id:AgentId; name:string; role:string}> = [
  {id:'alex', name:'Alex', role:'Coordination'},
  {id:'lea', name:'Léa', role:'Stratégie'},
  {id:'noe', name:'Noé', role:'Recherche'},
  {id:'iris', name:'Iris', role:'Contenus'},
  {id:'sam', name:'Sam', role:'Qualité'},
  {id:'milo', name:'Milo', role:'Support'},
];
const stages: Record<Stage,{active:AgentId[]; label:[AgentId,string]; positions?:Partial<Record<AgentId,Point>>}> = {
  brief: {active:[], label:['alex','Cadrage'], positions:{alex:{col:11,row:9}, lea:{col:15,row:9}}},
  analysis: {active:['noe','lea'], label:['noe','Recherche']},
  structure: {active:['lea','iris'], label:['iris','Arborescence']},
  review: {active:['sam'], label:['sam','Relecture'], positions:{alex:{col:11,row:9}}},
  ready: {active:[], label:['alex','À votre avis'], positions:{alex:{col:11,row:9}, sam:{col:15,row:9}}},
};
const assetBase = '/atelier/pixel/';
const stageElement = document.querySelector<HTMLElement>('#studio-stage');
const canvas = document.querySelector<HTMLCanvasElement>('#studio-canvas');
const pinHost = document.querySelector<HTMLElement>('#studio-pins');
const loading = document.querySelector<HTMLElement>('#studio-loading');
const motionButton = document.querySelector<HTMLButtonElement>('#motion-toggle');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const pins = new Map<number,HTMLButtonElement>();
let office:OfficeState | undefined;
let currentStage:Stage = 'brief';
let paused = reducedMotion.matches;
let pauseChosen = false;
let lastFrame = 0;
let dirty = true;
let inViewport = true;
let selectedAgent:AgentId | null = null;

async function pixels(file:string) {
  const image = new Image();
  image.src = assetBase + file;
  await image.decode();
  const source = document.createElement('canvas');
  source.width = image.width;
  source.height = image.height;
  const context = source.getContext('2d')!;
  context.drawImage(image,0,0);
  return {width:image.width, height:image.height, data:context.getImageData(0,0,image.width,image.height).data};
}

function sprite(image:Awaited<ReturnType<typeof pixels>>, x:number, y:number, width:number, height:number):SpriteData {
  return Array.from({length:height},(_,row)=>Array.from({length:width},(_,col)=>{
    const index = ((y+row)*image.width+x+col)*4;
    const alpha = image.data[index+3];
    if(alpha < 2) return '';
    return '#' + Array.from(image.data.slice(index,index+(alpha===255 ? 3 : 4)))
      .map(value=>value.toString(16).padStart(2,'0')).join('');
  }));
}

async function loadAssets() {
  const response = await fetch(assetBase+'catalog.json');
  if(!response.ok) throw new Error('Pixel catalogue unavailable');
  const catalog = await response.json();
  const furniture:Record<string,SpriteData> = {};
  await Promise.all(catalog.map(async (entry:{id:string; file:string})=>{
    const image = await pixels(entry.file);
    furniture[entry.id] = sprite(image,0,0,image.width,image.height);
  }));
  buildDynamicCatalog({catalog,sprites:furniture});
  const characters = await Promise.all(agents.map(async (_,index)=>{
    const image = await pixels('characters/char_'+index+'.png');
    const frames:Record<string,SpriteData[]> = {};
    ['down','up','right'].forEach((direction,row)=>{
      frames[direction] = Array.from({length:7},(_,frame)=>sprite(image,frame*16,row*32,16,32));
    });
    return frames;
  }));
  setCharacterTemplates(characters as Parameters<typeof setCharacterTemplates>[0]);
  setFloorSprites(await Promise.all(Array.from({length:9},async (_,index)=>{
    const image = await pixels('floors/floor_'+index+'.png');
    return sprite(image,0,0,16,16);
  })));
  const wall = await pixels('walls/wall_0.png');
  setWallSprites([Array.from({length:16},(_,index)=>sprite(wall,(index%4)*16,Math.floor(index/4)*32,16,32))]);
}

function createLayout():OfficeLayout {
  const cols = 28, rows = 18;
  const tiles:OfficeLayout['tiles'] = [];
  const tileColors:NonNullable<OfficeLayout['tileColors']> = [];
  const furniture:OfficeLayout['furniture'] = [];
  for(let row=0; row<rows; row++) for(let col=0; col<cols; col++) {
    const wall = row===0 || col===0 || col===cols-1;
    tiles.push(wall ? 0 : 1);
    tileColors.push(wall ? {h:155,s:17,b:-5,c:0,colorize:true} : {h:36,s:28,b:15,c:-12,colorize:true});
  }
  const put = (type:string,col:number,row:number,uid=type+'-'+furniture.length)=>furniture.push({uid,type,col,row});
  agents.forEach((_,index)=>{
    const col = 4+(index%3)*8, row = 5+Math.floor(index/3)*6;
    put('DESK_FRONT',col,row);
    put('PC_BACK',col+1,row-1);
    put('WOODEN_CHAIR_BACK',col+1,row+1,'demo-seat-'+index);
  });
  put('DOUBLE_BOOKSHELF',2,1);
  put('BOOKSHELF',23,1);
  put('WHITEBOARD',12,1);
  put('LARGE_PAINTING',7,1);
  put('CLOCK',20,1);
  put('COFFEE',22,2);
  put('CACTUS',18,2);
  put('PLANT',2,7);
  put('PLANT_2',25,7);
  put('LARGE_PLANT',1,14);
  put('LARGE_PLANT',25,14);
  put('COFFEE_TABLE',12,15);
  return {version:1,cols,rows,tiles,tileColors,furniture};
}

function setPosition(character:Character, point:Point) {
  character.tileCol = point.col;
  character.tileRow = point.row;
  character.x = point.col*TILE_SIZE + TILE_SIZE/2;
  character.y = point.row*TILE_SIZE + TILE_SIZE/2;
  character.path = [];
  character.moveProgress = 0;
  character.frame = 0;
  character.frameTimer = 0;
}

function applyStage(initial=false) {
  if(!office) return;
  const scene = stages[currentStage];
  agents.forEach((agent,index)=>{
    const id = index+1;
    const character = office!.characters.get(id)!;
    const seat = office!.seats.get(character.seatId!)!;
    const active = scene.active.includes(agent.id);
    const point = scene.positions?.[agent.id] || {col:seat.seatCol,row:seat.seatRow};
    office!.setAgentActive(id,active);
    character.bubbleType = null;
    character.wanderTimer = Number.MAX_SAFE_INTEGER;
    character.state = CharacterState.IDLE;
    character.dir = Direction.DOWN;
    if(initial || paused) {
      setPosition(character,point);
      character.state = active ? CharacterState.TYPE : CharacterState.IDLE;
      if(active) character.dir = seat.facingDir;
    } else {
      // Only scenario changes create movement. Idle wandering is suppressed.
      const blocked = new Set(office!.blockedTiles);
      blocked.delete(character.tileCol+','+character.tileRow);
      blocked.delete(point.col+','+point.row);
      const path = findPath(character.tileCol,character.tileRow,point.col,point.row,office!.tileMap,blocked);
      character.path = path;
      character.moveProgress = 0;
      character.frame = 0;
      character.frameTimer = 0;
      if(path.length) character.state = CharacterState.WALK;
      else {
        setPosition(character,point);
        character.state = active ? CharacterState.TYPE : CharacterState.IDLE;
        if(active) character.dir = seat.facingDir;
      }
    }
    const pin = pins.get(id)!;
    const label = scene.label[0]===agent.id ? scene.label[1] : '';
    pin.classList.toggle('is-active',active);
    pin.setAttribute('aria-label',`${agent.name} · ${agent.role} · Démonstration${label ? ' : '+label : ''}`);
    const activity = pin.querySelector<HTMLElement>('.studio-pin-activity')!;
    activity.textContent = label;
    activity.hidden = !label;
  });
  dirty = true;
}

function selectAgent(id:AgentId) {
  selectedAgent = id;
  agents.forEach((agent,index)=>{
    const pin = pins.get(index+1)!;
    pin.classList.toggle('is-selected',agent.id===id);
    pin.setAttribute('aria-pressed',String(agent.id===id));
  });
  window.dispatchEvent(new CustomEvent('conception:agent',{detail:{id}}));
}

function addAgents() {
  agents.forEach((agent,index)=>{
    const id = index+1;
    office!.addAgent(id,index,0,'demo-seat-'+index,true);
    const pin = document.createElement('button');
    pin.type = 'button';
    pin.className = 'studio-pin';
    pin.dataset.agent = agent.id;
    pin.style.position = 'absolute';
    pin.style.transform = 'translate(-50%, -50%)';
    pin.setAttribute('aria-pressed',String(selectedAgent===agent.id));
    const name = document.createElement('span');
    name.className = 'studio-pin-name';
    name.textContent = agent.name;
    const activity = document.createElement('small');
    activity.className = 'studio-pin-activity';
    pin.append(name,activity);
    pin.addEventListener('click',()=>selectAgent(agent.id));
    pinHost!.append(pin);
    pins.set(id,pin);
  });
}

function freezeUnassignedMotion() {
  for(const character of office!.characters.values()) {
    character.wanderTimer = Number.MAX_SAFE_INTEGER;
    if(!character.isActive && character.state===CharacterState.TYPE) {
      character.state = CharacterState.IDLE;
      character.frame = 0;
      character.dir = Direction.DOWN;
    }
  }
}

function draw() {
  if(!office || !canvas || !stageElement) return;
  const rect = stageElement.getBoundingClientRect();
  const dpr = Math.min(devicePixelRatio||1,2);
  const width = Math.round(rect.width*dpr), height = Math.round(rect.height*dpr);
  if(width<1 || height<1) return;
  if(canvas.width!==width || canvas.height!==height) {
    canvas.width = width;
    canvas.height = height;
  }
  const zoom = Math.min(width/(office.layout.cols*TILE_SIZE),height/(office.layout.rows*TILE_SIZE));
  const characters = office.getCharacters().map(character=>paused ? {...character,frame:0} : character);
  const {offsetX,offsetY} = renderFrame(canvas.getContext('2d')!,width,height,
    office.tileMap,office.furniture,characters,zoom,0,0,undefined,undefined,
    office.layout.tileColors,office.layout.cols,office.layout.rows);
  for(const [id,pin] of pins) {
    const character = office.characters.get(id)!;
    pin.style.left = (offsetX+character.x*zoom)/dpr+'px';
    pin.style.top = (offsetY+(character.y-13)*zoom)/dpr+'px';
    pin.style.width = Math.max(30,20*zoom/dpr)+'px';
    pin.style.height = Math.max(34,28*zoom/dpr)+'px';
    const activity = pin.querySelector<HTMLElement>('.studio-pin-activity')!;
    activity.hidden = !activity.textContent || rect.width<500;
  }
}

function frame(time:number) {
  requestAnimationFrame(frame);
  if(document.hidden || !inViewport) {lastFrame=time; return;}
  if(time-lastFrame<33 && !dirty) return;
  const dt = Math.min(.05,lastFrame ? (time-lastFrame)/1000 : 0);
  lastFrame = time;
  if(!paused && office) {
    freezeUnassignedMotion();
    office.update(dt);
    freezeUnassignedMotion();
  }
  if(!paused || dirty) draw();
  dirty = false;
}

function updatePause() {
  if(motionButton) {
    motionButton.textContent = paused ? 'Animer le bureau' : 'Suspendre les mouvements';
    motionButton.setAttribute('aria-pressed',String(paused));
    motionButton.title = 'Animations du prototype, sans exécution réelle';
  }
  if(stageElement) stageElement.dataset.motion = paused ? 'paused' : 'playing';
  dirty = true;
}

async function init() {
  if(!stageElement || !canvas || !pinHost) return;
  canvas.setAttribute('aria-hidden','true');
  canvas.style.imageRendering = 'pixelated';
  if(motionButton) motionButton.addEventListener('click',()=>{
    pauseChosen = true;
    paused = !paused;
    updatePause();
  });
  reducedMotion.addEventListener('change',event=>{
    if(!pauseChosen) {paused=event.matches; updatePause();}
  });
  updatePause();
  new ResizeObserver(()=>{dirty=true;}).observe(stageElement);
  new IntersectionObserver(entries=>{inViewport=entries[0].isIntersecting;dirty=true;}).observe(stageElement);
  try {
    await loadAssets();
    office = new OfficeState(createLayout());
    addAgents();
    applyStage(true);
    if(loading) loading.hidden = true;
    stageElement.dataset.ready = 'true';
    requestAnimationFrame(frame);
  } catch(error) {
    if(loading) loading.textContent = 'Le bureau animé n’a pas pu être chargé. Le parcours reste disponible.';
    if(motionButton) motionButton.disabled = true;
    stageElement.dataset.ready = 'error';
    console.error('Conception Pixel scene unavailable',error);
  }
}

(window as unknown as {conceptionOffice:unknown}).conceptionOffice = {
  setStage(stage:Stage) {
    if(!Object.prototype.hasOwnProperty.call(stages,stage) || stage===currentStage) return;
    currentStage = stage;
    applyStage();
  },
};
void init();
