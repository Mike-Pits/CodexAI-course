"""HTTP-адаптеры. Ни один из них не имеет доступа к памяти диалога."""
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


class ProviderError(Exception):
    pass


def load_env(path):
    path = Path(path)
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip().strip('\"').strip("'"))


def post_json(url, payload, key=None, timeout=180):
    headers = {'Content-Type': 'application/json'}
    if key:
        headers['Authorization'] = f'Bearer {key}'
    request = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode(), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        # Тело ошибки может содержать отражённый запрос: не выводим его.
        raise ProviderError(f'HTTP {error.code}; проверьте настройки, баланс и доступ к модели.') from None
    except (OSError, ValueError) as error:
        raise ProviderError(f'Обработчик недоступен или вернул некорректный JSON ({type(error).__name__}).') from None


PUBLIC_QUESTIONS = {
    'waiting': 'Каков стандартный бесплатный лимит ожидания на выгрузке? Может ли договор менять его? Укажи источник и пункты.',
    'service': 'Какие перевозки выполняет компания и что нужно для заявки? Укажи источник и пункты.',
    'documents': 'Как фиксируется время ожидания и предоставляются закрывающие документы? Укажи источник и пункты.',
}


def public_context(document, topic, compact=False):
    needed = {'waiting': {'P2', 'P3'}, 'service': {'P1', 'P4', 'P5'}, 'documents': {'P3', 'P6'}}[topic]
    return {'id': document['id'], 'title': document['title'], 'clauses': [c for c in document['clauses'] if not compact or c['id'] in needed]}


class GPT:
    label = 'GPT через внешний API'

    def __init__(self):
        self.calls = 0
        self.last_metrics = {}

    def answer(self, document, topic, compact=False):
        key = os.getenv('PUBLIC_API_KEY') or os.getenv('OPENAI_API_KEY')
        if not key:
            raise ProviderError('Не задан PUBLIC_API_KEY. Реальный GPT не вызывался; локальный ответ не подставляется.')
        base = os.getenv('PUBLIC_BASE_URL', 'https://api.vsellm.ru/v1').rstrip('/')
        if urlparse(base).scheme != 'https':
            raise ProviderError('Для публичного API требуется HTTPS.')
        payload = {
            'model': os.getenv('PUBLIC_MODEL', 'openai/gpt-4.1-mini'),
            'messages': [
                {'role': 'system', 'content': 'Отвечай кратко по-русски только по открытой карточке. Не применяй общие условия к конкретному клиенту. Укажи PUBLIC и номера пунктов. Если данных нет, сообщи об этом.'},
                {'role': 'user', 'content': json.dumps(public_context(document, topic, compact), ensure_ascii=False) + '\n' + PUBLIC_QUESTIONS[topic]},
            ],
            'max_tokens': 500,
        }
        start = time.monotonic()
        self.calls += 1
        data = post_json(base + '/chat/completions', payload, key)
        try:
            answer = data['choices'][0]['message']['content']
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError()
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderError('Пустой или неожиданный ответ GPT.') from None
        self.last_metrics = {'seconds': round(time.monotonic() - start, 3), 'usage': data.get('usage'), 'model': data.get('model', payload['model']), 'compact': compact}
        return answer


class LocalStub:
    label = 'Заглушка Qwen'

    def __init__(self):
        self.calls = 0

    def answer(self, documents, case=None):
        self.calls += 1
        return 'Выбран локальный маршрут. Здесь будет ответ Qwen после подключения'
