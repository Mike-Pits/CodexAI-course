#!/usr/bin/env python3
"""Архивы для сдачи: только явные файлы проектов и инструменты записи, без секретов."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
DIST.mkdir(exist_ok=True)


def allowed(path):
    if any(part in ('__pycache__', '.venv', '.git', '.codex', '.agents', '.aws') for part in path.parts):
        return False
    if path.name.startswith('.env') and path.name != '.env.example':
        return False
    return path.is_file() and (path.suffix in ('.py', '.md', '.json', '.txt', '.cast') or path.name == '.env.example')


def secrets():
    found = []
    for config in (ROOT / '.env', ROOT / 'lite/.env', ROOT / 'pro/.env'):
        if config.exists():
            for line in config.read_text().splitlines():
                if '=' in line and not line.lstrip().startswith('#'):
                    name, value = line.split('=', 1)
                    value = value.strip().strip('\"').strip("'")
                    if any(term in name.upper() for term in ('KEY', 'SECRET', 'TOKEN')) and len(value) > 8:
                        found.append(value.encode())
    return found


sensitive = secrets()
for project in ('lite', 'pro'):
    files = [p for p in (ROOT / project).rglob('*') if allowed(p)]
    files += [ROOT / 'tools/record_cli.py']
    if project == 'pro':
        files += [ROOT / 'tools/record_scenarios.py']
    target = DIST / f'lesson11_{project}.zip'
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            content = path.read_bytes()
            if any(secret in content for secret in sensitive):
                raise RuntimeError(f'В архивируемом файле обнаружен секрет: {path.name}. Архив не готов к сдаче.')
            archive.writestr(str(path.relative_to(ROOT)), content)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Повреждён ZIP')
        if any(Path(n).name.startswith('.env') and Path(n).name != '.env.example' for n in archive.namelist()):
            raise RuntimeError('В ZIP попал файл настроек с секретами')
    print(f'{target.name}: {len(files)} файлов, {target.stat().st_size} байт; целостность и проверка ключа пройдены')
