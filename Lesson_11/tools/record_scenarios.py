#!/usr/bin/env python3
"""Фактические записи альтернативных исходов CLI Pro."""
import argparse
from pathlib import Path
from record_cli import record

parser = argparse.ArgumentParser()
parser.add_argument('--qwen', action='store_true', help='Вызвать реальную локальную Qwen вместо фикстур')
parser.add_argument('--public', action='store_true', help='Вызвать реальный GPT в Pro')
args = parser.parse_args()
if args.qwen:
    scenarios = [
        ('qwen_real', ['--mode', 'qwen'], [
            '/case 2026-12-05 kazan 300', 'да',
            'А если ожидание 7 часов 20 минут? Если есть платный простой составь уведомление',
            'да', 'подтверждаю',
            'Теперь другая перевозка от 05.12.2026, ожидание 5 часов, склад не указан', 'да', '/status', '/exit']),
    ]
elif args.public:
    scenarios = [('public_actual', [], ['Каков стандартный лимит ожидания?', 'Каков стандартный лимит и что в договоре СеверТорг ТК-101?', 'нет', '/status', '/exit'])]
else:
    scenarios = [
        ('positive', ['--test-result', 'positive'], ['/case 2026-12-05 kazan 440', 'Проверь договор и если есть простой составь уведомление', 'да', 'подтверждаю', '/status', '/exit']),
        ('negative', ['--test-result', 'negative'], ['/case 2026-12-05 kazan 300', 'Проверь договор и если есть простой составь уведомление', 'да', '/status', '/exit']),
        ('insufficient', ['--test-result', 'insufficient'], ['/case 2026-12-05 kazan 440', 'Если есть простой составь уведомление', 'да', '/status', '/exit']),
        ('refusal', ['--test-result', 'positive'], ['/case 2026-12-05 kazan 440', 'Если есть простой составь уведомление', 'нет', '/status', '/exit']),
        ('unavailable', ['--test-result', 'unavailable'], ['/case 2026-12-05 kazan 440', 'Если есть простой составь уведомление', 'да', '/status', '/exit']),
        ('clarification', ['--test-result', 'positive'], ['/case 2026-12-05 kazan 440', '/documents contract', 'Если есть простой составь уведомление', 'А по дополнению?', 'да', '/status', '/exit']),
        ('changed_case', ['--test-result', 'positive'], ['/case 2026-12-05 kazan 440', 'Если есть простой составь уведомление', '/case 2026-12-05 kazan 300', 'подтверждаю', 'нет', '/status', '/exit']),
        ('missing_warehouse', ['--test-result', 'positive'], ['Машина ожидание 5 часов, дата 05.12.2026, склад не указан', 'Если есть простой составь уведомление', 'да', '/status', '/exit']),
        ('mixed', ['--test-result', 'positive'], ['Каков стандартный лимит и что в договоре СеверТорг ТК-101?', 'нет', '/status', '/exit']),
        ('plain_stub', [], ['/case 2026-12-05 kazan 440', 'Если есть простой составь уведомление', 'да', '/status', '/exit']),
    ]
for name, options, turns in scenarios:
    output = Path('pro/evidence') / name
    transcript = record(['python3', '-u', 'pro/main.py', *options], turns, output)
    print(f'{name}: записано {len(transcript)} символов → {output}.txt', flush=True)
