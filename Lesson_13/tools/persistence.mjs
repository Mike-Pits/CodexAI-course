import {readFile,writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const mode=process.argv[2];
for(const kind of (process.argv[3]?[process.argv[3]]:['lite','pro'])){
 const port=kind==='lite'?3012:3013;const res=await fetch(`http://127.0.0.1:${port}/api`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'state'})});if(!res.ok)throw Error('state error');const s=await res.json();
 const value={data:s.data,runs:s.runs.map(r=>({id:r.id,status:r.status,steps:r.steps,scheduledAt:r.scheduledAt}))};
 if(mode==='save')await writeFile(`${kind}/evidence/before-restart.json`,JSON.stringify(value,null,2));
 else{assert.deepEqual(JSON.parse(JSON.stringify(value)),JSON.parse(await readFile(`${kind}/evidence/before-restart.json`,'utf8')));await writeFile(`${kind}/evidence/persistence.json`,JSON.stringify({passed:true,checks:['Data identical after process restart','Run IDs, statuses, step counts and scheduled times persisted']},null,2));console.log(kind+' persistence passed');}
}
