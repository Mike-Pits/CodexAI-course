import http from 'node:http';
import {readFile} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';
import {store} from './store.mjs';
import {dispatchApprovedTool} from './approved-tools.mjs';
import {runAgent} from './agent.mjs';
const kind=process.argv[2]||'lite';if(!['lite','pro'].includes(kind))throw new Error('lite or pro');
process.env.EXCEL_MCP_COMMAND ||= new URL('../../Lesson_09/.venv/bin/excel-mcp-server',import.meta.url).pathname;
process.env.LLM_BASE_URL ||= 'http://127.0.0.1:11434/v1';process.env.LLM_API_KEY ||= 'ollama';process.env.LLM_MODEL ||= 'qwen3:8b';if(process.env.LLM_BASE_URL==='http://127.0.0.1:11434/v1'&&process.env.LLM_MODEL.startsWith('qwen3'))process.env.LLM_REASONING_EFFORT ||= 'none';
const domain=await import(`../${kind}/domain.mjs`),db=store(`${kind}/data/runtime.sqlite`);
const runs=db.get('runs',[]);let busy=false;
for(const r of runs)if(r.status==='running'){r.status='error';r.error='Приложение было остановлено во время анализа. Запустите анализ заново.';}
const persist=()=>db.set('runs',runs);persist();
function start(run){run.startedAt=new Date().toISOString();run.status='running';persist();busy=true;runAgent({system:domain.system,message:run.message,tools:domain.tools,execute:(n,a)=>domain.execute(n,a,run),limit:run.limit,run,persist}).finally(()=>{busy=false;persist();});}
setInterval(()=>{const tick=queue.then(()=>{if(busy)return;const r=runs.find(x=>x.status==='scheduled'&&Date.parse(x.scheduledAt)<=Date.now());if(r)start(r);});queue=tick.catch(()=>{});},500).unref();
let queue=Promise.resolve();
async function action(input){
 if(input.action==='evidence'){if(typeof input.name!=='string'||! /^[a-z-]+$/.test(input.name))throw new Error('Недопустимый файл');return JSON.parse(await readFile(`${kind}/evidence/${input.name}.json`,'utf8'));}
 if(input.action==='state')return {title:domain.title,kind,data:await domain.snapshot(),runs,defaultMessage:domain.defaultMessage};
 if(busy)throw new Error('Дождитесь завершения агента');
 if(input.action==='reset'){if(runs.some(r=>['scheduled','awaiting_confirmation'].includes(r.status)))for(const r of runs)if(['scheduled','awaiting_confirmation'].includes(r.status))r.status='rejected';await domain.reset();persist();return {ok:true};}
 if(input.action==='addTask'){if(kind!=='pro')throw new Error('Недоступно');domain.addTask(input);return {ok:true};}
 if(input.action==='run'){
 const limit=Number(input.limit??10);if(!Number.isInteger(limit)||limit<1||limit>30)throw new Error('Лимит: 1–30');
 const r={id:randomUUID(),createdAt:new Date().toISOString(),status:'scheduled',message:String(input.message||domain.defaultMessage).slice(0,8000),limit,steps:0,trace:[]};
 if(input.scheduledAt){if(!Number.isFinite(Date.parse(input.scheduledAt))||Date.parse(input.scheduledAt)<=Date.now())throw new Error('Укажите будущее время');r.scheduledAt=input.scheduledAt;r.scheduled=true;}
 runs.push(r);persist();if(!input.scheduledAt)start(r);return {id:r.id};
 }
 const r=runs.find(x=>x.id===input.id);if(!r)throw new Error('Запуск не найден');
 if(input.action==='confirm'&&r.status==='completed')return {ok:true,idempotent:true};
 if(!['confirm','reject'].includes(input.action)||r.status!=='awaiting_confirmation')throw new Error('Нет плана, ожидающего решения');
 if(input.action==='reject'){r.status='rejected';persist();return {ok:true};}
 try{await dispatchApprovedTool('save_approved_plan',{domain,run:r,authorization:{planId:r.id,approved:true}});r.status='completed';r.report='Изменения сохранены и проверены повторным чтением.';}catch(e){r.status='error';r.error=e.message;r.report=r.applied?.length?`Сохранено операций: ${r.applied.length}. Итоговая проверка не завершена. Прочитайте актуальные данные перед повторным анализом.`:'План не сохранён или сохранение не подтверждено проверкой. Смотрите журнал.';throw e;}finally{persist();}return {ok:true};
}
const server=http.createServer(async(req,res)=>{try{
 if(req.method==='GET'&&(req.url==='/'||req.url.startsWith('/?'))){res.setHeader('Content-Type','text/html; charset=utf-8');return res.end(await readFile(new URL('./ui.html',import.meta.url)));}
 if(req.method!=='POST'||req.url!=='/api'){res.writeHead(404);return res.end();}
 if(req.headers.origin&&req.headers.origin!==`http://${req.headers.host}`)throw new Error('Недопустимый origin');
 let body='';for await(const chunk of req){body+=chunk;if(body.length>32000)throw new Error('Слишком большой запрос');}
 const input=JSON.parse(body);const task=queue.then(()=>action(input));queue=task.catch(()=>{});const result=await task;
 res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(result));
 }catch(e){res.writeHead(400,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify({error:e.message}));}});
const port=Number(process.env.PORT||(kind==='lite'?3012:3013));server.listen(port,'127.0.0.1',()=>console.log(`${kind}: http://127.0.0.1:${port}`));
