/* The library is a projection of authorised sources, never a separate memory store. */
(()=>{
  'use strict';
  const $=s=>document.querySelector(s),M=window.atelierLibraryModel;
  const params=new URLSearchParams(location.search),token=$('meta[name="atelier-token"]').content;
  let data=null,context=params.get('context')||'la-belle-table',dossier=params.get('dossier')||null;
  let view=params.get('view')||'grid',filter='all',query='',sort='name',generation=0,selected=null,focus=null,uploadBusy=false;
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
  function icon(extension='MD'){
    const box=node('span',undefined,'file-icon '+(extension==='WEB'||extension==='LIEN'?'web':extension==='CSV'||extension==='JSON'?'table':extension==='PDF'?'pdf':'text'));
    box.append(node('span',['WEB','LIEN'].includes(extension)?'↗':extension==='CSV'?'▦':extension==='JSON'?'{}':extension==='PDF'?'PDF':'≡'));return box;
  }
  function safeLink(anchor,url){try{const u=new URL(url);if(!['https:','http:'].includes(u.protocol))return false;anchor.href=u.href;return true;}catch{return false;}}
  async function load(){
    const version=++generation;$('#library-refresh').disabled=true;notice('');
    try{
      const p=new URLSearchParams({context});if(dossier)p.set('dossier',dossier);
      const fresh=await api('/library?'+p);if(version!==generation)return;data=fresh;
      $('#library-context').replaceChildren(...data.contexts.map(c=>new Option(c.name,c.id)));$('#library-context').value=context;
      const current=data.dossiers.find(d=>d.id===dossier);$('#library-title').textContent=current?.title||'Votre bibliothèque';
      $('#library-breadcrumb').textContent=data.context_name+' / Bibliothèque'+(current?' / '+current.title:'');
      $('#library-subtitle').textContent=current?'Les sources de cette mission, réunies dans un même espace.':'Les connaissances de votre activité, à parcourir dans le format qui vous convient.';
      $('#back-mission').hidden=!dossier;if(dossier)$('#back-mission').href='/atelier/assistant?dossier='+dossier;
      $('#folder-count').textContent=data.dossiers.length;$('#all-folders').classList.toggle('selected',!dossier);
      const folders=$('#folder-list');folders.replaceChildren();
      for(const folder of data.dossiers){const b=node('button',undefined,'folder-button'+(folder.id===dossier?' selected':''));b.append(node('span','▱'),node('span',folder.title));b.title=folder.title;b.onclick=()=>changeDossier(folder.id);folders.append(b);}
      $('#library-scope').textContent=data.context_name+' · '+(current?'Dossier sélectionné':'Activité sélectionnée')+(data.dossiers_truncated?' · 100 dossiers récents':'');
      render();syncUrl();
    }catch(e){if(version===generation){data=null;$('#library-content').replaceChildren(node('div','La bibliothèque n’a pas pu être chargée. Actualisez pour réessayer.','empty-state'));notice(e.message);}}
    finally{if(version===generation)$('#library-refresh').disabled=false;}
  }
  function changeDossier(id){if(uploadBusy)return;dossier=id;focus=null;query='';$('#library-search').value='';load();}
  function render(){
    if(!data)return;const docs=M.visible(data.documents,{query,filter,sort});
    for(const b of document.querySelectorAll('[data-view]')){const on=b.dataset.view===view;b.classList.toggle('active',on);b.setAttribute('aria-pressed',on);}
    for(const b of document.querySelectorAll('[data-filter]')){b.classList.toggle('active',b.dataset.filter===filter);b.querySelector('span').textContent=M.visible(data.documents,{filter:b.dataset.filter}).length;}
    $('#document-count').textContent=docs.length+' document'+(docs.length!==1?'s':'');
    $('#view-hint').textContent=view==='graph'?'Survolez un lien pour en comprendre la raison.':'Cliquez sur un document pour l’ouvrir.';
    const host=$('#library-content');host.className=view==='graph'?'graph-container':view==='list'?'list-container':'document-grid';host.replaceChildren();
    if(!docs.length){const empty=node('div',undefined,'empty-state');empty.append(node('span','⌕'),node('h2','Rien dans cette vue pour le moment.'),node('p','Essayez un autre filtre ou ajoutez le contexte qui manque.'));host.append(empty);return;}
    if(view==='graph')return renderGraph(host,docs);
    if(view==='list'){
      const table=node('table',undefined,'file-table'),head=node('tr');for(const t of ['Document','Dossier / origine','État','Date'])head.append(node('th',t));const thead=node('thead');thead.append(head);table.append(thead);const body=node('tbody');
      for(const d of docs){const tr=node('tr');const title=node('td'),button=node('button',undefined,'file-name');button.append(icon(d.extension),node('span',d.name));button.onclick=()=>openDocument(d);title.append(button);const status=node('td');status.append(node('span',label(d),'status '+(d.active?d.status:'excluded')));tr.append(title,node('td',d.dossier_title||'Sources de l’activité'),status,node('td',date(d.created)));body.append(tr);}table.append(body);host.append(table);return;
    }
    for(const d of docs){
      const card=node('button',undefined,'document-card'+(!d.active?' is-excluded':''));card.title='Ouvrir '+d.name;
      const paper=node('div',undefined,'paper-preview '+(d.extension==='CSV'?'paper-table':d.extension==='WEB'?'paper-web':''));const top=node('div',undefined,'paper-top');top.append(icon(d.extension),node('span',d.extension));paper.append(top);
      paper.append(node('strong',d.name),node('p',d.snippet||({'reference':'Image reçue · description à ajouter','link_pending':'Cette page sera consultée au cadrage','needs_transcription':'Texte à fournir pour lire ce document','rejected':'Ce format demande un nouvel export'}[d.status]||'Document reçu')));
      if(d.status==='reference')paper.append(node('span','▧','paper-media'));if(d.status==='needs_transcription')paper.append(node('span','Aa?','paper-media'));
      const footer=node('div',undefined,'card-caption');footer.append(node('strong',d.name),node('span',d.dossier_title||'Sources de l’activité','origin'),node('span',label(d),'status '+(d.active?d.status:'excluded')),node('small',date(d.created)));card.append(paper,footer);card.onclick=()=>openDocument(d);host.append(card);
    }
  }
  async function openDocument(doc){
    selected=doc;const version=++readerGeneration;$('#reader-title').textContent=doc.name;$('#reader-icon').replaceChildren(icon(doc.extension));$('#reader-path').textContent=data.context_name+' / '+(doc.dossier_title||'Sources de l’activité');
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
      const meta=$('#reader-meta');meta.append(node('p',(doc.origin==='catalogue'?'Source de l’activité':'Apport au dossier')+' · '+date(doc.created)+' · '+text.length.toLocaleString('fr-FR')+' caractères'),node('p',doc.reason),node('code',doc.id+' · SHA-256 '+(doc.sha256||'non disponible')));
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
    const colors={context:'#eec584',catalogue:'#67b8ae',dossier:'#ad9aee',archive:'#8db2ed',document:'#b8d0db'};
    for(const n of nodes){const g=svgNode('g',{'class':'graph-node '+n.type,tabindex:'0',role:'button','aria-label':(n.type==='document'?'Ouvrir le document : ':'Explorer : ')+n.name});n.element=g;const color=n.doc&&M.pending(n.doc)?'#e7b66a':n.doc&&!n.doc.active?'#747f92':colors[n.type];
      const circle=svgNode('circle',{r:n.type==='context'?18:n.type==='document'?6:11,fill:color});const halo=svgNode('circle',{r:n.type==='context'?27:16,'class':'node-halo',stroke:color});const label=svgNode('text',{x:0,y:n.type==='document'?23:31,'text-anchor':'middle'});const limit=n.type==='document'?25:35;label.textContent=n.name.length>limit?n.name.slice(0,limit-2)+'…':n.name;const tt=svgNode('title');tt.textContent=n.name;g.append(halo,circle,label,tt);layer.append(g);
      const select=()=>{if(n.doc)openDocument(n.doc);else if(n.type==='dossier')changeDossier(n.dossier);else if(n.type==='catalogue'){filter='catalogue';focus=null;render();}else if(n.type==='context'){focus=null;render();}else{focus=n.id;render();}};
      let moved=false,start=null;g.onpointerdown=e=>{if(e.button!==0)return;e.stopPropagation();moved=false;start={x:e.clientX,y:e.clientY,nx:n.x,ny:n.y};g.setPointerCapture(e.pointerId);};
      g.onpointermove=e=>{if(!start)return;const scale=svg.getBoundingClientRect().width/bounds.w*k;const dx=(e.clientX-start.x)/scale,dy=(e.clientY-start.y)/scale;if(Math.hypot(dx,dy)>4)moved=true;n.x=start.nx+dx;n.y=start.ny+dy;draw();};
      g.onpointerup=e=>{if(!start)return;g.releasePointerCapture(e.pointerId);start=null;if(!moved)select();};g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select();}};
      g.onmouseenter=()=>{const connected=new Set([n.id]);for(const {e,line} of edges){const on=e.source===n.id||e.target===n.id;line.classList.toggle('highlight',on);if(on){connected.add(e.source);connected.add(e.target);}}for(const x of nodes)x.element.classList.toggle('dim',!connected.has(x.id));};g.onmouseleave=()=>{for(const {line} of edges)line.classList.remove('highlight');for(const x of nodes)x.element.classList.remove('dim');};
    }
    let k=1,tx=0,ty=0,pan=null;
    function draw(){layer.setAttribute('transform',`translate(${tx} ${ty}) scale(${k})`);for(const n of nodes)n.element.setAttribute('transform',`translate(${n.x} ${n.y})`);for(const {e,line} of edges){const a=byId.get(e.source),b=byId.get(e.target);line.setAttribute('x1',a.x);line.setAttribute('y1',a.y);line.setAttribute('x2',b.x);line.setAttribute('y2',b.y);}}
    function zoom(delta){k=Math.max(.4,Math.min(3,k*delta));draw();}
    for(const [text,name,action] of [['＋','Agrandir le graphe',()=>zoom(1.2)],['−','Réduire le graphe',()=>zoom(.8)],['↺','Recentrer le graphe',()=>{k=1;tx=ty=0;draw();}]]){const b=node('button',text);b.type='button';b.setAttribute('aria-label',name);b.onclick=action;buttons.append(b);}
    if(focus){const b=node('button','Toute la vue');b.onclick=()=>{focus=null;render();};buttons.append(b);}
    svg.addEventListener('wheel',e=>{e.preventDefault();zoom(e.deltaY<0?1.08:.92);},{passive:false});
    svg.onpointerdown=e=>{if(e.target.closest('.graph-node'))return;pan={x:e.clientX,y:e.clientY,tx,ty};svg.setPointerCapture(e.pointerId);};svg.onpointermove=e=>{if(!pan)return;const ratio=bounds.w/svg.getBoundingClientRect().width;tx=pan.tx+(e.clientX-pan.x)*ratio;ty=pan.ty+(e.clientY-pan.y)*ratio;draw();};svg.onpointerup=()=>{pan=null;};
    svg.onkeydown=e=>{if(['+','-','=','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();if(['+','='].includes(e.key))zoom(1.2);else if(e.key==='-')zoom(.8);else{tx+=(e.key==='ArrowLeft'?30:e.key==='ArrowRight'?-30:0);ty+=(e.key==='ArrowUp'?30:e.key==='ArrowDown'?-30:0);draw();}}};draw();
    const legend=node('div',undefined,'graph-legend');for(const [text,color] of [['Activité',colors.context],['Dossier',colors.dossier],['Archive',colors.archive],['Document',colors.document],['À compléter','#e7b66a']]){const span=node('span');const dot=node('i');dot.style.backgroundColor=color;span.append(dot,document.createTextNode(text));legend.append(span);}legend.append(node('small',graph.truncated?'150 documents affichés : affinez la recherche.':'Déplacer pour explorer · cliquer pour ouvrir · trait pointillé : source désignée'));host.append(legend);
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
  for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>{view=b.dataset.view;render();syncUrl();};for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{filter=b.dataset.filter;focus=null;render();};
  $('#library-search').oninput=e=>{query=e.target.value;focus=null;render();};$('#library-sort').onchange=e=>{sort=e.target.value;render();};$('#all-folders').onclick=()=>changeDossier(null);$('#library-context').onchange=e=>{context=e.target.value;dossier=null;focus=null;load();};$('#library-refresh').onclick=load;
  document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&e.key==='k'){e.preventDefault();$('#library-search').focus();}});window.addEventListener('beforeunload',e=>{if(uploadBusy||files.length||$('#upload-text').value.trim()||$('#upload-link').value.trim()){e.preventDefault();e.returnValue='';}});
  (async()=>{try{const metadata=await api('/assistant');$('#library-context').replaceChildren(...metadata.contexts.map(c=>new Option(c.name,c.id)));if(!metadata.contexts.some(c=>c.id===context)){context=metadata.contexts[0]?.id||context;dossier=null;}await load();}catch(e){notice(e.message);}if(params.has('ajouter')&&data)openUpload();if(params.get('doc')&&data){const doc=data.documents.find(d=>d.id===params.get('doc'));if(doc)openDocument(doc);}})();
})();
