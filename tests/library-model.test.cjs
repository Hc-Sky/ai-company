const {test}=require('node:test');const assert=require('node:assert/strict');
const model=require('../interface/library-model.js');
test('quoted CSV stays a table, including multiline cells and escaped quotes',()=>{
  const parsed=model.csv('nom;texte\r\nA;"Ligne 1\nLigne 2"\r\nB;"Un ""mot"""');
  assert.deepEqual(parsed.rows,[['nom','texte'],['A','Ligne 1\nLigne 2'],['B','Un "mot"']]);assert.equal(parsed.unclosedQuote,false);
});
test('large tables disclose their preview limit',()=>{const result=model.csv('x\n'+Array(250).fill('1').join('\n'));assert.equal(result.rows.length,200);assert.equal(result.truncated,true);});
test('filter status does not mix excluded files with missing active inputs',()=>{
  const docs=[{name:'Offres',active:true,status:'ready'},{name:'Scan',active:true,status:'needs_transcription'},{name:'Ancien',active:false,status:'needs_transcription'}];
  assert.deepEqual(model.visible(docs,{filter:'pending'}).map(d=>d.name),['Scan']);assert.equal(model.visible(docs,{query:'oFFres'}).length,1);
});
test('graph retains known provenance, never invents relations between notes',()=>{
  const source={key:'doc:a',name:'A'},target={key:'doc:b',name:'B'};
  const data={context:'lab',context_name:'Laboratoire',dossiers:[{id:'one',title:'Dossier'}],archives:[],relations:[{source:'context:lab',target:'dossier:one',type:'dossier'},{source:'dossier:one',target:'doc:a',type:'uploaded'},{source:'dossier:one',target:'doc:b',type:'uploaded'}]};
  const graph=model.graph(data,[source]);assert.equal(graph.nodes.length,3);assert.equal(graph.edges.length,2);assert.equal(graph.nodes.some(n=>n.id==='doc:b'),false);
  const local=model.graph(data,[source,target],'doc:a');assert.equal(local.nodes.length,2);assert.equal(local.edges.length,1);
});
test('a dragged anchor stays under the pointer while a connected neighbour follows',()=>{
  const a={id:'a',x:0,y:0},b={id:'b',x:120,y:0};
  const physics=model.motion([a,b],[{source:'a',target:'b'}]);
  a.fx=250;a.fy=50;a.x=250;a.y=50;
  for(let i=0;i<40;i++)physics.step(.8);
  assert.equal(a.x,250);assert.equal(a.y,50);assert.ok(b.x>120);assert.ok(b.y>0);
});
test('release settles finitely and pinned nodes do not drift',()=>{
  const nodes=[{id:'a',x:0,y:0,fx:0,fy:0},{id:'b',x:300,y:0},{id:'c',x:0,y:0}];
  const physics=model.motion(nodes,[{source:'a',target:'b'},{source:'b',target:'c'}]);
  physics.spacing=1.4;
  for(let i=0;i<600;i++)physics.step(Math.pow(.964,i));
  assert.equal(nodes[0].x,0);assert.equal(nodes[0].y,0);
  assert.ok(nodes.every(n=>Number.isFinite(n.x)&&Number.isFinite(n.y)&&Math.abs(n.x)<2000&&Math.abs(n.y)<2000));
  assert.ok(nodes.every(n=>Math.hypot(n.vx,n.vy)<.001));
});
test('zoom is anchored at the pointer and remains bounded',()=>{
  const camera={k:1.3,tx:80,ty:-20},point={x:320,y:190};const after=model.zoomAt(camera,point,1.4);
  assert.ok(Math.abs((point.x-camera.tx)/camera.k-(point.x-after.tx)/after.k)<1e-9);
  assert.ok(Math.abs((point.y-camera.ty)/camera.k-(point.y-after.ty)/after.k)<1e-9);
  assert.equal(model.zoomAt(camera,point,100).k,6);assert.equal(model.zoomAt(camera,point,.0001).k,.25);
});

test('les dossiers d’essai et leurs pièces sortent de la vue quotidienne, sans perdre le reste',()=>{
  const data={context:'x',dossiers:[{id:'a',title:'Recette — apports'},{id:'b',title:'Vrai dossier'}],documents:[{key:'1',dossier:'a'},{key:'2',dossier:'b'},{key:'3',dossier:null}]};
  const shown=model.withoutTestDossiers(data);
  assert.deepEqual(shown.dossiers.map(d=>d.id),['b']);
  assert.deepEqual(shown.documents.map(d=>d.key),['2','3']);
  assert.equal(data.dossiers.length,2);
});

test('le graphe ne garde aucun lien vers un dossier d’essai masqué',()=>{
  const data={context:'x',context_name:'X',dossiers:[{id:'a',title:'Recette — essai'}],archives:[],documents:[{key:'doc',name:'Source',dossier:null,active:true,status:'ready'}],
    relations:[{source:'dossier:a',target:'doc'},{source:'catalogue:x',target:'doc'}]};
  const shown=model.withoutTestDossiers(data);
  assert.deepEqual(shown.relations,[{source:'catalogue:x',target:'doc'}]);
  const drawn=model.graph(shown,shown.documents);
  const ids=new Set(drawn.nodes.map(n=>n.id));
  for(const e of drawn.edges)assert.ok(ids.has(e.source)&&ids.has(e.target));
});

test('un lien sans extrémité connue n’est jamais dessiné',()=>{
  const drawn=model.graph({context:'x',context_name:'X',dossiers:[],archives:[],relations:[{source:'inconnu',target:'doc'}]},[{key:'doc',name:'Source'}]);
  assert.equal(drawn.edges.length,0);
});

test('une conversation vide sans document est masquée, pas celle qui a des pièces',()=>{
  const data={dossiers:[{id:'a',title:'Nouvelle conversation'},{id:'b',title:'Nouvelle conversation'}],documents:[{key:'1',dossier:'b'}],archives:[],relations:[]};
  assert.deepEqual(model.withoutTestDossiers(data).dossiers.map(d=>d.id),['b']);
});
test('each shelf only holds its own origin and agent documents are never pending inputs',()=>{
  const docs=[{name:'A',origin:'dossier',active:true,status:'ready'},{name:'B',origin:'mission',active:true,status:'unreviewed'},{name:'C',origin:'catalogue',active:true,status:'ready'}];
  for(const [filter,name] of [['dossier','A'],['mission','B'],['catalogue','C']])assert.deepEqual(model.visible(docs,{filter}).map(d=>d.name),[name]);
  assert.equal(model.visible(docs,{filter:'pending'}).length,0);assert.equal(model.shelves.length,3);
});
