/* Pure presentation model, shared by the library and its small node tests. */
((root)=>{
  'use strict';
  const statuses={ready:'Prêt à lire',partial:'Lecture partielle',reference:'Image à décrire',needs_transcription:'Texte manquant',rejected:'Non lisible',link_pending:'Lien à consulter',unavailable:'Lecture à vérifier'};
  const pending=d=>d.active&&!['ready','partial'].includes(d.status);
  function visible(documents,{query='',filter='all',sort='name'}={}){
    const q=query.trim().toLocaleLowerCase('fr');
    return documents.filter(d=>(!q||[d.name,d.id,d.batch_name,d.dossier_title,d.url].filter(Boolean).join(' ').toLocaleLowerCase('fr').includes(q))&&
      (filter==='all'||filter==='catalogue'&&d.origin==='catalogue'||filter==='dossier'&&d.origin==='dossier'||filter==='pending'&&pending(d)||filter==='excluded'&&!d.active))
      .sort((a,b)=>sort==='date'?String(b.created).localeCompare(String(a.created)):a.name.localeCompare(b.name,'fr',{numeric:true}));
  }
  function graph(data,documents,focus=null){
    const shown=documents.slice(0,150),ids=new Set(shown.map(d=>d.key)),byId=new Map();
    for(const d of shown)byId.set(d.key,{id:d.key,name:d.name,type:'document',doc:d});
    const groups=new Map([
      ['context:'+data.context,{id:'context:'+data.context,name:data.context_name,type:'context'}],
      ['catalogue:'+data.context,{id:'catalogue:'+data.context,name:'Sources de l’activité',type:'catalogue'}],
      ...data.dossiers.map(d=>['dossier:'+d.id,{id:'dossier:'+d.id,name:d.title,type:'dossier',dossier:d.id}]),
      ...data.archives.map(d=>[d.key,{id:d.key,name:d.name,type:'archive'}])
    ]);
    // Retain only ancestors / relations of the documents currently displayed.
    let changed=true;while(changed){changed=false;for(const e of data.relations){if(ids.has(e.target)&&!ids.has(e.source)){ids.add(e.source);changed=true;}}}
    let edges=data.relations.filter(e=>ids.has(e.source)&&ids.has(e.target));
    let nodes=[...byId.values(),...[...groups.values()].filter(n=>ids.has(n.id))];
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
  const api={statuses,pending,visible,graph,csv};root.atelierLibraryModel=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
