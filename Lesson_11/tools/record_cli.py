#!/usr/bin/env python3
"""Запись настоящего консольного процесса в asciicast v2 и полный текст."""
import argparse
import codecs
import errno
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import time


def record(command, lines, output):
    master, slave = pty.openpty()
    env = {**os.environ, 'PYTHONUNBUFFERED': '1'}
    process = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave, env=env)
    os.close(slave)
    start = time.monotonic()
    events = []
    transcript = []
    pending = iter(lines)
    buffer = ''
    deadline = start + 240
    decoder = codecs.getincrementaldecoder('utf-8')()
    try:
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError('Процесс не завершил реплику за 240 секунд')
            readable, _, _ = select.select([master], [], [], 0.2)
            if readable:
                try:
                    chunk = os.read(master, 65536)
                except OSError as error:
                    if error.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                text = decoder.decode(chunk)
                events.append([round(time.monotonic() - start, 4), 'o', text])
                transcript.append(text)
                buffer += text
                if buffer.endswith('Вы> '):
                    line = next(pending, '/exit')
                    os.write(master, (line + '\n').encode())
                    buffer = ''
                    deadline = time.monotonic() + 240
            elif process.poll() is not None:
                break
        process.wait(timeout=5)
        if process.returncode:
            raise RuntimeError(f'CLI завершился с кодом {process.returncode}')
    finally:
        os.close(master)
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    header = {'version': 2, 'width': 130, 'height': 40, 'title': 'Фактическая запись CLI на вымышленных данных', 'env': {'TERM': 'xterm-256color'}}
    output.with_suffix('.cast').write_text('\n'.join(json.dumps(item, ensure_ascii=False) for item in [header, *events]) + '\n')
    output.with_suffix('.txt').write_text(''.join(transcript).replace('\r', ''))
    return ''.join(transcript).replace('\r', '')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('scenario', help='JSON: command (список), turns (список), output (путь)')
    args = parser.parse_args()
    scenario = json.loads(Path(args.scenario).read_text())
    print(record(scenario['command'], scenario['turns'], scenario['output']))
