import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {snapshot,reset,addTask,confirm,execute,initial} from './domain.mjs';
import {suggest} from './planner.mjs';
const original=await snapshot(),checks=[];
// Execute only when the server is idle; these are isolated local seed-data checks.
await reset();
const baseline=await snapshot(),proposal=suggest(baseline),run={baseline,proposal,trace:[]};
addTask({name:'Проверка устаревшего предложения',duration:15,priority:'Средний',deadline:'18:00'});
const changed=await snapshot();await assert.rejects(()=>confirm(run),/изменились/);assert.deepEqual(await snapshot(),changed);checks.push('Stale proposal rejected without calendar write');
await reset();await confirm({baseline:await snapshot(),proposal,trace:[]});
const before=await snapshot(),scheduled={scheduled:true,status:'running',trace:[]};
await execute('get_tasks',{},scheduled);await execute('read_calendar',{},scheduled);const candidate=await execute('suggest_plan',{},scheduled);
await execute('check_intervals',candidate,scheduled);
// Deliberately reorder JSON keys; this must represent the exact same plan.
await execute('prepare_plan',{explanation:candidate.explanation,unplaced:candidate.unplaced,placements:candidate.placements},scheduled);
assert.equal(scheduled.status,'completed');assert.equal(scheduled.report,'План актуален, перепланирование не требуется');assert.deepEqual(await snapshot(),before);checks.push('Unchanged scheduled plan reports current, no write');checks.push('Reordered JSON keys accepted for same verified plan');
await reset();assert.deepEqual(await snapshot(),initial);
await writeFile('pro/evidence/guards.json',JSON.stringify({passed:true,checks,unchangedReport:scheduled.report,restored:true},null,2));console.log('Pro guards passed');
