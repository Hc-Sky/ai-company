/* The library is a projection of authorised sources, never a separate memory store. */
(()=>{
  'use strict';
  const $=s=>document.querySelector(s),M=window.atelierLibraryModel;
  const params=new URLSearchParams(location.search),token=$('meta[name="atelier-token"]').content;
  function storedView(){try{return localStorage.getItem('atelier.library.view');}catch{return null;}}
  function rememberView(){try{localStorage.setItem('atelier.library.view',view);}catch{}}
  let data=null,context=params.get('context')||'la-belle-table',dossier=params.get('dossier')||null;
  let view=params.get('view')||storedView()||'list',filter='all',query='',sort='name',generation=0,selected=null,focus=null,uploadBusy=false;
  let graphDispose=()=>{},graphExpanded=false;const graphPositions=new Map();
  let kind='file',files=[],requests=new Map(),destination=null,createUncertain=false,readerGeneration=0;
  const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const date=value=>value?new Date(value).toLocaleDateString('fr-FR',{day:'numeric',month:'short',year:'numeric'}):'Date inconnue';
  function notice(text){$('#library-notice').hidden=!text;$('#library-notice').textContent=text;}
  async function api(path,options={}){
    const response=await fetch('/atelier/api'+path,{...options,credentials:'same-origin',headers:{'Content-Type':'application/json',...options.headers,'X-Atelier-Token':token}});
    let result;try{result=await response.json();}catch{throw Error('Réception non confirmée. Actualisez avant de reprendre cet envoi.');}
    if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Vérifiez les informations saisies.');return result;
  }
  function syncUrl(){const p=new URLSearchParams({context,view});if(dossier)p.set('dossier',dossier);history.replaceState(null,'','?'+p);}
  function label(d){return !d.active?'Écarté':M.statuses[d.status]||'À vérifier';}
  const shelfOf=d=>M.shelves.find(x=>x.id===d.origin);
  function icon(extension='MD',d=null){
    const name=['WEB','LIEN'].includes(extension)?'link':['CSV','JSON'].includes(extension)?'board':'doc';
    const box=node('span',undefined,'tile file-tile '+(d?shelfOf(d).color:'t-blue'));box.append(window.atelierIcon(name));return box;
  }
  function safeLink(anchor,url){try{const u=new URL(url);if(!['https:','http:'].includes(u.protocol))return false;anchor.href=u.href;return true;}catch{return false;}}
  async function load(){
    const version=++generation;notice('');
    try{
      const p=new URLSearchParams({context});if(dossier)p.set('dossier',dossier);
      const fresh=await api('/library?'+p);if(version!==generation)return;data=dossier?fresh:M.withoutTestDossiers(fresh);
      $('#library-context').replaceChildren(...data.contexts.map(c=>new Option(c.name,c.id)));$('#library-context').value=context;
      const current=data.dossiers.find(d=>d.id===dossier);$('#library-title').textContent=current?.title||'Bibliothèque';
            $('#back-mission').hidden=!dossier;if(dossier)$('#back-mission').href='/atelier/mission?dossier='+dossier;
      const folderSelect=$('#library-dossier');folderSelect.replaceChildren(new Option('Tous les dossiers',''),...data.dossiers.map(f=>new Option(f.title.length>44?f.title.slice(0,43)+'…':f.title,f.id)));folderSelect.value=dossier||'';
      render();syncUrl();
    }catch(e){if(version===generation){data=null;$('#library-content').replaceChildren(node('div','La bibliothèque n’a pas pu être chargée. Actualisez pour réessayer.','empty-state'));notice(e.message);}}
    finally{}
  }
  function changeDossier(id){if(uploadBusy)return;dossier=id;focus=null;query='';$('#library-search').value='';load();}
  function render(){
    graphDispose();graphDispose=()=>{};document.body.classList.remove('graph-expanded');
    if(!data)return;const docs=M.visible(data.documents,{query,filter,sort});
    for(const b of document.querySelectorAll('[data-view]')){const on=b.dataset.view===view;b.classList.toggle('active',on);b.setAttribute('aria-pressed',on);}
    for(const b of document.querySelectorAll('[data-filter]')){b.classList.toggle('active',b.dataset.filter===filter);b.querySelector('span').textContent=M.visible(data.documents,{filter:b.dataset.filter}).length;}
    $('#library-subtitle').textContent=docs.length+' document'+(docs.length!==1?'s':'')+' · '+data.context_name;
    $('#shelf-hint').textContent=M.shelves.find(x=>x.id===filter)?.hint||'';$('#view-hint').hidden=view!=='graph';$('#view-hint').textContent='Survolez un lien pour en comprendre la raison. Cliquez sur un document pour l’ouvrir.';
    const host=$('#library-content');host.className=view==='graph'?'graph-container':view==='list'?'list-container':'document-grid';host.replaceChildren();
    if(!docs.length){const empty=node('div',undefined,'empty-state');empty.append(node('span','⌕'),node('h2','Rien dans cette vue pour le moment.'),node('p','Essayez un autre filtre ou ajoutez le contexte qui manque.'));host.append(empty);return;}
    if(view==='graph')return renderGraph(host,docs);
    if(view==='list'){
      for(const shelf of M.shelves){
        const inShelf=docs.filter(d=>d.origin===shelf.id);if(!inShelf.length)continue;
        const block=node('section',undefined,'shelf');
        if(filter==='all'||filter==='pending'||filter==='excluded'){const title=node('h2',undefined,'shelf-title'),tile=node('span',undefined,'tile '+shelf.color);tile.append(window.atelierIcon(shelf.icon));title.append(tile,node('span',shelf.name),node('small',String(inShelf.length)));block.append(title);}
        const groups=new Map();for(const d of inShelf){const name=d.dossier_title||'Mémoire de l’activité';if(!groups.has(name))groups.set(name,[]);groups.get(name).push(d);}
        for(const [name,list] of groups){
          const section=node('section',undefined,'file-group');
          if(shelf.id!=='catalogue'){const summary=node('h3',undefined,'file-group-title');summary.append(node('span',name),node('small',String(list.length)));section.append(summary);}
          for(const d of list){const row=node('button',undefined,'file-row'+(!d.active?' is-excluded':''));row.title='Ouvrir '+d.name;const text=node('span',undefined,'file-text');text.append(node('strong',d.name));row.append(icon(d.extension,d),text,node('span',label(d),'file-status status '+(d.active?d.status:'excluded')),node('small',date(d.created),'file-date'));row.onclick=()=>openDocument(d);section.append(row);}
          block.append(section);
        }
        host.append(block);
      }
      return;
    }
    for(const d of docs){
      const card=node('button',undefined,'document-card'+(!d.active?' is-excluded':''));card.title='Ouvrir '+d.name;
      const paper=node('div',undefined,'paper-preview '+(d.extension==='CSV'?'paper-table':d.extension==='WEB'?'paper-web':''));const top=node('div',undefined,'paper-top');top.append(icon(d.extension,d),node('span',d.extension));paper.append(top);
      paper.append(node('strong',d.name),node('p',d.snippet||({'reference':'Image reçue · description à ajouter','link_pending':'Cette page sera consultée au cadrage','needs_transcription':'Texte à fournir pour lire ce document','rejected':'Ce format demande un nouvel export'}[d.status]||'Document reçu')));
      if(d.status==='reference')paper.append(node('span','▧','paper-media'));if(d.status==='needs_transcription')paper.append(node('span','Aa?','paper-media'));
      const footer=node('div',undefined,'card-caption');footer.append(node('strong',d.name),node('span',shelfOf(d).name+(d.dossier_title?' · '+d.dossier_title:''),'origin'),node('span',label(d),'status '+(d.active?d.status:'excluded')),node('small',date(d.created)));card.append(paper,footer);card.onclick=()=>openDocument(d);host.append(card);
    }
  }
  async function openDocument(doc){
    selected=doc;const version=++readerGeneration;$('#reader-title').textContent=doc.name;$('#reader-icon').replaceChildren(icon(doc.extension,doc));$('#reader-path').textContent=data.context_name+' / '+(doc.dossier_title||'Mémoire de l’activité');
    $('#reader-status').textContent=label(doc);$('#reader-body').replaceChildren(node('p','Ouverture du document…','reader-loading'));$('#reader-warning').hidden=true;$('#reader-save').disabled=true;$('#reader-meta').replaceChildren();$('#reader-relations').replaceChildren();
    $('#reader-source').hidden=!safeLink($('#reader-source'),doc.url);const dialog=$('#document-reader');if(!dialog.open)dialog.showModal();
    try{
      const p=new URLSearchParams({context,origin:doc.origin,id:doc.id});if(doc.dossier)p.set('dossier',doc.dossier);const result=await api('/library/document?'+p);
      if(version!==readerGeneration||!dialog.open)return;const text=result.text;
      $('#reader-warning').hidden=doc.status==='ready'&&!['PDF','DOCX'].includes(doc.extension);$('#reader-warning').textContent=doc.reason;
      const body=$('#reader-body');body.replaceChildren();
      if(!text){body.append(node('div',undefined,'unread-document'));body.firstChild.append(icon(doc.extension),node('h3',label(doc)),node('p',doc.reason));}
      else if(doc.extension==='CSV'){
        const csv=M.csv(text),wrap=node('div',undefined,'reader-table-wrap'),table=node('table');for(const [i,row] of csv.rows.entries()){const tr=node('tr');for(const value of row)tr.append(node(i===0?'th':'td',value));table.append(tr);}wrap.append(table);body.append(wrap);if(csv.truncated||csv.unclosedQuote)body.append(node('p',csv.truncated?'Aperçu limité aux 200 premières lignes.':'Guillemets non fermés dans cet export ; vérifiez sa structure.','subtle'));
      }else if(doc.extension==='JSON'){try{body.append(node('pre',JSON.stringify(JSON.parse(text),null,2),'json-preview'));}catch{body.append(node('pre',text,'json-preview'));}}
      else body.append(window.atelierDocuments.markdown(text));
      const meta=$('#reader-meta');meta.append(node('p',shelfOf(doc).name+' · '+date(doc.created)+' · '+text.length.toLocaleString('fr-FR')+' caractères'),node('p',doc.reason),node('code',doc.id+' · SHA-256 '+(doc.sha256||'non disponible')));
      const linked=data.relations.filter(e=>e.source===doc.key||e.target===doc.key);for(const e of linked)$('#reader-relations').append(node('p','↔ '+e.label));
      if(doc.origin==='dossier'){
        const contextResult=await api('/assistant/'+doc.dossier+'/context');if(version!==readerGeneration||!dialog.open)return;
        if(contextResult.editable){const toggle=node('button',doc.active?'Écarter de la préparation':'Réintégrer dans la préparation');toggle.onclick=async()=>{
          toggle.disabled=true;try{await api('/assistant/'+doc.dossier+'/context/'+doc.id,{method:'PATCH',body:JSON.stringify({revision:contextResult.revision,active:!doc.active})});dialog.close();await load();}catch(e){$('#reader-warning').hidden=false;$('#reader-warning').textContent=e.message;toggle.disabled=false;}};meta.append(toggle);}
      }
      $('#reader-save').disabled=!text;$('#reader-save').onclick=()=>{const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));const a=node('a');a.href=url;a.download=doc.name.replace(/[\\/]/g,'-')+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
    }catch(e){if(version===readerGeneration)$('#reader-body').replaceChildren(node('p',e.message,'reader-error'));}
  }

  function renderGraph(host,documents){
    const graph=M.graph(data,documents,focus),NS='http://www.w3.org/2000/svg';
    const svgNode=(tag,attrs={})=>{const n=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n;};
    const tools=node('div',undefined,'graph-tools');const title=node('div');title.append(node('strong',focus?'Autour de ce document':'Les liens de votre bibliothèque'),node('small','Provenance, dossiers et sources désignées · aucun lien déduit par l’IA'));const buttons=node('div');tools.append(title,buttons);host.append(tools);
    const canvas=node('div',undefined,'graph-canvas'),svg=svgNode('svg',{viewBox:'-600 -360 1200 720',role:'group','aria-label':'Graphe interactif des documents, dossiers et archives',tabindex:'0'}),layer=svgNode('g');svg.append(layer);canvas.append(svg);host.append(canvas);
    const nodes=graph.nodes.map((n,i)=>({...n,x:Math.cos(i*2.399)*Math.sqrt(i+1)*65,y:Math.sin(i*2.399)*Math.sqrt(i+1)*48}));const byId=new Map(nodes.map(n=>[n.id,n]));
    for(let t=0;t<100;t++){
      for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){const a=nodes[i],b=nodes[j];let dx=a.x-b.x,dy=(a.y-b.y)*1.5;const sq=dx*dx+dy*dy+.1;const force=Math.min(4,2600/sq);const distance=Math.sqrt(sq);dx=dx/distance*force;dy=dy/distance*force;a.x+=dx;a.y+=dy;b.x-=dx;b.y-=dy;}
      for(const e of graph.edges){const a=byId.get(e.source),b=byId.get(e.target);if(!a||!b)continue;const dx=b.x-a.x,dy=b.y-a.y,dist=Math.hypot(dx,dy)||1;const f=(dist-(e.type==='selected'?230:155))*.012;a.x+=dx/dist*f;a.y+=dy/dist*f;b.x-=dx/dist*f;b.y-=dy/dist*f;}
      for(const n of nodes){n.x*=.998;n.y*=.998;}
    }
    // Separate labels after the spring layout, keeping their real group relations.
    for(let t=0;t<35;t++)for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){
      const a=nodes[i],b=nodes[j],dx=a.x-b.x,dy=a.y-b.y;
      const width=(Math.min(a.type==='document'?25:35,a.name.length)+Math.min(b.type==='document'?25:35,b.name.length))*4.6+18;
      if(Math.abs(dx)<width&&Math.abs(dy)<45){const shift=(45-Math.abs(dy))*.52;const sign=dy>=0?1:-1;a.y+=shift*sign;b.y-=shift*sign;}
    }
    const xs=nodes.map(n=>n.x),ys=nodes.map(n=>n.y),bounds={x:Math.min(...xs)-100,y:Math.min(...ys)-65,w:Math.max(...xs)-Math.min(...xs)+230,h:Math.max(...ys)-Math.min(...ys)+130};
    const centerX=bounds.x+bounds.w/2,centerY=bounds.y+bounds.h/2;bounds.w=Math.max(900,bounds.w);bounds.h=Math.max(520,bounds.h);bounds.x=centerX-bounds.w/2;bounds.y=centerY-bounds.h/2;
    svg.setAttribute('viewBox',`${bounds.x} ${bounds.y} ${bounds.w} ${bounds.h}`);
    const edges=[];for(const e of graph.edges){const line=svgNode('line',{'class':'graph-edge '+e.type});const tt=svgNode('title');tt.textContent=e.label;line.append(tt);layer.append(line);edges.push({e,line});}
    const colors={context:'#eec584',catalogue:'#af52de',dossier:'#ad9aee',archive:'#8db2ed',document:'#b8d0db'},shelfColors={dossier:'#007aff',mission:'#34c759',catalogue:'#af52de'};
    const reduced=matchMedia('(prefers-reduced-motion: reduce)');
    const positionContext=context,positionKey=n=>positionContext+'|'+n.id;
    for(const n of nodes){const saved=graphPositions.get(positionKey(n));if(saved){n.x=saved.x;n.y=saved.y;n.pinned=saved.pinned;if(n.pinned){n.fx=n.x;n.fy=n.y;}}}
    const engine=M.motion(nodes,graph.edges);
    let camera={k:1,tx:0,ty:0},cameraTarget=null,pan=null,drag=null,hover=null,alpha=0,frameId=0,previousTime=0,physicsTime=0,alive=true,motionOn=!reduced.matches,nodeScale=1;
    const tooltip=node('div',undefined,'graph-tooltip');tooltip.hidden=true;tooltip.setAttribute('role','tooltip');canvas.append(tooltip);
    const menu=node('div',undefined,'graph-context-menu');menu.hidden=true;menu.setAttribute('role','menu');canvas.append(menu);
    const instructions=node('div',undefined,'graph-instructions');instructions.append(node('span','✥'),node('span','Survolez pour explorer · glissez un point pour déplacer le réseau'));canvas.append(instructions);
    const settings=node('div',undefined,'graph-settings');settings.hidden=true;settings.setAttribute('aria-label','Réglages du graphe');canvas.append(settings);
    const degree=new Map(nodes.map(n=>[n.id,0]));for(const {e} of edges){degree.set(e.source,degree.get(e.source)+1);degree.set(e.target,degree.get(e.target)+1);}
    function remember(){for(const n of nodes)graphPositions.set(positionKey(n),{x:n.x,y:n.y,pinned:!!n.pinned});while(graphPositions.size>2000)graphPositions.delete(graphPositions.keys().next().value);}
    function rootPoint(event){return new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());}
    function worldPoint(event){return new DOMPoint(event.clientX,event.clientY).matrixTransform(layer.getScreenCTM().inverse());}
    function positionTooltip(){
      if(!hover||tooltip.hidden)return;
      const p=new DOMPoint(hover.x,hover.y).matrixTransform(layer.getScreenCTM()),rect=canvas.getBoundingClientRect();
      tooltip.style.left=Math.max(12,Math.min(rect.width-tooltip.offsetWidth-12,p.x-rect.left+22))+'px';
      tooltip.style.top=Math.max(12,Math.min(rect.height-tooltip.offsetHeight-12,p.y-rect.top-tooltip.offsetHeight-20))+'px';
    }
    function draw(){
      layer.setAttribute('transform',`translate(${camera.tx} ${camera.ty}) scale(${camera.k})`);
      for(const n of nodes){n.element.setAttribute('transform',`translate(${n.x} ${n.y})`);n.element.classList.toggle('is-pinned',!!n.pinned);}
      for(const {e,line} of edges){const a=byId.get(e.source),b=byId.get(e.target);line.setAttribute('x1',a.x);line.setAttribute('y1',a.y);line.setAttribute('x2',b.x);line.setAttribute('y2',b.y);}
      positionTooltip();
    }
    function frame(time){
      frameId=0;if(!alive||!svg.isConnected||document.hidden)return;
      // Fixed-size bounded steps keep spring behaviour independent of a 60/120 Hz display.
      const elapsed=previousTime?Math.min(34,time-previousTime):17;previousTime=time;
      if(motionOn&&alpha>.008&&!$('#document-reader').open){
        physicsTime+=elapsed;let steps=0;while(physicsTime>=16&&steps++<2){engine.step(alpha);physicsTime-=16;alpha*=.964;if(drag)alpha=Math.max(alpha,.35);}
      }
      if(cameraTarget){
        const ease=reduced.matches?1:1-Math.pow(.74,elapsed/16.67);
        for(const key of ['k','tx','ty'])camera[key]+=(cameraTarget[key]-camera[key])*ease;
        if(Math.abs(camera.k-cameraTarget.k)<.001&&Math.hypot(camera.tx-cameraTarget.tx,camera.ty-cameraTarget.ty)<.1){camera={...cameraTarget};cameraTarget=null;}
      }
      draw();
      if(cameraTarget||(motionOn&&alpha>.008&&!$('#document-reader').open))schedule();else{previousTime=0;remember();}
    }
    function schedule(){if(alive&&!frameId&&!document.hidden)frameId=requestAnimationFrame(frame);}
    function wake(heat=.5){alpha=Math.max(alpha,heat);schedule();}
    function fit(){
      if(!alive)return;
      const xs=nodes.map(n=>n.x),ys=nodes.map(n=>n.y),cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
      bounds.w=Math.max(900,Math.max(...xs)-Math.min(...xs)+300);bounds.h=Math.max(520,Math.max(...ys)-Math.min(...ys)+160);
      bounds.x=cx-bounds.w/2;bounds.y=cy-bounds.h/2;svg.setAttribute('viewBox',`${bounds.x} ${bounds.y} ${bounds.w} ${bounds.h}`);
      camera={k:1,tx:0,ty:0};cameraTarget=null;draw();
    }
    function zoom(factor,point={x:bounds.x+bounds.w/2,y:bounds.y+bounds.h/2}){
      cameraTarget=M.zoomAt(cameraTarget||camera,point,factor);
      if(reduced.matches){camera={...cameraTarget};cameraTarget=null;draw();}else schedule();
    }
    function closeMenu(){menu.hidden=true;}
    function highlight(n){
      if(hover&&hover!==drag?.node&&!hover.pinned){hover.fx=null;hover.fy=null;}
      hover=n;const connected=new Set(n?[n.id]:[]);
      for(const {e,line} of edges){const on=!!n&&(e.source===n.id||e.target===n.id);line.classList.toggle('highlight',on);line.classList.toggle('dim',!!n&&!on);if(on){connected.add(e.source);connected.add(e.target);}}
      for(const x of nodes){x.element.classList.toggle('is-hover',x===n);x.element.classList.toggle('is-neighbour',!!n&&x!==n&&connected.has(x.id));x.element.classList.toggle('dim',!!n&&!connected.has(x.id));}
      tooltip.hidden=!n;
      if(n){
        // A hovered target stays under the pointer while its neighbours settle.
        if(!drag){n.fx=n.x;n.fy=n.y;}
        tooltip.replaceChildren(node('span',n.doc?label(n.doc):({context:'Activité',catalogue:'Mémoire de l’activité',dossier:'Dossier',archive:'Archive'}[n.type]),'graph-tooltip-kind'),node('strong',n.name),node('span',(connected.size-1)+' élément'+(connected.size===2?'':'s')+' lié'+(connected.size===2?'':'s')+(n.pinned?' · point épinglé':'')),node('small',n.doc?'Glisser pour déplacer · cliquer pour lire':'Glisser pour déplacer · cliquer pour explorer'));
        positionTooltip();
      }
    }
    function pin(n){n.pinned=!n.pinned;n.fx=n.pinned?n.x:null;n.fy=n.pinned?n.y:null;closeMenu();highlight(null);draw();remember();wake(.3);}
    function openMenu(n,event){
      event.preventDefault();event.stopPropagation();highlight(n);menu.replaceChildren(node('strong',n.name));
      for(const [text,action] of [[n.pinned?'Libérer ce point':'Épingler ce point',()=>pin(n)],['Isoler ses connexions',()=>{focus=n.id;render();}]]){
        const b=node('button',text);b.type='button';b.setAttribute('role','menuitem');b.onclick=action;menu.append(b);
      }
      if(n.doc){const b=node('button','Ouvrir le document');b.type='button';b.setAttribute('role','menuitem');b.onclick=()=>{closeMenu();highlight(null);openDocument(n.doc);};menu.append(b);}
      const rect=canvas.getBoundingClientRect();menu.hidden=false;
      menu.style.left=Math.max(8,Math.min(rect.width-menu.offsetWidth-8,event.clientX-rect.left))+'px';
      menu.style.top=Math.max(8,Math.min(rect.height-menu.offsetHeight-8,event.clientY-rect.top))+'px';menu.querySelector('button').focus();
    }
    for(const n of nodes){
      const g=svgNode('g',{'class':'graph-node '+n.type,tabindex:'0',role:'button','aria-label':(n.type==='document'?'Ouvrir le document : ':'Explorer : ')+n.name});n.element=g;
      const color=n.doc&&M.pending(n.doc)?'#e7b66a':n.doc&&!n.doc.active?'#747f92':n.doc?shelfColors[n.doc.origin]:colors[n.type];
      g.style.setProperty('--node-color',color);
      const r=(n.type==='context'?18:n.type==='document'?7:n.type==='catalogue'?14:11)+Math.min(4,Math.sqrt(degree.get(n.id))*.65);
      const hit=svgNode('circle',{r:r+15,'class':'node-hit'}),core=svgNode('g',{'class':'node-core'});
      core.append(svgNode('circle',{r:r+9,'class':'node-halo',stroke:color}),svgNode('circle',{r,fill:color,'class':'node-dot'}),svgNode('circle',{r:r+4,'class':'node-pin',stroke:color}));
      const label=svgNode('text',{x:0,y:r+20,'text-anchor':'middle'});const limit=n.type==='document'?25:35;label.textContent=n.name.length>limit?n.name.slice(0,limit-2)+'…':n.name;
      g.append(hit,core,label);layer.append(g);
      const select=()=>{closeMenu();if(n.doc)openDocument(n.doc);else if(n.type==='dossier')changeDossier(n.dossier);else if(n.type==='catalogue'){filter='catalogue';focus=null;render();}else if(n.type==='context'){focus=null;render();}else{focus=n.id;render();}};
      g.onpointerdown=e=>{
        if(e.button!==0||drag||pan)return;e.preventDefault();e.stopPropagation();closeMenu();cameraTarget=null;
        const point=worldPoint(e);drag={node:n,pointer:e.pointerId,clientX:e.clientX,clientY:e.clientY,offsetX:n.x-point.x,offsetY:n.y-point.y,moved:false};
        n.fx=n.x;n.fy=n.y;n.vx=n.vy=0;g.setPointerCapture(e.pointerId);highlight(n);wake(.65);
      };
      g.onpointermove=e=>{
        if(drag?.node!==n||e.pointerId!==drag.pointer)return;
        if(!drag.moved&&Math.hypot(e.clientX-drag.clientX,e.clientY-drag.clientY)<5)return;
        drag.moved=true;g.classList.add('is-dragging');canvas.classList.add('is-dragging');
        const point=worldPoint(e);n.x=n.fx=point.x+drag.offsetX;n.y=n.fy=point.y+drag.offsetY;n.vx=n.vy=0;draw();wake(.8);
      };
      const finish=(e,cancel=false)=>{
        if(drag?.node!==n||e.pointerId!==drag.pointer)return;const moved=drag.moved;drag=null;
        g.classList.remove('is-dragging');canvas.classList.remove('is-dragging');if(g.hasPointerCapture(e.pointerId))g.releasePointerCapture(e.pointerId);
        if(!n.pinned&&hover!==n){n.fx=null;n.fy=null;}remember();wake(.5);if(!cancel&&!moved)select();
      };
      g.onpointerup=e=>finish(e);g.onpointercancel=e=>finish(e,true);g.onlostpointercapture=e=>finish(e,true);
      g.onpointerenter=()=>{if(!drag)highlight(n);};g.onpointerleave=()=>{if(!drag&&!menu.contains(document.activeElement))highlight(null);};
      g.onfocus=()=>highlight(n);g.onblur=()=>{if(!drag&&menu.hidden)highlight(null);};g.oncontextmenu=e=>openMenu(n,e);
      g.onkeydown=e=>{
        if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();select();}
        else if(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10'){const p=new DOMPoint(n.x,n.y).matrixTransform(layer.getScreenCTM());openMenu(n,{clientX:p.x,clientY:p.y,preventDefault:()=>e.preventDefault(),stopPropagation:()=>e.stopPropagation()});}
      };
    }
    svg.addEventListener('wheel',e=>{e.preventDefault();closeMenu();zoom(Math.exp(-Math.max(-100,Math.min(100,e.deltaY))*.003),rootPoint(e));},{passive:false});
    svg.onpointerdown=e=>{if(e.button!==0||e.target.closest('.graph-node'))return;closeMenu();highlight(null);cameraTarget=null;const p=rootPoint(e);pan={pointer:e.pointerId,x:p.x,y:p.y,tx:camera.tx,ty:camera.ty};svg.setPointerCapture(e.pointerId);canvas.classList.add('is-panning');};
    svg.onpointermove=e=>{if(!pan||e.pointerId!==pan.pointer)return;const p=rootPoint(e);camera.tx=pan.tx+p.x-pan.x;camera.ty=pan.ty+p.y-pan.y;draw();};
    const endPan=e=>{if(!pan||e.pointerId!==pan.pointer)return;pan=null;canvas.classList.remove('is-panning');if(svg.hasPointerCapture(e.pointerId))svg.releasePointerCapture(e.pointerId);};
    svg.onpointerup=endPan;svg.onpointercancel=endPan;svg.onlostpointercapture=endPan;
    svg.onkeydown=e=>{if(['+','-','=','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();if(['+','='].includes(e.key))zoom(1.2);else if(e.key==='-')zoom(.8);else{cameraTarget=null;const step=e.shiftKey?90:30;camera.tx+=(e.key==='ArrowLeft'?step:e.key==='ArrowRight'?-step:0);camera.ty+=(e.key==='ArrowUp'?step:e.key==='ArrowDown'?-step:0);draw();}}};
    function toolbar(text,name,action){const b=node('button',text);b.type='button';b.setAttribute('aria-label',name);b.title=name;b.onclick=()=>{closeMenu();highlight(null);action();};buttons.append(b);return b;}
    toolbar('＋','Agrandir le graphe',()=>zoom(1.2));toolbar('−','Réduire le graphe',()=>zoom(.8));toolbar('↺','Recentrer le graphe',fit);
    const motionButton=toolbar(motionOn?'Ⅱ':'▷','Mettre le mouvement en pause',()=>{motionOn=!motionOn;updateMotion();if(motionOn)wake(.65);});
    function updateMotion(){motionButton.textContent=motionOn?'Ⅱ':'▷';motionButton.setAttribute('aria-label',motionOn?'Mettre le mouvement en pause':'Activer le mouvement');motionButton.title=motionOn?'Mettre le mouvement en pause':'Activer le mouvement';motionButton.setAttribute('aria-pressed',String(motionOn));}updateMotion();
    const settingsButton=toolbar('☷','Réglages du graphe',()=>{settings.hidden=!settings.hidden;settingsButton.setAttribute('aria-expanded',String(!settings.hidden));});settingsButton.setAttribute('aria-expanded','false');
    for(const [text,min,max,value,action] of [['Taille des points',.7,1.8,1,v=>{nodeScale=v;for(const n of nodes)n.element.style.setProperty('--node-scale',nodeScale);draw();}],['Espacement',.75,1.5,1,v=>{engine.spacing=v;wake(.85);}]]){
      const row=node('label',text);const input=node('input');input.type='range';input.min=min;input.max=max;input.step='.05';input.value=value;input.setAttribute('aria-label',text);input.oninput=()=>action(Number(input.value));row.append(input);settings.append(row);
    }
    const full=toolbar('⛶','Agrandir la zone de travail',()=>{graphExpanded=!graphExpanded;expand();});
    function expand(){document.body.classList.toggle('graph-expanded',graphExpanded);full.setAttribute('aria-label',graphExpanded?'Quitter la vue agrandie':'Agrandir la zone de travail');full.title=graphExpanded?'Quitter la vue agrandie':'Agrandir la zone de travail';full.textContent=graphExpanded?'↙':'⛶';requestAnimationFrame(()=>{if(alive)fit();});}
    if(graphExpanded)expand();
    if(focus){const b=toolbar('Toute la vue','Revenir à toute la vue',()=>{focus=null;render();});b.classList.add('graph-all');}
    const escape=e=>{if(e.key==='Escape'&&!$('#document-reader').open){if(!menu.hidden){e.preventDefault();closeMenu();hover?.element.focus();}else if(!settings.hidden){settings.hidden=true;settingsButton.setAttribute('aria-expanded','false');settingsButton.focus();}else if(graphExpanded){graphExpanded=false;expand();}}else if((e.metaKey||e.ctrlKey)&&e.key==='k'&&graphExpanded){graphExpanded=false;expand();}};
    document.addEventListener('keydown',escape);
    const visibility=()=>{if(document.hidden){cancelAnimationFrame(frameId);frameId=0;previousTime=0;}else schedule();};document.addEventListener('visibilitychange',visibility);
    const resume=()=>schedule();$('#document-reader').addEventListener('close',resume);
    const resize=new ResizeObserver(()=>{if(alive)draw();});resize.observe(canvas);
    const preference=()=>{if(reduced.matches){motionOn=false;cameraTarget=null;updateMotion();draw();}};reduced.addEventListener('change',preference);
    graphDispose=()=>{alive=false;cancelAnimationFrame(frameId);remember();resize.disconnect();document.removeEventListener('keydown',escape);document.removeEventListener('visibilitychange',visibility);$('#document-reader').removeEventListener('close',resume);reduced.removeEventListener('change',preference);document.body.classList.remove('graph-expanded');};
    fit();wake(.45);
    const legend=node('div',undefined,'graph-legend');for(const [text,color] of [['Activité',colors.context],['Dossier',colors.dossier],['Archive',colors.archive],['Document',colors.document],['À compléter','#e7b66a']]){const span=node('span');const dot=node('i');dot.style.backgroundColor=color;span.append(dot,document.createTextNode(text));legend.append(span);}legend.append(node('small',graph.truncated?'150 documents affichés : affinez la recherche.':'Molette : zoom · fond : déplacement · clic droit : épingler · Échap : revenir'));host.append(legend);
  }

  function uploadChanged(){
    const current=$('#upload-dossier').value;$('#upload-new-field').hidden=current!=='__new';$('#upload-new-title').required=current==='__new';
    $('#upload-submit').disabled=uploadBusy||createUncertain||!$('#upload-consent').checked||(kind==='file'?!files.length:kind==='text'?!$('#upload-text').value.trim()||!$('#upload-text-title').value.trim():!$('#upload-link').value.trim()||!$('#upload-link-title').value.trim());
  }
  function queue(){const host=$('#upload-queue');host.replaceChildren();files.forEach((f,i)=>{const row=node('div',undefined,'queue-file');row.append(icon(f.name.split('.').pop().toUpperCase()),node('span',f.name),node('small',f.size<1024?f.size+' o':(f.size/1024).toFixed(0)+' Ko'));const remove=node('button','×');remove.type='button';remove.setAttribute('aria-label','Retirer '+f.name);remove.disabled=uploadBusy;remove.onclick=()=>{files.splice(i,1);queue();};row.append(remove);host.append(row);});uploadChanged();}
  function acceptFiles(incoming){if(uploadBusy)return;files.push(...[...incoming].filter(f=>!files.some(x=>x.name===f.name&&x.size===f.size&&x.lastModified===f.lastModified)));queue();}
  function openUpload(){
    if(!data)return;$('#context-upload').classList.remove('upload-complete');$('#upload-feedback').textContent='';const select=$('#upload-dossier');select.replaceChildren(...data.dossiers.filter(d=>d.status==='draft').map(d=>new Option(d.title,d.id)),new Option('＋ Nouveau dossier…','__new'));if(destination&&!data.dossiers.some(d=>d.id===destination))select.append(new Option($('#upload-new-title').value||'Dossier créé',destination));select.value=destination||(dossier&&[...select.options].some(o=>o.value===dossier)?dossier:'__new');
    $('#upload-submit').hidden=false;$('#upload-done').hidden=true;$('#context-upload').showModal();uploadChanged();
  }
  function closeUpload(){if(uploadBusy)return;$('#context-upload').close();$('#open-upload').focus();}
  $('#upload-form').onsubmit=async e=>{
    e.preventDefault();if(uploadBusy||!$('#upload-consent').checked||createUncertain)return;
    if(kind==='file'&&files.some(f=>f.size>8*1024*1024)){$('#upload-feedback').textContent='Un fichier dépasse 8 Mio. Retirez-le avant l’ajout.';return;}
    uploadBusy=true;for(const n of $('#upload-form').querySelectorAll('input,textarea,select,button'))n.disabled=true;$('#upload-close').disabled=true;
    let received=0,total=0,incomplete=0;
    try{
      if(!destination){destination=$('#upload-dossier').value;
        if(destination==='__new'){
          destination=null;
          try{const result=await api('/assistant',{method:'POST',body:JSON.stringify({context,purpose:'mission',title:$('#upload-new-title').value.trim()})});destination=result.id;}
          catch(error){createUncertain=true;throw Error(error.message+' La création du dossier est à vérifier : actualisez puis choisissez le dossier créé avant de reprendre.');}
        }
      }
      const batch=kind==='file'?files:[null];if(!batch.length)throw Error('Choisissez au moins un fichier.');
      for(const file of batch){
        const signature=file||JSON.stringify({kind,title:$('#upload-'+(kind==='text'?'text':'link')+'-title').value,value:$('#upload-'+(kind==='text'?'text':'link')).value});
        if(!requests.has(signature))requests.set(signature,crypto.randomUUID());
        $('#upload-feedback').textContent='Lecture de '+(file?.name||'votre '+(kind==='text'?'note':'référence'))+'…';
        const current=await api('/assistant/'+destination);const revision=current.workspace.revision;let receipt;
        if(file){const p=new URLSearchParams({revision,request_id:requests.get(signature),filename:file.name,non_confidential:'true'});receipt=await api('/assistant/'+destination+'/context/file?'+p,{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'}});}
        else receipt=await api('/assistant/'+destination+'/context/'+kind,{method:'POST',body:JSON.stringify({revision,request_id:requests.get(signature),title:$('#upload-'+kind+'-title').value,...(kind==='text'?{text:$('#upload-text').value}:{url:$('#upload-link').value}),non_confidential:true})});
        received++;total+=receipt.entries.length;incomplete+=receipt.entries.filter(d=>!['ready','partial'].includes(d.status)).length;
      }
      dossier=destination;focus=null;filter='dossier';query='';$('#library-search').value='';await load();
      $('#upload-feedback').textContent=total+' document'+(total>1?'s':'')+' reçu'+(total>1?'s':'')+'. '+(incomplete?incomplete+' à compléter : consultez leur état dans la bibliothèque.':'Les textes sont prêts à lire dans la bibliothèque.');
      $('#upload-submit').hidden=true;$('#upload-done').hidden=false;$('#context-upload').classList.add('upload-complete');$('#upload-feedback').textContent+=' Dossier : '+(data?.dossiers.find(d=>d.id===destination)?.title||$('#upload-new-title').value)+'.';$('#upload-form').reset();files=[];requests.clear();destination=null;queue();
    }catch(error){$('#upload-feedback').textContent=(received?received+' envoi(s) déjà confirmé(s). ':'')+error.message;}
    finally{uploadBusy=false;for(const n of $('#upload-form').querySelectorAll('input,textarea,select,button'))n.disabled=false;$('#upload-close').disabled=false;uploadChanged();}
  };
  for(const b of document.querySelectorAll('[data-kind]'))b.onclick=()=>{if(uploadBusy)return;kind=b.dataset.kind;for(const n of document.querySelectorAll('[data-kind]')){const on=n===b;n.classList.toggle('active',on);n.setAttribute('aria-pressed',on);}for(const type of ['file','text','link'])$('#upload-'+(type==='file'?'files':type)+'-pane').hidden=kind!==type;uploadChanged();};
  $('#upload-dossier').onchange=()=>{destination=null;createUncertain=false;uploadChanged();};$('#upload-form').oninput=uploadChanged;$('#upload-files').onchange=e=>acceptFiles(e.target.files);
  const drop=$('#upload-drop');drop.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();$('#upload-files').click();}};for(const event of ['dragenter','dragover'])drop.addEventListener(event,e=>{e.preventDefault();drop.classList.add('drag-over');});for(const event of ['dragleave','drop'])drop.addEventListener(event,e=>{e.preventDefault();drop.classList.remove('drag-over');});drop.addEventListener('drop',e=>acceptFiles(e.dataTransfer.files));
  $('#upload-close').onclick=closeUpload;$('#upload-done').onclick=closeUpload;$('#context-upload').addEventListener('cancel',e=>{if(uploadBusy)e.preventDefault();});
  $('#open-upload').onclick=openUpload;$('#reader-close').onclick=()=>$('#document-reader').close();$('#reader-graph').onclick=()=>{focus=selected.key;view='graph';filter='all';query='';$('#library-search').value='';$('#document-reader').close();render();syncUrl();};
  for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>{view=b.dataset.view;rememberView();render();syncUrl();};for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{filter=b.dataset.filter;focus=null;render();};
  $('#library-search').oninput=e=>{query=e.target.value;focus=null;render();};$('#library-sort').onchange=e=>{sort=e.target.value;render();};$('#library-dossier').onchange=e=>changeDossier(e.target.value||null);$('#library-context').onchange=e=>{context=e.target.value;dossier=null;focus=null;load();};
  window.addEventListener('beforeunload',e=>{if(uploadBusy||files.length||$('#upload-text').value.trim()||$('#upload-link').value.trim()){e.preventDefault();e.returnValue='';}});
  (async()=>{try{const metadata=await api('/assistant');$('#library-context').replaceChildren(...metadata.contexts.map(c=>new Option(c.name,c.id)));if(!metadata.contexts.some(c=>c.id===context)){context=metadata.contexts[0]?.id||context;dossier=null;}await load();}catch(e){notice(e.message);}if(params.has('ajouter')&&data)openUpload();if(params.get('doc')&&data){const doc=data.documents.find(d=>d.id===params.get('doc'));if(doc)openDocument(doc);}})();
})();
