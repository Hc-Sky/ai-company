/* Pure presentation model, shared by the library and its small node tests. */
((root)=>{
  'use strict';
  const statuses={ready:'Prêt à lire',partial:'Lecture partielle',reference:'Image à décrire',needs_transcription:'Texte manquant',rejected:'Non lisible',link_pending:'Lien à consulter',unavailable:'Lecture à vérifier',approved:'Validé',reviewed:'Contrôlé, à valider',unreviewed:'Non contrôlé'};
  // Trois rayons : ce que vous donnez, ce que les agents rendent, ce que l'équipe sait déjà.
  const shelves=[{id:'dossier',name:'Reçu de vous',icon:'clip',color:'t-blue',hint:'Ce que vous avez donné : fichiers, notes et liens, rangés par dossier.'},{id:'mission',name:'Rendu par les agents',icon:'doc',color:'t-green',hint:'Ce que les agents vous rendent : cadrages, livrables et contrôles qualité, avec leur état de contrôle.'},{id:'catalogue',name:'Mémoire',icon:'idea',color:'t-purple',hint:'Ce que l’équipe sait déjà sur cette activité : des sources datées et autorisées. Elle ne se remplit pas toute seule, ni à partir de vos apports ni à partir des missions.'}];
  const pending=d=>d.origin!=='mission'&&d.active&&!['ready','partial'].includes(d.status);
  function visible(documents,{query='',filter='all',sort='name'}={}){
    const q=query.trim().toLocaleLowerCase('fr');
    return documents.filter(d=>(!q||[d.name,d.id,d.batch_name,d.dossier_title,d.url].filter(Boolean).join(' ').toLocaleLowerCase('fr').includes(q))&&
      (filter==='all'||filter===d.origin||filter==='pending'&&pending(d)||filter==='excluded'&&!d.active))
      .sort((a,b)=>sort==='date'?String(b.created).localeCompare(String(a.created)):a.name.localeCompare(b.name,'fr',{numeric:true}));
  }
  // Dossiers d'essai : conservés sur le disque, mais hors de la vue quotidienne.
  function withoutTestDossiers(data){
    const hidden=new Set(data.dossiers.filter(d=>/^recette\b/i.test(d.title||'')||(d.title==='Nouvelle conversation'&&!data.documents.some(x=>x.dossier===d.id))).map(d=>d.id));
    const removed=new Set([...hidden].map(id=>'dossier:'+id));
    for(const d of data.documents)if(hidden.has(d.dossier))removed.add(d.key);
    for(const a of data.archives||[])if(hidden.has(a.dossier))removed.add(a.key);
    return {...data,dossiers:data.dossiers.filter(d=>!hidden.has(d.id)),documents:data.documents.filter(d=>!removed.has(d.key)),
      archives:(data.archives||[]).filter(a=>!removed.has(a.key)),relations:(data.relations||[]).filter(e=>!removed.has(e.source)&&!removed.has(e.target))};
  }
  function graph(data,documents,focus=null){
    const shown=documents.slice(0,150),ids=new Set(shown.map(d=>d.key)),byId=new Map();
    for(const d of shown)byId.set(d.key,{id:d.key,name:d.name,type:'document',doc:d});
    const groups=new Map([
      ['context:'+data.context,{id:'context:'+data.context,name:data.context_name,type:'context'}],
      ['catalogue:'+data.context,{id:'catalogue:'+data.context,name:'Mémoire de l’activité',type:'catalogue'}],
      ...data.dossiers.map(d=>['dossier:'+d.id,{id:'dossier:'+d.id,name:d.title,type:'dossier',dossier:d.id}]),
      ...data.archives.map(d=>[d.key,{id:d.key,name:d.name,type:'archive'}])
    ]);
    // Retain only ancestors / relations of the documents currently displayed.
    let changed=true;while(changed){changed=false;for(const e of data.relations){if(ids.has(e.target)&&!ids.has(e.source)){ids.add(e.source);changed=true;}}}
    let edges=data.relations.filter(e=>ids.has(e.source)&&ids.has(e.target));
    let nodes=[...byId.values(),...[...groups.values()].filter(n=>ids.has(n.id))];
    // Un lien n'est dessiné que si ses deux extrémités existent.
    const known=new Set(nodes.map(n=>n.id));edges=edges.filter(e=>known.has(e.source)&&known.has(e.target));
    if(focus&&ids.has(focus)){
      const neighbours=new Set([focus]);for(const e of edges){if(e.source===focus)neighbours.add(e.target);if(e.target===focus)neighbours.add(e.source);}
      nodes=nodes.filter(n=>neighbours.has(n.id));edges=edges.filter(e=>neighbours.has(e.source)&&neighbours.has(e.target));
    }
    return {nodes,edges,truncated:documents.length>150};
  }
  function csv(text,maxRows=200){
    const first=text.split(/\r?\n/,1)[0];const separator=first.split(';').length>first.split(',').length?';':',';
    const rows=[];let row=[],cell='',quoted=false,truncated=false;
    for(let i=0;i<text.length;i++){
      const c=text[i];if(c==='"'){if(quoted&&text[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;}
      else if(c===separator&&!quoted){row.push(cell);cell='';}
      else if((c==='\n'||c==='\r')&&!quoted){if(c==='\r'&&text[i+1]==='\n')i++;row.push(cell);rows.push(row);row=[];cell='';if(rows.length>=maxRows){truncated=i<text.length-1;break;}}
      else cell+=c;
    }
    if(!truncated&&(cell||row.length)){row.push(cell);rows.push(row);}
    return {rows,truncated,unclosedQuote:quoted};
  }
  function motion(nodes,edges){
    const byId=new Map(nodes.map(n=>[n.id,n]));
    for(const n of nodes){n.vx=0;n.vy=0;}
    const links=edges.map(e=>({a:byId.get(e.source),b:byId.get(e.target)})).filter(e=>e.a&&e.b);
    for(const link of links)link.length=Math.max(80,Math.hypot(link.a.x-link.b.x,link.a.y-link.b.y));
    const center={x:nodes.reduce((s,n)=>s+n.x,0)/Math.max(1,nodes.length),y:nodes.reduce((s,n)=>s+n.y,0)/Math.max(1,nodes.length)};
    const engine={spacing:1,step(alpha=1){
      alpha=Math.max(0,Math.min(1,Number.isFinite(alpha)?alpha:0));
      for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){
        const a=nodes[i],b=nodes[j];let dx=b.x-a.x,dy=b.y-a.y;
        if(Math.abs(dx)+Math.abs(dy)<.01){dx=(i%2?1:-1)*.1;dy=(j%2?1:-1)*.1;}
        const sq=dx*dx+dy*dy,distance=Math.sqrt(sq),force=Math.min(2.2,1800*engine.spacing/sq)*alpha;
        a.vx-=dx/distance*force;a.vy-=dy/distance*force;b.vx+=dx/distance*force;b.vy+=dy/distance*force;
      }
      for(const {a,b,length} of links){
        const dx=b.x-a.x,dy=b.y-a.y,distance=Math.hypot(dx,dy)||1;
        const force=(distance-length*engine.spacing)*.022*alpha;
        a.vx+=dx/distance*force;a.vy+=dy/distance*force;b.vx-=dx/distance*force;b.vy-=dy/distance*force;
      }
      const cx=nodes.reduce((s,n)=>s+n.x,0)/Math.max(1,nodes.length)-center.x,cy=nodes.reduce((s,n)=>s+n.y,0)/Math.max(1,nodes.length)-center.y;
      let speed=0;
      for(const n of nodes){
        if(Number.isFinite(n.fx)&&Number.isFinite(n.fy)){n.x=n.fx;n.y=n.fy;n.vx=n.vy=0;continue;}
        n.vx=Math.max(-9,Math.min(9,(n.vx-cx*.001*alpha)*.78));n.vy=Math.max(-9,Math.min(9,(n.vy-cy*.001*alpha)*.78));
        n.x+=n.vx;n.y+=n.vy;speed=Math.max(speed,Math.hypot(n.vx,n.vy));
      }
      return speed;
    }};return engine;
  }
  function zoomAt(camera,point,factor){
    const k=Math.max(.25,Math.min(6,camera.k*factor));
    return {k,tx:point.x-(point.x-camera.tx)/camera.k*k,ty:point.y-(point.y-camera.ty)/camera.k*k};
  }
  const api={statuses,shelves,pending,visible,withoutTestDossiers,graph,csv,motion,zoomAt};root.atelierLibraryModel=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
