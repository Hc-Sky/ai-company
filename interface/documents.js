/* Shared safe documentary renderer: no model-generated HTML. */
(()=>{
'use strict';
function el(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;}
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
  const actions=el('div','result-tools');const read=el('button','secondary','Lecture confortable ↗');read.type='button';read.addEventListener('click',()=>(document.querySelector('.bureau-assistant')||document.querySelector('.workspace')).classList.toggle('expanded'));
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
window.atelierDocuments={markdown,resultView};
})();
