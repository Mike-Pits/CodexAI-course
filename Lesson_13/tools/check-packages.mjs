import {spawn,spawnSync} from 'node:child_process';
import {mkdtemp,symlink,writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const root=process.cwd(),results=[];
for(const kind of ['lite','pro']){
 const dir=await mkdtemp('/tmp/lesson12-package-');const zip=resolve(`Lesson_12_${kind==='lite'?'Lite':'Pro'}.zip`);
 const unpack=spawnSync('python3',['-m','zipfile','-e',zip,dir],{encoding:'utf8'});assert.equal(unpack.status,0,unpack.stderr);
 // Reuse the exact lockfile dependencies; no extra installation or network.
 await symlink(resolve('node_modules'),`${dir}/node_modules`,'dir');
 const port=kind==='lite'?3112:3113;
 const server=spawn(process.execPath,['shared/server.mjs',kind],{cwd:dir,env:{...process.env,PORT:String(port),EXCEL_MCP_COMMAND:resolve('../Lesson_09/.venv/bin/excel-mcp-server')},stdio:['ignore','pipe','pipe']});let log='';server.stdout.on('data',x=>log+=x);server.stderr.on('data',x=>log+=x);
 try{
  let response;for(let i=0;i<60;i++){try{response=await fetch(`http://127.0.0.1:${port}/api`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'state'})});break;}catch{await new Promise(r=>setTimeout(r,200));}}
  assert.ok(response,log);assert.equal(response.status,200,await response.clone().text());const s=await response.json();assert.equal(s.kind,kind);assert.equal(s.runs.length,0);if(kind==='lite')assert.equal(s.data.length,6);else{assert.equal(s.data.tasks.length,4);assert.equal(s.data.events.length,3);}
  const page=await fetch(`http://127.0.0.1:${port}/`);assert.equal(page.status,200);assert.match(await page.text(),/Подтвердить/);
  results.push({kind,passed:true,freshHistory:true,seedData:true,http:true,dependencies:'exact installed lockfile dependencies reused via temporary symlink'});console.log(kind+' clean archive startup passed');
 }finally{server.kill('SIGTERM');}
}
await writeFile(`${root}/package-verification.json`,JSON.stringify({passed:true,results},null,2));
