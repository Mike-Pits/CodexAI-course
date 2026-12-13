import {resolve} from 'node:path';
import {connect,call,content} from '../shared/legacy.mjs';
import {fn,invalid} from '../shared/agent.mjs';
export const title='Сделки · Excel MCP';
export const file=resolve('lite/data/requests.xlsx'),sheet='Сделки';
export const initial=[['ID','Сделка','Статус','Дней без контакта','Следующий шаг','Приоритет'],[1,'Альфа','Открыта',10,'Позвонить клиенту','Обычный'],[2,'Бета','Открыта',2,null,'Обычный'],[3,'Гамма','Открыта',3,'Отправить предложение','Обычный'],[4,'Дельта','Закрыта',20,null,'Обычный'],[5,'Эпсилон','Открыта',8,null,'Обычный']];
async function using(work){const c=await connect('excel',{directory:resolve('lite/data')});try{return await work(c);}finally{await c.close();}}
async function invoke(c,name,args,trace){return call(c,name,{path:file,...args},trace);}
async function read(c,trace){return JSON.parse(content(await invoke(c,'read_range',{sheet,range:'A1:F6'},trace))).values;}
export async function snapshot(trace=[]){return using(c=>read(c,trace));}
export async function reset(trace=[]){return using(async c=>{await invoke(c,'write_range',{sheet,at:'A1',rows:initial},trace);return read(c,trace);});}
export function expected(rows){return rows.slice(1).filter(r=>r[2]==='Открыта'&&(r[3]>=7||!r[4])).map(r=>({id:r[0],priority:'Высокий',nextStep:r[4]||'Связаться с клиентом',reason:[r[3]>=7?'Нет контакта ≥7 дней':'',!r[4]?'Следующий шаг пуст':''].filter(Boolean).join('; ')}));}
export const tools=[fn('read_deals','Прочитать актуальные сделки Excel через MCP'),fn('prepare_changes','Подготовить все необходимые изменения. Без записи. Каждая запись: id, priority=Высокий, nextStep, reason.',{changes:{type:'array',items:{type:'object',properties:{id:{type:'integer'},priority:{type:'string'},nextStep:{type:'string'},reason:{type:'string'}},required:['id','priority','nextStep','reason'],additionalProperties:false}}},['changes'])];
export const system='Ты агент CRM. Сначала read_deals. Открытая сделка требует внимания при >=7 днях без контакта ИЛИ пустом следующем шаге. Для ВСЕХ таких сделок предложи Высокий приоритет; пустой следующий шаг замени на Связаться с клиентом, заполненный сохрани. Закрытые сделки не трогай. Затем prepare_changes с причинами. Не записывай данные.';
export const defaultMessage='Проверь сделки по заданным правилам. Найди открытые сделки, требующие внимания, объясни причины, подготовь изменения и дождись подтверждения. После применения проверь результат.';
export async function execute(name,args,run){
 if(name==='read_deals'){run.baseline=await snapshot(run.trace);return run.baseline;}
 if(name!=='prepare_changes')throw new Error('Неизвестный инструмент');
 if(!run.baseline)invalid('Сначала read_deals');
 const exp=expected(run.baseline),got=args.changes;
 if(!Array.isArray(got)||got.length!==exp.length||new Set(got.map(x=>x.id)).size!==exp.length||exp.some(e=>!got.some(g=>g.id===e.id&&g.priority===e.priority&&g.nextStep===e.nextStep&&typeof g.reason==='string'&&g.reason.trim())))invalid('Неверные изменения. Применяй правила ко всем актуальным сделкам; сохрани заполненный следующий шаг.');
 run.diff=got.map(p=>{const r=run.baseline.find(r=>r[0]===p.id);return {task:r[1],before:`${r[5]}; ${r[4]||'пусто'}`,after:`${p.priority}; ${p.nextStep}`,action:p.reason};});run.proposal=got;run.status='awaiting_confirmation';return {changes:got,awaitingConfirmation:true};
}
export async function confirm(run){return using(async c=>{
 const before=await read(c,run.trace);if(JSON.stringify(before)!==JSON.stringify(run.baseline))throw new Error('Данные изменились. Требуется новый анализ и подтверждение.');
 const exp=expected(before);if(exp.length!==run.proposal.length||exp.some(e=>!run.proposal.some(g=>g.id===e.id&&g.priority===e.priority&&g.nextStep===e.nextStep)))throw new Error('План не прошёл повторную проверку');
 const afterExpected=structuredClone(before);for(const p of run.proposal){const i=afterExpected.findIndex(r=>r[0]===p.id);afterExpected[i][4]=p.nextStep;afterExpected[i][5]=p.priority;}
 // Запись только реально изменяющихся разрешённых ячеек.
 run.applied=[];for(const p of run.proposal){const i=before.findIndex(r=>r[0]===p.id);const at=before[i][4]===p.nextStep?`F${i+1}`:`E${i+1}`;const values=before[i][4]===p.nextStep?[p.priority]:[p.nextStep,p.priority];await invoke(c,'write_range',{sheet,at,rows:[values]},run.trace);run.applied.push({id:p.id,range:at,values});}
 const after=await read(c,run.trace);if(JSON.stringify(after)!==JSON.stringify(afterExpected))throw new Error('Запись выполнена, но проверка не пройдена. Не повторяйте запись без чтения.');
 run.verification={passed:true,after};return after;
});}
