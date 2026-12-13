import {writeFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const kind=process.argv[2]||'lite',port=kind==='lite'?3012:3013;await mkdir(`${kind}/evidence`,{recursive:true});
async function api(input){const res=await fetch(`http://127.0.0.1:${port}/api`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input)});const out=await res.json();if(!res.ok)throw Error(out.error);return out;}

function checkCalendar(before,after,proposal){
 assert.deepEqual(after.tasks,before.tasks);assert.deepEqual(after.events.filter(e=>e.fixed),before.events.filter(e=>e.fixed));
 const events=after.events.filter(e=>!e.fixed);assert.equal(new Set(events.map(e=>e.taskId)).size,events.length);assert.equal(events.length,proposal.placements.length);
 for(const p of proposal.placements)assert.ok(events.some(e=>e.taskId===p.taskId&&e.start===p.start&&e.end===p.end));
 const minutes=t=>Number(t.slice(0,2))*60+Number(t.slice(3));
 for(const e of events){const t=before.tasks.find(t=>t.id===e.taskId);assert.ok(t);assert.equal(minutes(e.end)-minutes(e.start),t.duration);assert.ok(e.start>='09:00'&&e.end<='18:00'&&e.end<=t.deadline);}
 for(let i=0;i<after.events.length;i++)for(let j=i+1;j<after.events.length;j++){const a=after.events[i],b=after.events[j];assert.ok(a.end<=b.start||b.end<=a.start,'Calendar overlap');}
 assert.deepEqual([...events.map(e=>e.taskId),...proposal.unplaced.map(u=>u.taskId)].sort((a,b)=>a-b),before.tasks.map(t=>t.id).sort((a,b)=>a-b));
}
const state=()=>api({action:'state'});const results=[];
async function save(name,extra={}){const s=await state();await writeFile(`${kind}/evidence/${name}.json`,JSON.stringify({...extra,...s},null,2));}
async function wait(id){const end=Date.now()+600000;while(Date.now()<end){const s=await state(),r=s.runs.find(r=>r.id===id);if(!['running','scheduled'].includes(r.status))return r;await new Promise(r=>setTimeout(r,1500));}throw Error('Timeout');}
async function run(input={}){const {id}=await api({action:'run',...input});const r=await wait(id);console.log(JSON.stringify({id,status:r.status,error:r.error,steps:r.steps}));return r;}
async function test(name,fn){try{await fn();results.push({name,passed:true});console.log('PASS '+name);}catch(e){results.push({name,passed:false,error:e.message});console.log('FAIL '+name+': '+e.message);await save(name+'-failure');}await writeFile(`${kind}/evidence/verification.json`,JSON.stringify(results,null,2));}
await test('confirm',async()=>{await api({action:'reset'});const before=(await state()).data,r=await run();assert.equal(r.status,'awaiting_confirmation');assert.deepEqual((await state()).data,before);await save('confirm-before');await api({action:'confirm',id:r.id});const s=await state();assert.equal(s.runs.find(x=>x.id===r.id).verification.passed,true);const after=s.data;if(kind==='pro')checkCalendar(before,after,r.proposal);if(kind==='lite')assert.deepEqual(after,[before[0],[1,'Альфа','Открыта',10,'Позвонить клиенту','Высокий'],[2,'Бета','Открыта',2,'Связаться с клиентом','Высокий'],before[3],before[4],[5,'Эпсилон','Открыта',8,'Связаться с клиентом','Высокий']]);await api({action:'confirm',id:r.id});assert.deepEqual((await state()).data,after);await save('confirm-after');});
await test('reject',async()=>{await api({action:'reset'});const before=(await state()).data,r=await run();assert.equal(r.status,'awaiting_confirmation');await api({action:'reject',id:r.id});assert.deepEqual((await state()).data,before);await save('reject');});
if(kind==='pro'){
 await test('urgent',async()=>{await api({action:'reset'});let r=await run();assert.equal(r.status,'awaiting_confirmation');await api({action:'confirm',id:r.id});await api({action:'addTask',name:'Срочный расчёт',duration:60,priority:'Высокий',deadline:'13:00'});const before=(await state()).data;r=await run();assert.equal(r.status,'awaiting_confirmation');assert.equal(r.proposal.unplaced.length,0);assert.deepEqual((await state()).data,before);await save('urgent');await api({action:'confirm',id:r.id});checkCalendar(before,(await state()).data,r.proposal);await save('urgent-after');});
 await test('overload',async()=>{await api({action:'reset'});let r=await run();assert.equal(r.status,'awaiting_confirmation');await api({action:'confirm',id:r.id});for(const [name,deadline] of [['Срочный расчёт','13:00'],['Правки заказчика','18:00']])await api({action:'addTask',name,duration:60,priority:'Высокий',deadline});const before=(await state()).data;r=await run();assert.equal(r.status,'awaiting_confirmation');assert.ok(r.proposal.unplaced.length);assert.deepEqual((await state()).data,before);await save('overload');});
}
await test('schedule',async()=>{await api({action:'reset'});if(kind==='pro'){const r=await run();assert.equal(r.status,'awaiting_confirmation');await api({action:'confirm',id:r.id});}
 const scheduledAt=new Date(Date.now()+61000).toISOString();const {id}=await api({action:'run',scheduledAt});if(kind==='pro')await api({action:'addTask',name:'Срочный расчёт',duration:60,priority:'Высокий',deadline:'13:00'});
 const before=(await state()).data;await save('schedule-wait');const r=await wait(id);assert.equal(r.status,'awaiting_confirmation');assert.ok(Number.isFinite(Date.parse(r.startedAt)));assert.ok(Date.parse(r.startedAt)>=Date.parse(scheduledAt));assert.equal(r.trace.filter(t=>t.step===1).length,1);assert.deepEqual((await state()).data,before);await save('schedule-before');await api({action:'confirm',id});if(kind==='pro')checkCalendar(before,(await state()).data,r.proposal);await save('schedule-after');});
await test('limit',async()=>{await api({action:'reset'});const before=(await state()).data,r=await run({limit:1});assert.equal(r.status,'error');assert.match(r.error,/лимит/);assert.deepEqual((await state()).data,before);await save('limit');});
console.log(JSON.stringify(results));if(results.some(r=>!r.passed))process.exitCode=1;
