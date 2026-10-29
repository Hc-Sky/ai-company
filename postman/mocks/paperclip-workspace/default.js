/* Local contract subset used by coordination.portal.create/native_issue.
 * Test data only. Unknown operations are deliberately unsupported (501).
 */
const http=require('http');
const key='paperclip-workspace.state';
http.createServer(async(req,res)=>{
  const reply=(code,value)=>{res.writeHead(code,{'Content-Type':'application/json'});res.end(JSON.stringify(value));};
  const state=await pm.state.get(key)||{posts:0,issue:null,fail:false};
  if(req.url==='/_reset'&&req.method==='POST'){await pm.state.set(key,{posts:0,issue:null,fail:!!req.body?.fail});return reply(200,{reset:true});}
  if(req.url==='/_stats')return reply(200,state);
  if(req.method==='POST'&&req.url==='/api/companies/company/issues'){
    const body=req.body;
    if(!body||body.projectId!=='inbox'||typeof body.title!=='string'||typeof body.description!=='string'||body.status!=='backlog'||body.assigneeUserId!=='local-board')return reply(422,{error:'Submission contract mismatch'});
    state.posts++;state.issue={...body,id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',identifier:'LAB-SIMULATION',companyId:'company',parentId:null,updatedAt:'2026-10-28T15:00:00Z'};await pm.state.set(key,state);
    return reply(state.fail?503:200,state.fail?{error:'Response lost after creation'}:state.issue);
  }
  if(req.method==='GET'&&req.url==='/api/issues/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')return reply(state.issue?200:404,state.issue||{error:'Not found'});
  reply(501,{error:'Outside the tested Paperclip subset'});
}).listen(process.env.PORT||4490);
