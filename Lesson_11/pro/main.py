#!/usr/bin/env python3
import argparse
from pathlib import Path
from advisor.closed import ClosedHandler
from advisor.providers import GPT, load_env
from advisor.team import HELP, ProAdvisor


def main():
    parser = argparse.ArgumentParser(description='Советник транспортной компании по простою — Pro')
    parser.add_argument('--mode', choices=['stub', 'qwen'], default='stub')
    parser.add_argument('--test-result', choices=['positive', 'negative', 'insufficient', 'unavailable'])
    args = parser.parse_args()
    if args.mode == 'qwen' and args.test_result:
        parser.error('--test-result разрешён только с --mode stub')
    root = Path(__file__).resolve().parent
    load_env(root / '.env')
    load_env(root.parent / '.env')
    app = ProAdvisor(root / 'data', GPT(), ClosedHandler(args.mode, args.test_result))
    print('Советник по простою — Pro. Все данные вымышлены.')
    print('Закрытый обработчик: ' + app.local.label)
    if args.test_result:
        print('ТЕСТОВЫЙ РЕЖИМ ЗАГЛУШКИ: ' + args.test_result)
    print(HELP)
    while True:
        try:
            text = input('Вы> ')
        except (EOFError, KeyboardInterrupt):
            print('\nДиалог завершён.')
            break
        if text.strip() == '/exit':
            break
        print(app.reply(text))


if __name__ == '__main__':
    main()
