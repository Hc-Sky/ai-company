/* Dossier context component. Server receipts, no model call or implicit global memory. */
window.atelierContext=(()=>{
  const labels={ready:'Texte disponible',partial:'Lecture partielle',reference:'Image à décrire',needs_transcription:'Texte à fournir',rejected:'Non exploitable',link_pending:'Lien à consulter'};
  let hooks,state=null,owner=null,pending=new Map(),dirty=false,loading=false;
  const $=s=>document.querySelector(s);
  function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
  function mark(value){dirty=value;controls();hooks?.controls();}
  function controls(){
    if(!hooks)return;const s=hooks.state();const disabled=s.busy||s.dirty||loading||!state?.editable;
    for(const n of $('#context-form').querySelectorAll('input,textarea,select,button'))n.disabled=disabled;
    for(const n of $('#context-list').querySelectorAll('button'))n.disabled=s.busy||s.dirty||loading;
    $('#context-submit').disabled=disabled||!$('#context-allowed').checked;
  }
  function reset(){state=null;owner=null;loading=false;pending.clear();mark(false);$('#context-form').reset();$('#context-feedback').textContent='';$('#context-list').replaceChildren();$('#context-panel').hidden=true;mode();}
  function mode(){const type=$('#context-type').value;for(const key of ['text','file','link'])$('#context-'+key+'-field').hidden=type!==key;$('#context-title-field').hidden=type==='file';$('#context-content').required=type==='text';$('#context-url').required=type==='link';$('#context-title').required=type!=='file';$('#context-files').required=type==='file';}
  async function load(){
    const s=hooks.state();if(!s.cid||!s.workspace)return;const cid=s.cid;owner=cid;loading=true;controls();
    try{const fresh=await hooks.api('/assistant/'+cid+'/context');if(hooks.state().cid!==cid)return;state=fresh;render();}
    catch(e){if(hooks.state().cid===cid){$('#context-panel').hidden=false;$('#context-feedback').textContent=e.message;}}
    finally{if(hooks.state().cid===cid){loading=false;controls();}}
  }
  function render(){
    $('#context-panel').hidden=!state;$('#context-form').hidden=!state?.editable;
    if(!state)return;$('#context-scope').textContent=state.editable?'Conservé dans ce dossier · aucune indexation globale':'Entrées figées pour la mission · consultation seule';
    const available=$('#context-known');available.replaceChildren();const summary=node('summary',state.available.length+' documents déjà disponibles pour cette activité');available.append(summary);
    for(const doc of state.available)available.append(node('p',doc.id+' · '+(doc.url||'Document local')+' · '+(doc.date||'date inconnue').slice(0,10),'note'));
    const list=$('#context-list');list.replaceChildren();
    if(!state.documents.length)list.append(node('p','Ajoutez seulement ce qui manque à votre besoin. Les documents disponibles ci-dessus restent utilisables.','note'));
    for(const doc of state.documents){
      const batch=state.receipts.find(r=>r.entries.some(e=>e.id===doc.id));
      const card=node('article',undefined,'context-receipt'+(!doc.active?' excluded':''));const top=node('div',undefined,'context-receipt-top');top.append(node('strong',doc.name),node('span',doc.active?labels[doc.status]:'Écarté du cadrage','context-status '+doc.status));card.append(top,node('p',doc.reason),node('small',(batch&&batch.name!==doc.name?'Depuis '+batch.name+' · ':'')+new Date(doc.created).toLocaleString('fr-FR')+' · '+doc.characters.toLocaleString('fr-FR')+' caractères · '+doc.id));
      if(doc.url){const link=node('a',doc.url);link.href=doc.url;link.target='_blank';link.rel='noopener noreferrer';card.append(link);}
      if(doc.characters){const details=node('details');details.append(node('summary','Voir le texte réellement extrait'));details.ontoggle=async()=>{if(!details.open||details.dataset.loaded)return;try{const cid=owner;const result=await hooks.api('/assistant/'+cid+'/context/'+doc.id);if(hooks.state().cid!==cid)return;details.append(node('pre',result.text));details.dataset.loaded='true';}catch(e){details.append(node('p',e.message));}};card.append(details);}
      if(state.editable){const button=node('button',doc.active?'Écarter cette pièce':'Réintégrer cette pièce','text-button');button.type='button';button.onclick=async()=>{
        const s=hooks.state();if(s.busy||s.dirty||loading)return;hooks.busy(true);try{await hooks.api('/assistant/'+s.cid+'/context/'+doc.id,{method:'PATCH',body:JSON.stringify({revision:s.workspace.revision,active:!doc.active})});await hooks.changed();await load();$('#context-feedback').textContent=doc.active?'Pièce écartée du cadrage. Son original est conservé.':'Pièce réintégrée.';}catch(e){$('#context-feedback').textContent=e.message;}finally{hooks.busy(false);}};card.append(button);}
      list.append(card);
    }controls();
  }
  async function submit(event){
    event.preventDefault();const s=hooks.state();if(s.busy||s.dirty||!state?.editable||!$('#context-allowed').checked)return;
    const kind=$('#context-type').value;const files=[...$('#context-files').files];const title=$('#context-title').value;const text=$('#context-content').value;const url=$('#context-url').value;
    if(kind==='file'&&files.some(f=>f.size>8*1024*1024)){$('#context-feedback').textContent='Un fichier dépasse 8 Mio. Aucun fichier de cette sélection n’a été envoyé.';return;}
    hooks.busy(true);let sent=0,pieces=0,unread=0;const batch=kind==='file'?files:[null];
    try{
      for(const file of batch){
        const signature=kind==='file'?file:JSON.stringify({kind,title,text,url});if(!pending.has(signature))pending.set(signature,crypto.randomUUID());const id=pending.get(signature);const revision=hooks.state().workspace.revision;
        $('#context-feedback').textContent='Lecture de '+(file?.name||title)+'… Aucun modèle appelé.';
        let receipt;
        if(file){const query=new URLSearchParams({revision,request_id:id,filename:file.name,non_confidential:'true'});receipt=await hooks.api('/assistant/'+s.cid+'/context/file?'+query,{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});}
        else receipt=await hooks.api('/assistant/'+s.cid+'/context/'+kind,{method:'POST',body:JSON.stringify({revision,request_id:id,title,...(kind==='text'?{text}:{url}),non_confidential:true})});
        sent++;await hooks.changed();await load();
        pieces+=receipt.entries.length;unread+=receipt.entries.filter(e=>!['ready','partial'].includes(e.status)).length;
        $('#context-feedback').textContent=sent+' envoi(s) confirmé(s) · '+pieces+' pièce(s). '+(unread?unread+' pièce(s) à consulter ou à compléter ; voir le détail ci-dessus.':'Les textes extraits sont disponibles ci-dessus.');
      }
      $('#context-form').reset();mode();pending.clear();mark(false);
    }catch(e){$('#context-feedback').textContent=(sent?sent+' fichier(s) déjà reçu(s). ':'')+e.message+' Vos champs sont conservés ; réessayez le même envoi après actualisation.';}
    finally{hooks.busy(false);}
  }
  function init(options){hooks=options;$('#context-type').onchange=()=>{mode();mark(true);};$('#context-form').addEventListener('input',()=>mark(true));$('#context-form').onsubmit=submit;$('#context-cancel').onclick=()=>{if(hooks.state().busy)return;$('#context-form').reset();pending.clear();mode();mark(false);$('#context-feedback').textContent='Champs vidés. Les apports déjà reçus restent dans le dossier.';};mode();}
  return {init,load,reset,controls,get dirty(){return dirty;}};
})();
