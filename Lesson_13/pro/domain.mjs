import {suggest} from './planner.mjs';
import {store} from '../shared/store.mjs';
import {fn,invalid} from '../shared/agent.mjs';
const db=store('pro/data/calendar.sqlite');
export const title='План дня · AI-агент';
export const initial={date:'2026-12-15',timezone:'Europe/Moscow',tasks:[{id:1,name:'Подготовить отчёт',duration:90,priority:'Высокий',deadline:'13:00'},{id:2,name:'Подготовить презентацию',duration:120,priority:'Высокий',deadline:'18:00'},{id:3,name:'Ответить на письма',duration:30,priority:'Средний',deadline:'18:00'},{id:4,name:'Обновить инструкцию',duration:60,priority:'Низкий',deadline:'18:00'}],events:[{id:'fixed1',name:'Встреча с командой',start:'10:00',end:'11:00',fixed:true},{id:'fixed2',name:'Обед',start:'13:00',end:'14:00',fixed:true},{id:'fixed3',name:'Встреча с клиентом',start:'14:00',end:'15:00',fixed:true}]};
if(!db.get('calendar',null))db.set('calendar',initial);
export async function snapshot(){return db.get('calendar');}
export async function reset(){db.set('calendar',initial);}
function minute(t){if(typeof t!=='string'||!/^([01]\d|2[0-3]):[0-5]\d$/.test(t))invalid('Некорректное время');const [h,m]=t.split(':').map(Number);return h*60+m;}
export function addTask(a){const s=db.get('calendar');const duration=Number(a.duration);if(!a.name?.trim()||a.name.length>200||!Number.isInteger(duration)||duration<1||duration>1440||!['Высокий','Средний','Низкий'].includes(a.priority))throw new Error('Некорректная задача');minute(a.deadline);s.tasks.push({id:Math.max(0,...s.tasks.map(t=>t.id))+1,name:a.name.trim(),duration,priority:a.priority,deadline:a.deadline});db.set('calendar',s);}
export function validate(s,p){
 if(!Array.isArray(p.placements)||!Array.isArray(p.unplaced)||typeof p.explanation!=='string'||!p.explanation.trim())invalid('Передай объект {placements:[{taskId:число,start:HH:MM,end:HH:MM}],unplaced:[{taskId:число,reason:строка}],explanation:строка}. НЕ передавай tasks/events/workingHours. Можно вызвать suggest_plan для получения кандидата.');
 const ids=[...p.placements.map(x=>x.taskId),...p.unplaced.map(x=>x.taskId)];if(ids.length!==s.tasks.length||new Set(ids).size!==ids.length||s.tasks.some(t=>!ids.includes(t.id)))invalid('Каждая задача должна быть ровно один раз в placements или unplaced');
 const occupied=s.events.filter(e=>e.fixed).map(e=>({start:minute(e.start),end:minute(e.end)}));
 for(const a of p.placements){const t=s.tasks.find(t=>t.id===a.taskId),start=minute(a.start),end=minute(a.end);if(!t||end-start!==t.duration||start<540||end>1080||end>minute(t.deadline)||occupied.some(e=>start<e.end&&end>e.start))invalid('Нарушена длительность, срок, рабочие часы или найдено пересечение задачи '+a.taskId);occupied.push({start,end});}
 for(const u of p.unplaced)if(typeof u.reason!=='string'||!u.reason.trim())invalid('Для неразмещённой задачи нужна причина');
 // Если задача не размещена, проверь, что она не помещается в оставшиеся окна.
 for(const u of p.unplaced){const t=s.tasks.find(t=>t.id===u.taskId);for(let start=540;start+t.duration<=Math.min(1080,minute(t.deadline));start++)if(!occupied.some(e=>start<e.end&&start+t.duration>e.start))invalid('Неразмещённая задача '+t.id+' помещается в свободное окно. Исправь план.');}
 return {passed:true};
}
const stable=value=>JSON.stringify((function sort(v){return Array.isArray(v)?v.map(sort):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;})(value));
const placement={type:'object',properties:{taskId:{type:'integer'},start:{type:'string'},end:{type:'string'}},required:['taskId','start','end'],additionalProperties:false};
const props={placements:{type:'array',items:placement},unplaced:{type:'array',items:{type:'object',properties:{taskId:{type:'integer'},reason:{type:'string'}},required:['taskId','reason'],additionalProperties:false}},explanation:{type:'string'}};
export const tools=[fn('get_tasks','Получить актуальные задачи'),fn('read_calendar','Прочитать день, рабочее время и события'),fn('suggest_plan','После чтения задач и календаря получить кандидат расписания. Не записывает данные. Возвращает placements, unplaced, explanation для check_intervals и prepare_plan.'),fn('check_intervals','Проверить план: placements [{taskId,start,end}], unplaced [{taskId,reason}], explanation. Передавай результат suggest_plan целиком, не исходные tasks/events.',props,Object.keys(props)),fn('prepare_plan','Подготовить проверенный план на подтверждение. Передай точно те же placements, unplaced, explanation, которые прошли check_intervals. Без записи.',props,Object.keys(props))];
export const system='Ты агент планирования дня. Сначала get_tasks и read_calendar. Затем вызови suggest_plan для кандидата. Его результат передай целиком в check_intervals, затем prepare_plan: не подменяй аргументы исходными tasks/events. Рабочее время 09:00–18:00, Europe/Moscow. Фиксированные события не меняй. Каждую задачу размещай непрерывно, без пересечений, до срока, сохраняя длительность. Учитывай приоритет. Старые интервалы задач можно предложить перенести. Каждую задачу включи ровно раз в placements или unplaced. Объясняй перемещения и конфликты, предлагай варианты решения, запрашивай согласование, не меняй сроки и длительности. Сначала check_intervals, исправь ошибки, затем prepare_plan с теми же данными. Если план уже актуален и нет новых задач — подготовь прежние интервалы. Данные не сохраняй.';
export const defaultMessage='Разбери задачи на выбранную дату и проверь календарь. Предложи план дня с учётом длительности, приоритетов и сроков. Фиксированные события не переноси. Если всё не помещается, объясни проблему и предложи решение. До моего подтверждения календарь не изменяй.';
export async function execute(name,args,run){
 if(name==='get_tasks'){run.tasks=await snapshot();return run.tasks.tasks;}
 if(name==='read_calendar'){run.baseline=await snapshot();return {...run.baseline,workingHours:['09:00','18:00']};}
 if(name==='suggest_plan'){if(!run.baseline||!run.tasks)invalid('Сначала get_tasks и read_calendar');return suggest(run.baseline);}
 if(!['check_intervals','prepare_plan'].includes(name))throw new Error('Неизвестный инструмент');
 if(!run.baseline||!run.tasks)invalid('Сначала прочитай задачи и календарь');
 if(JSON.stringify(run.tasks)!==JSON.stringify(run.baseline)||JSON.stringify(await snapshot())!==JSON.stringify(run.baseline))throw new Error('Данные изменились во время анализа. Запустите заново.');
 validate(run.baseline,args);
 if(name==='check_intervals'){run.checked=stable(args);return {passed:true,nextAction:'prepare_plan',arguments:args};}
 if(run.checked!==stable(args))invalid('Сначала проверь этот точный план через check_intervals');
 run.proposal=args;
 run.diff=args.placements.map(p=>{const old=run.baseline.events.find(e=>e.taskId===p.taskId);return {task:run.baseline.tasks.find(t=>t.id===p.taskId).name,before:old?`${old.start}–${old.end}`:'не размещена',after:`${p.start}–${p.end}`,action:old?(old.start===p.start&&old.end===p.end?'сохранить':'переместить: '+(args.placements.filter(q=>q.taskId!==p.taskId&&q.start<old.end&&q.end>old.start).map(q=>'освободить прежнее окно для «'+run.baseline.tasks.find(t=>t.id===q.taskId).name+'»').join('; ')||'обеспечить непрерывные интервалы актуальным задачам с учётом сроков')):'добавить'};}).concat(args.unplaced.map(u=>{const old=run.baseline.events.find(e=>e.taskId===u.taskId);return {task:run.baseline.tasks.find(t=>t.id===u.taskId).name,before:old?`${old.start}–${old.end}`:'не размещена',after:'не размещена; задача остаётся в списке',action:u.reason};}));
 const old=run.baseline.events.filter(e=>!e.fixed);const unchanged=!args.unplaced.length&&old.length===args.placements.length&&args.placements.every(p=>old.some(e=>e.taskId===p.taskId&&e.start===p.start&&e.end===p.end));
 if(run.scheduled&&unchanged){run.status='completed';run.report='План актуален, перепланирование не требуется';}else run.status='awaiting_confirmation';
 return {diff:run.diff,unplaced:args.unplaced,explanation:args.explanation,status:run.status};
}
export async function confirm(run){return db.transaction(()=>{
 const s=db.get('calendar');if(JSON.stringify(s)!==JSON.stringify(run.baseline))throw new Error('Задачи или события изменились. Требуется новый анализ и подтверждение.');validate(s,run.proposal);
 const events=[...s.events.filter(e=>e.fixed),...run.proposal.placements.map(p=>({id:'task'+p.taskId,taskId:p.taskId,name:s.tasks.find(t=>t.id===p.taskId).name,start:p.start,end:p.end,fixed:false}))];
 db.set('calendar',{...s,events});const saved=db.get('calendar');if(JSON.stringify(saved.events)!==JSON.stringify(events))throw new Error('Не пройдена проверка записи');validate(saved,run.proposal);run.verification={passed:true,events:saved.events,unplaced:run.proposal.unplaced};return saved;
});}
