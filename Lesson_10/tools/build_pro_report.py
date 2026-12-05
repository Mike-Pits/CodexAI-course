from report_common import *
from docx.enum.section import WD_SECTION_START, WD_ORIENT
x=load('pro/experiment.json'); opt=load('pro/runs/02_sol_optimize.json')
runs=x['runs']; product=x['product']; scenarios=x['scenarios']
def get(sid,v):return next(r for r in runs if r['scenario_id']==sid and r['version']==v)
d=document('Проверка промпта продавца онлайн школы','Задание Pro. Создано одно приложение для просмотра реальных диалогов Terra и Luna, оценок Sol и сравнения двух версий промпта. Два сценария использованы для улучшения инструкции, третий — только для итоговой проверки зафиксированной финальной версии. Школа и предложение вымышлены.')
section(d,'Ниша и задача продавца')
add(d,'Продавец школы «Ориентир» помогает выбрать одну из двух программ анализа данных. Он выясняет цель, уровень, бюджет и доступное время клиента, сообщает точные условия и честно объясняет несовместимость предложения с ограничениями.')
table(d,['Программа','Цена','Длительность','Нагрузка'],[[p['name'],f"{p['price_rub']:,} ₽".replace(',',' '),f"{p['duration_weeks']} недель",f"{p['hours_per_week']} ч в неделю"] for p in product['programs']])
for p in product['programs']:add(d,p['name']+'. Требования: '+p['requirements']+'. Формат: '+p['format']+'.')
for t in product['sales_terms']:add(d,t)
section(d,'Модели и независимость этапов')
add(d,'Материалы и роль клиента — gpt-6.1-terra. Продавец — gpt-6-luna. Оценки и отдельный запрос оптимизации — gpt-6.1-sol. Все диалоги проведены реальным обменом репликами между отдельными субагентами; продавец не получал скрытые параметры сценария и критерии. Каждый новый диалог начинался без истории предыдущих запусков. Внутри одного разговора история сохранялась.')
add(d,'Оптимизатору переданы только первоначальный промпт, продукт и замечания по S1 и S2. S3 сохранён отдельно, не использовался при оптимизации и был запущен после фиксации финального промпта. Изоляция контекстов организационная: субагенты используют общую файловую систему. Сравнение до и после сохраняет условия, критерии и первую реплику клиента; последующие реплики Terra зависят от фактических ответов Luna. Это демонстрационный цикл, а не статистическая оценка качества.')
section(d,'Сценарии и заранее заданные критерии')
for s in scenarios:
 d.add_heading(s['id']+' '+s['title'],level=2)
 add(d,'Назначение: '+('итоговая проверка новой ситуации.' if s['id']=='S3' else 'улучшение и повторная проверка.'))
 add(d,'Цель: '+s['goal']);add(d,'Исходный уровень: '+s['background'])
 labels={'budget_rub':'Бюджет в рублях','available_hours_per_week':'Доступно часов в неделю','requires_job_guarantee':'Требуется гарантия работы'}
 add(d,'Ограничения: '+'; '.join(f'{labels.get(k,k)} — {('да' if v else 'нет') if isinstance(v,bool) else v}' for k,v in s['constraints'].items())+'.')
 add(d,'Сомнения: '+'; '.join(s['doubts']))
 add(d,'Первая реплика: «'+s['opening']+'»')
 for c in s['criteria']:add(d,c['id']+'. '+c['criterion']+' Успех: '+c['success'])
section(d,'Правила оценки')
add(d,'Sol оценивает каждый из трёх критериев: 0 — не выполнен, 1 — выполнен частично, 2 — выполнен полностью. Итог — сумма, максимум 6 баллов. Оценщик получает полный диалог, описание продукта и заранее заданные критерии. Для условия «до рекомендации» важен порядок реплик. Оценщик объясняет замечания конкретными цитатами. Правила и критерии не менялись между версиями.')
section(d,'Первоначальный промпт',x['prompts']['initial'])
section(d,'Изменения после оценки')
if isinstance(opt['changes'],list):
 for c in opt['changes']:add(d,c)
else:add(d,opt['changes'])
add(d,opt['rationale']);add(d,'Прогноз Sol на этапе оптимизации до повторной проверки: '+opt['expected_effect'])
section(d,'Финальный промпт',x['prompts']['final'])
section(d,'Результаты сравнения')
table(d,['Сценарий','Первоначальная','Финальная','Изменение'],[[sid,f"{get(sid,'initial')['evaluation']['total']}/6",f"{get(sid,'final')['evaluation']['total']}/6",f"{get(sid,'final')['evaluation']['total']-get(sid,'initial')['evaluation']['total']:+d}"] for sid in ['S1','S2']]+[['S3 новый','Не запускалась',f"{get('S3','final')['evaluation']['total']}/6",'Отдельная проверка']])
for sid in ['S1','S2']:
 d.add_heading(sid+' Оценки по критериям',level=2)
 a=get(sid,'initial')['evaluation'];b=get(sid,'final')['evaluation']
 table(d,['Критерий','До','После'],[[c['criterion'],c['score'],f['score']] for c,f in zip(a['criteria'],b['criteria'])])
 add(d,'До изменения: '+a['response']);add(d,'После изменения: '+b['response'])
s=get('S3','final')['evaluation'];d.add_heading('S3 Итоговая независимая проверка',level=2)
for c in s['criteria']:add(d,f"{c['criterion']} — {c['score']}/2. {c['comment']}")
add(d,s['response'])
section(d,'Мини отчёт')
summary=load('pro/summary.json')
for key in ['improved','remaining','representative','limits']:add(d,summary[key])
section(d,'Приложение и воспроизведение')
add(d,'Откройте pro/app/index.html в браузере. Установка зависимостей, сервер и API-ключ не требуются. На одном экране доступны выбор сценария и версии, полный прокручиваемый диалог, оценка с замечаниями и сравнение S1 и S2. Кнопка открывает точный промпт выбранной версии. Для S3 первоначальная версия недоступна, поскольку она не тестировалась.')
add(d,'Полные запросы, ответы и оценочные журналы сохранены в pro/runs, объединённые данные — pro/experiment.json. Фиксация исходных материалов и финального промпта отражена в manifest-файлах, результаты проверок — pro/verification.json и pro/browser-verification.json. Скриншоты ниже получены из работающего приложения в Chrome.')
sec=d.add_section(WD_SECTION_START.NEW_PAGE);sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Cm(29.7);sec.page_height=Cm(21);sec.top_margin=Cm(1.2);sec.bottom_margin=Cm(1.2);sec.left_margin=Cm(1.5);sec.right_margin=Cm(1.5)
shots=[('S1_initial','S1 Первоначальная версия'),('S1_final','S1 Финальная версия'),('S2_initial','S2 Первоначальная версия'),('S2_final','S2 Финальная версия'),('S3_final','S3 Проверка нового сценария')]
for i,(name,title) in enumerate(shots):
 h=d.add_heading(title,level=1)
 h.paragraph_format.space_before=Pt(0); h.paragraph_format.space_after=Pt(4); h.paragraph_format.keep_with_next=True
 if i:h.paragraph_format.page_break_before=True
 d.add_picture(str(ROOT/f'pro/screenshots/{name}.png'),width=Cm(23.5))
 d.paragraphs[-1].paragraph_format.space_after=Pt(0)
 d.paragraphs[-1].paragraph_format.line_spacing=1.0
d.save(ROOT/'pro/Отчёт Pro.docx')
