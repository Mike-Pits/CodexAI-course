from pathlib import Path
import zipfile,json
root=Path(__file__).resolve().parents[1]
shared=['approved-tools.mjs','agent.mjs','legacy.mjs','server.mjs','store.mjs','ui.html','verify.mjs']
for kind in ['lite','pro']:
    out=root/f'Lesson_12_{kind.capitalize()}.zip'
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name in ['package-lock.json','.env.example']:
            z.write(root/name,name)
        package=json.loads((root/'package.json').read_text())
        package['scripts']={'start':f'node shared/server.mjs {kind}','test':f'node shared/verify.mjs {kind}'}
        z.writestr('package.json',json.dumps(package,ensure_ascii=False,indent=2)+'\n')
        for name in ['check-approved.mjs','persistence.mjs']:z.write(root/'tools'/name,'tools/'+name)
        for name in shared:z.write(root/'shared'/name,'shared/'+name)
        for p in (root/kind).rglob('*'):
            if p.is_file() and p.suffix not in ['.sqlite','.log'] and 'node_modules' not in p.parts and p.name!='sheet-tools.json':
                z.write(p,p.relative_to(root))
        if kind=='lite':z.write(root/'requirements.txt','requirements.txt')
        intro=f'''# Урок 12 — {kind.capitalize()}

Требуется Node.js 22.13+ и модель с вызовом инструментов через API.
Запускайте команды из корня распакованного архива.

```bash
npm ci
cp .env.example .env
'''
        if kind=='lite':intro+='''python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# В .env укажите EXCEL_MCP_COMMAND — абсолютный путь
# к .venv/bin/excel-mcp-server (Windows: .venv/Scripts/excel-mcp-server.exe)
'''
        intro+=f'''npm start
```

Откройте http://127.0.0.1:{3012 if kind=='lite' else 3013}.
По умолчанию используется локальная Ollama qwen3:8b. Она должна работать,
модель должна быть загружена (`ollama pull qwen3:8b`). Другой API настраивается
через LLM_BASE_URL, LLM_MODEL, LLM_API_KEY; для другой модели уберите
LLM_REASONING_EFFORT, если она не поддерживает этот параметр.
Секреты храните только в локальном .env.

Данные и результаты запусков сохраняются локально. История создаётся при
первом запуске; фактические результаты проверок уже включены в evidence.
Для повторной проверки при работающем сервере: `npm test`.
Она восстанавливает и меняет только учебные данные и включает запуск через 61 секунду.
Однократный запуск выполняется при включённом приложении, без повторного поручения.
Все изменения требуют подтверждения конкретного предложения.

'''
        z.writestr('README.md',intro+(root/kind/'README.md').read_text())
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        assert not any(n.endswith('.env') or '/node_modules/' in n or n.endswith('.sqlite') for n in z.namelist())
        print(out.name,len(z.namelist()),out.stat().st_size)
