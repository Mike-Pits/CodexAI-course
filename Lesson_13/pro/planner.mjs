// Pure local tool: search feasible continuous intervals, never modifies storage.
const mins=t=>t.split(':').reduce((h,m)=>Number(h)*60+Number(m));
const time=m=>`${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
export function suggest(s){
 const fixed=s.events.filter(e=>e.fixed).map(e=>[mins(e.start),mins(e.end)]),weight={Высокий:1000000,Средний:10000,Низкий:100};
 let best=[],score=-1,nodes=0;
 function search(left,placed,occupied,value){
  if(value>score){best=structuredClone(placed);score=value;}
  if(++nodes>100000||!left.length)return;
  if(value+left.reduce((v,t)=>v+weight[t.priority]+2,0)<score)return;
  for(const t of left){
   const old=s.events.find(e=>e.taskId===t.id&&!e.fixed),starts=new Set([540,...occupied.map(e=>e[1]),...(old?[mins(old.start)]:[])]);
   for(const start of [...starts].sort((a,b)=>a-b)){
    const end=start+t.duration;if(start<540||end>1080||end>mins(t.deadline)||occupied.some(([a,b])=>start<b&&end>a))continue;
    search(left.filter(x=>x.id!==t.id),[...placed,{taskId:t.id,start:time(start),end:time(end)}],[...occupied,[start,end]],value+weight[t.priority]+(old&&mins(old.start)===start?1:0)+1-start/100000);
   }
  }
 }
 search([...s.tasks].sort((a,b)=>(weight[b.priority]-weight[a.priority])||a.deadline.localeCompare(b.deadline)),[],fixed,0);
 const unplaced=s.tasks.filter(t=>!best.some(p=>p.taskId===t.id)).map(t=>({taskId:t.id,reason:`Нет непрерывного свободного интервала ${t.duration} мин до ${t.deadline} в выбранном плане с учётом приоритетов. Задача остаётся в списке. Нужно согласовать перенос срока, рабочего окна или другой задачи.`}));
 const total=s.tasks.reduce((n,t)=>n+t.duration,0),free=540-fixed.reduce((n,[a,b])=>n+b-a,0);
 const moved=best.filter(p=>s.events.some(e=>e.taskId===p.taskId&&(e.start!==p.start||e.end!==p.end))).map(p=>s.tasks.find(t=>t.id===p.taskId).name);
 return {placements:best.sort((a,b)=>a.taskId-b.taskId),unplaced,explanation:`Нужно ${total} мин, доступно ${free} мин. Фиксированные события сохранены. Сначала учтены высокие приоритеты и сроки; по возможности сохранены прежние интервалы.${moved.length?' Переносы ('+moved.join(', ')+') освобождают непрерывные интервалы для актуальных задач.':''}${unplaced.length?' Не всё размещено: предлагается согласовать изменение условий; до решения сроки и длительности остаются прежними.':' Все задачи размещены без изменения длительности и сроков.'}`};
}
