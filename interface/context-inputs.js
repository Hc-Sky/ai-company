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
      for(const doc of active.slice(-3)){const link=document.createElement('a');link.textContent=doc.name;link.href=href+'&doc='+encodeURIComponent(doc.id);link.title='Lire '+doc.name;host.append(link);}
    }catch(e){if(id===request){$('#context-panel').hidden=false;$('#context-feedback').textContent=e.message;}}
  }
  // Joindre sur place : la mission reste affichée, l'accord et les contrôles serveur sont les mêmes que dans la Bibliothèque.
  let picked=[],sending=false;const ids=new Map();
  function showPicked(){
    const host=$('#attach-list');host.replaceChildren();
    for(const f of picked){const row=document.createElement('p');row.textContent=f.name;host.append(row);}
    $('#attach-send').disabled=sending||!picked.length||!$('#attach-consent').checked;
  }
  function open(){
    const current=hooks.state();
    if(current.workspace&&current.workspace.status!=='draft'){hooks.notice('Cette mission est déjà confiée à l’équipe : ses documents sont figés. Pour ajouter un fichier, faites une nouvelle demande.');return;}
    picked=[];$('#attach-files').value='';$('#attach-consent').checked=false;$('#attach-feedback').textContent='';showPicked();$('#attach-dialog').showModal();
  }
  async function send(){
    if(sending||!picked.length||!$('#attach-consent').checked)return;
    if(picked.some(f=>f.size>8*1024*1024)){$('#attach-feedback').textContent='Un fichier dépasse 8 Mio. Retirez-le avant l’ajout.';return;}
    sending=true;showPicked();let done=0;
    try{
      if(!hooks.state().cid)await hooks.ensure();
      const cid=hooks.state().cid;
      for(const file of picked){
        if(!ids.has(file))ids.set(file,crypto.randomUUID());
        $('#attach-feedback').textContent='Lecture de '+file.name+'…';
        const {workspace}=await hooks.api('/assistant/'+cid);
        const query=new URLSearchParams({revision:workspace.revision,request_id:ids.get(file),filename:file.name,non_confidential:'true'});
        await hooks.api('/assistant/'+cid+'/context/file?'+query,{method:'POST',body:file,headers:{'Content-Type':'application/octet-stream'}});done++;
      }
      await hooks.changed();$('#attach-dialog').close();
      hooks.notice(done>1?done+' fichiers ajoutés au dossier.':'Fichier ajouté au dossier.');
    }catch(e){$('#attach-feedback').textContent=e.message;if(done){picked=picked.slice(done);await hooks.changed().catch(()=>{});}}
    finally{sending=false;showPicked();}
  }
  function bind(){
    $('#attach-files').onchange=e=>{picked=[...e.target.files];showPicked();};
    $('#attach-consent').onchange=showPicked;$('#attach-send').onclick=send;
    $('#attach-cancel').onclick=()=>{if(!sending)$('#attach-dialog').close();};
    $('#attach-dialog').addEventListener('cancel',e=>{if(sending)e.preventDefault();});
    $('#context-add-library').onclick=e=>{e.preventDefault();open();};
  }
  return {init:options=>{hooks=options;bind();},load,reset,controls,open,get dirty(){return false;}};
})();
