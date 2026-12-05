'use strict';
const data=window.EXPERIMENT;
const $=id=>document.getElementById(id);
function node(tag,text,className){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(className)n.className=className;return n;}
function score(total){const n=node('span',String(total),'score');n.append(node('small',' / 6'));return n;}
function selectedRun(){return data.runs.find(r=>r.scenario_id===$('scenario').value&&r.version===$('version').value);}
function render(){
 const s=data.scenarios.find(s=>s.id===$('scenario').value);
 const initial=$('version').querySelector('option[value="initial"]');
 initial.disabled=s.id==='S3';if(initial.disabled)$('version').value='final';
 const run=selectedRun();
 $('test-note').textContent=s.id==='S3'?'Новый сценарий. Проверен только после фиксации финального промпта.':'Сценарий для улучшения. Условия и критерии одинаковы для двух версий.';
 $('scenario-title').textContent=s.title;$('goal').textContent=s.goal;
 $('constraints').replaceChildren(...Object.entries(s.constraints).map(([k,v])=>node('p',`${({budget_rub:'Бюджет, ₽',available_hours_per_week:'Часов в неделю',requires_job_guarantee:'Нужна гарантия работы'})[k]||k}: ${typeof v==='boolean'?(v?'Да':'Нет'):Array.isArray(v)?v.join(', '):v}`,'constraint')));
 $('criteria').replaceChildren(...s.criteria.map(c=>node('li',c.criterion,'criteria-item')));
 $('dialogue').replaceChildren(...run.messages.map((m,i)=>{const n=node('article',undefined,'message '+(m.role==='seller'?'seller':'client'));n.append(node('span',`${i+1}. ${m.role==='seller'?'Продавец · Luna':'Клиент · Terra'}`,'speaker'),node('span',m.text));return n;}));
 $('turn-count').textContent=`${run.messages.length} реплик`;$('dialogue').scrollTop=0;
 const e=run.evaluation;$('total').replaceChildren(score(e.total));
 $('evaluation').replaceChildren(...e.criteria.map(c=>{const n=node('div',undefined,'criterion-result');n.append(node('span',`${c.score}/2`,'score-badge'),node('strong',c.criterion),node('p',c.comment));return n;}),node('h3','Замечания оценщика'),node('p',e.response,'summary'));$('evaluation').scrollTop=0;
 $('comparison').replaceChildren(...['S1','S2'].map(id=>{const s=data.scenarios.find(s=>s.id===id);const before=data.runs.find(r=>r.scenario_id===id&&r.version==='initial').evaluation.total;const after=data.runs.find(r=>r.scenario_id===id&&r.version==='final').evaluation.total;const n=node('article',undefined,'compare-card');n.append(node('h3',s.title));const v=node('div',undefined,'compare-values');for(const [name,val] of [['До',before],['После',after]]){const p=node('span',name+' ');p.append(node('b',`${val}/6`));v.append(p);}n.append(v,node('p',`Изменение: ${after-before>0?'+':''}${after-before}`,'delta'));return n;}));
}
$('scenario').replaceChildren(...data.scenarios.map(s=>{const o=node('option',`${s.id} · ${s.title}`);o.value=s.id;return o;}));
$('product').replaceChildren(...data.product.programs.map(p=>node('p',`${p.name}: ${p.price_rub.toLocaleString('ru-RU')} ₽, ${p.duration_weeks} недель, ${p.hours_per_week} ч/нед. ${p.requirements}.`)),...data.product.sales_terms.map(t=>node('p',t)));
$('scenario').addEventListener('change',render);$('version').addEventListener('change',render);
$('show-prompt').addEventListener('click',()=>{$('prompt-title').textContent=$('version').value==='initial'?'Первоначальный промпт':'Финальный промпт';$('prompt-text').textContent=data.prompts[$('version').value];$('prompt-dialog').showModal();});
$('close-prompt').addEventListener('click',()=>$('prompt-dialog').close());
render();
