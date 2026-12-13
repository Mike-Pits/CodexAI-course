import {readFile,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const read=async n=>JSON.parse(await readFile(`pro/evidence/${n}.json`,'utf8'));
const initial=(await read('confirm-before')).data;
function check(before,after,run){
 assert.deepEqual(after.tasks,before.tasks);assert.deepEqual(after.events.filter(e=>e.fixed),before.events.filter(e=>e.fixed));
 assert.equal(new Set(after.events.map(e=>e.id)).size,after.events.length);
 const taskEvents=after.events.filter(e=>!e.fixed);assert.equal(new Set(taskEvents.map(e=>e.taskId)).size,taskEvents.length);
 for(const p of run.proposal.placements)assert.ok(taskEvents.some(e=>e.taskId===p.taskId&&e.start===p.start&&e.end===p.end));
 assert.equal(taskEvents.length,run.proposal.placements.length);
 const m=t=>+t.slice(0,2)*60 + +t.slice(3);
 for(const e of taskEvents){const t=after.tasks.find(t=>t.id===e.taskId);assert.ok(t);assert.equal(m(e.end)-m(e.start),t.duration);assert.ok(e.start>='09:00'&&e.end<='18:00'&&e.end<=t.deadline);}
 const sorted=after.events.slice().sort((a,b)=>a.start.localeCompare(b.start));for(let i=1;i<sorted.length;i++)assert.ok(sorted[i-1].end<=sorted[i].start);
 assert.deepEqual([...taskEvents.map(e=>e.taskId),...run.proposal.unplaced.map(u=>u.taskId)].sort((a,b)=>a-b),after.tasks.map(t=>t.id).sort((a,b)=>a-b));
}
for(const name of ['confirm','urgent','schedule']){const before=await read(name==='urgent'?'urgent':name+'-before'),after=await read(name+'-after');check(before.data,after.data,after.runs.at(-1));}
assert.deepEqual((await read('reject')).data,initial);assert.deepEqual((await read('limit')).data,initial);
const urgent=await read('urgent');assert.equal(urgent.runs.at(-1).proposal.unplaced.length,0);assert.equal(urgent.data.tasks.length,5);
const overload=await read('overload');assert.equal(overload.data.tasks.reduce((n,t)=>n+t.duration,0),420);assert.ok(overload.runs.at(-1).proposal.unplaced.length);assert.equal(overload.data.events.filter(e=>!e.fixed).length,4);
const schedule=await read('schedule-before'),r=schedule.runs.at(-1);assert.ok(Number.isFinite(Date.parse(r.startedAt)));assert.ok(Date.parse(r.startedAt)>=Date.parse(r.scheduledAt));assert.equal(r.trace.filter(t=>t.step===1).length,1);assert.equal(r.status,'awaiting_confirmation');
await writeFile('pro/evidence/independent-check.json',JSON.stringify({passed:true,checks:['Fixed events and all task fields unchanged','Approved placements match saved events','No duplicate event IDs or task IDs','No overlaps','Durations, deadlines and working hours','Every task accounted for','Rejection and limit unchanged','All 5 tasks fit urgent scenario','420 minutes overload reported','Scheduled start after requested time exactly once']},null,2));console.log('Independent Pro evidence passed');
