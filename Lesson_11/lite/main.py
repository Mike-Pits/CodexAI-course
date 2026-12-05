#!/usr/bin/env python3
import argparse
from pathlib import Path
from advisor.core import LiteAdvisor
from advisor.providers import GPT, LocalStub, load_env


def main():
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description='Советник по простою — Lite')
    parser.add_argument('--env', type=Path, help='Путь к локальному файлу настроек')
    args = parser.parse_args()
    load_env(args.env or root / '.env')
    load_env(root.parent / '.env')
    app = LiteAdvisor(root / 'data', GPT(), LocalStub())
    print('Советник по простою — Lite. Все данные вымышлены. Выход: /exit')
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
