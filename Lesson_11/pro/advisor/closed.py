"""Обязательная заглушка, её маркированные фикстуры и опциональная настоящая Qwen."""
import json
import copy
import os
import time
from urllib.parse import urlparse
from .providers import LocalStub, ProviderError, post_json


SCHEMA = {
    'type': 'object',
    'properties': {
        'status': {'type': 'string', 'enum': ['supported', 'insufficient']},
        'free_minutes': {'type': 'integer'}, 'rate_rub': {'type': 'integer'},
        'limit_source': {'type': 'string'},
        'rate_source': {'type': 'string'},
    },
    'required': ['status', 'free_minutes', 'rate_rub', 'limit_source', 'rate_source'],
    'additionalProperties': False,
}


class ClosedHandler(LocalStub):
    def __init__(self, mode='stub', scenario=None):
        super().__init__()
        self.mode = mode
        self.scenario = scenario
        self.last_metrics = {}
        self.last_result = None
        self.label = 'Реальная локальная Qwen' if mode == 'qwen' else 'Заглушка Qwen'

    def extract(self, documents, case):
        self.calls += 1
        self.last_metrics = {}
        self.last_result = None
        if self.mode == 'stub':
            if self.scenario == 'unavailable':
                raise ProviderError('ТЕСТОВЫЙ СБОЙ заглушки: закрытый обработчик не ответил.')
            if self.scenario is None:
                return {'status': 'not_connected', 'message': 'Выбран локальный маршрут. Здесь будет ответ Qwen после подключения'}
            if self.scenario == 'insufficient':
                return {'status': 'insufficient', 'test_label': 'ТЕСТОВЫЙ ОТВЕТ ЗАГЛУШКИ: недостаточно данных'}
            # Заранее заданные ответы, а не результат анализа локальной моделью.
            # Фикстуры рассчитаны на документы CONTRACT + ADDENDUM и склад kazan.
            return {'status': 'supported', 'test_outcome': self.scenario,
                    'test_label': f'ТЕСТОВЫЙ ОТВЕТ ЗАГЛУШКИ: {self.scenario}',
                    'free_minutes': 360, 'rate_rub': 1500, 'limit_source': 'A1',
                    'limit_quote': 'Пункт 1. С 01.10.2026 только для склада Казань, ул. Учебная, 10 бесплатное ожидание на выгрузке составляет 6 часов вместо 4 часов по пункту 4.1 договора ТК-101.',
                    'rate_source': 'C4.2',
                    'rate_quote': 'Пункт 4.2. Каждый полный или начатый час ожидания сверх бесплатного лимита оплачивается по 1500 рублей без НДС.'}
        base = os.getenv('OLLAMA_URL', 'http://127.0.0.1:11434').rstrip('/')
        parsed = urlparse(base)
        if parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1') or parsed.username or parsed.password or parsed.path not in ('', '/'):
            raise ProviderError('В учебном режиме Qwen разрешена только на локальном HTTP-адресе loopback.')
        # Персональные реквизиты не нужны для извлечения условий; не копируем их.
        context = [{k: d[k] for k in ('id', 'effective_from', 'signed', 'clauses') if k in d} for d in documents]
        schema = copy.deepcopy(SCHEMA)
        # Ограничиваем формат идентификаторов доступными пунктами, а не верным ответом:
        # модель по-прежнему должна выбрать между C4.1 и A1 по дате и складу.
        schema['properties']['limit_source']['enum'] = [c['id'] for d in documents for c in d['clauses'] if 'free_minutes' in c]
        schema['properties']['rate_source']['enum'] = [c['id'] for d in documents for c in d['clauses'] if 'rate_rub' in c]
        payload = {
            'model': os.getenv('OLLAMA_MODEL', 'qwen3:8b'), 'stream': False, 'think': True,
            'format': schema,
            'messages': [
                {'role': 'system', 'content': 'Извлеки действующий бесплатный лимит ожидания на ВЫГРУЗКЕ и тариф из учебных документов. Учитывай дату действия и склад дополнения. Если нет даты, склада или документов, status=insufficient. Не вычисляй плату. В source копируй только id ПУНКТА (A1 или C4.1, C4.2), без префикса документа и без двоеточия. Цитаты добавит приложение по выбранным id, не переписывай их. Верни JSON по схеме.'},
                {'role': 'user', 'content': json.dumps({'documents': context, 'case': case.to_dict()}, ensure_ascii=False)},
            ],
            'options': {'num_ctx': 4096, 'temperature': 0, 'num_predict': 2000},
        }
        start = time.monotonic()
        data = post_json(base + '/api/chat', payload)
        try:
            result = json.loads(data['message']['content'])
            if not isinstance(result, dict) or data.get('done_reason') == 'length':
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            raise ProviderError('Qwen не вернула полный структурированный результат. Продолжение остановлено.') from None
        self.last_metrics = {'seconds': round(time.monotonic() - start, 3), 'prompt_tokens': data.get('prompt_eval_count'), 'output_tokens': data.get('eval_count'), 'model': data.get('model')}
        if result.get('status') == 'supported':
            clauses = {c['id']: c for d in documents for c in d['clauses']}
            for kind in ('limit', 'rate'):
                source = result.get(kind + '_source')
                if not isinstance(source, str) or source not in clauses:
                    raise ProviderError('Qwen указала неизвестный пункт документа. Продолжение остановлено.')
                # Точную цитату берём из источника, не доверяем её пересказу моделью.
                result[kind + '_quote'] = clauses[source]['text']
            result['quote_origin'] = 'selected_documents_by_model_source_ids'
        self.last_result = result.copy()
        return result
