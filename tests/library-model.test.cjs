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
