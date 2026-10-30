/* Compact mission gateway to the common visual library. */
window.atelierContext=(()=>{
  let hooks=null,owner=null,request=0;
  const $=s=>document.querySelector(s);
  function controls(){}
  function reset(){$('#library-nav').href='/atelier/bibliotheque';owner=null;request++;$('#context-panel').hidden=true;$('#context-quick-docs').replaceChildren();$('#context-feedback').textContent='';}
  async function load(){
    const current=hooks.state();if(!current.cid||!current.workspace)return;owner=current.cid;const id=++request;
    const href='/atelier/bibliotheque?'+new URLSearchParams({context:current.context,dossier:owner});
    for(const name of ['context-open-library','library-nav'])$('#'+name).href=href;$('#context-add-library').href=href+'&ajouter=1';
    try{
      const value=await hooks.api('/assistant/'+owner+'/context');if(id!==request||hooks.state().cid!==owner)return;
      $('#context-panel').hidden=false;$('#context-feedback').textContent='';
      const active=value.documents.filter(d=>d.active),pending=active.filter(d=>!['ready','partial'].includes(d.status));
      $('#context-scope').textContent=value.editable?'Sources et apports, réunis au même endroit.':'Les entrées confiées à l’équipe restent consultables.';
      $('#context-counts').textContent=value.available.length+' sources de l’activité · '+active.length+' apport'+(active.length>1?'s':'')+(pending.length?' · '+pending.length+' à compléter':'');
      const host=$('#context-quick-docs');host.replaceChildren();
      for(const doc of active.slice(-3)){const link=document.createElement('a');link.textContent=(doc.status==='ready'?'▤ ':'◷ ')+doc.name;link.href=href+'&doc='+encodeURIComponent(doc.id);link.title='Lire '+doc.name;host.append(link);}
    }catch(e){if(id===request){$('#context-panel').hidden=false;$('#context-feedback').textContent=e.message;}}
  }
  return {init:options=>{hooks=options;},load,reset,controls,get dirty(){return false;}};
})();
