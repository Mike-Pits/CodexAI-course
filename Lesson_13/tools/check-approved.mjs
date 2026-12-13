import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {dispatchApprovedTool} from '../shared/approved-tools.mjs';
let invoked=false;await assert.rejects(()=>dispatchApprovedTool('save_approved_plan',{domain:{confirm:()=>{invoked=true;}},run:{id:'actual',status:'awaiting_confirmation',trace:[]},authorization:{planId:'wrong',approved:true}}),/Нет разрешения/);assert.equal(invoked,false);
for(const kind of (process.argv[2]?[process.argv[2]]:['lite','pro'])){
 const port=kind==='lite'?3012:3013;
 const api=async input=>{const r=await fetch(`http://127.0.0.1:${port}/api`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)});const out=await r.json();if(!r.ok)throw Error(out.error);return out;};
 await api({action:'reset'});const before=(await api({action:'state'})).data,{id}=await api({action:'run'});let s,r;
 for(let i=0;i<300;i++){s=await api({action:'state'});r=s.runs.find(r=>r.id===id);if(!['running','scheduled'].includes(r.status))break;await new Promise(r=>setTimeout(r,1000));}
 assert.equal(r.status,'awaiting_confirmation');assert.deepEqual(s.data,before);
 await api({action:'confirm',id});s=await api({action:'state'});r=s.runs.find(r=>r.id===id);assert.equal(r.status,'completed');const entry=r.trace.find(t=>t.tool==='save_approved_plan');assert.equal(entry.result.saved,true);assert.equal(entry.result.verification.passed,true);
 await api({action:'confirm',id});const again=await api({action:'state'});assert.deepEqual(again.data,s.data);assert.equal(again.runs.find(r=>r.id===id).trace.filter(t=>t.tool==='save_approved_plan').length,1);
 await writeFile(`${kind}/evidence/approval-tool.json`,JSON.stringify({passed:true,unauthorizedBlocked:true,...s},null,2));await api({action:'reset'});console.log(kind+' approved tool passed');
}
