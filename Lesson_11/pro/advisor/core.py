import json
import re
from pathlib import Path
from .providers import ProviderError


def route(text):
    """Безопасный маршрут по умолчанию. Сырой текст никогда не идёт в GPT."""
    value = text.lower().replace('ё', 'е')
    personal = ('мо', 'договор', 'клиент', 'северт', 'тк-', 'дополн', 'машин', 'склад', 'рейс', 'перевозк', 'начисл', 'уведомлен', 'запрос', 'тогда', 'а по')
    if any(word in value for word in personal) or re.search(r'\d|@', value):
        return 'private', None
    if any(word in value for word in ('общ', 'стандарт', 'открыт')):
        if any(word in value for word in ('ожидан', 'прост', 'лимит')):
            return 'public', 'waiting'
        if any(word in value for word in ('документ', 'закрывающ')):
            return 'public', 'documents'
        if any(word in value for word in ('услуг', 'входит', 'заявк')):
            return 'public', 'service'
    return 'clarify', None


class LiteAdvisor:
    def __init__(self, data_dir, public, local):
        self.data_dir = Path(data_dir)
        self.public = public
        self.local = local
        self.pending = False
        self.events = []

    def trace(self, role, sources, route_name, handler):
        event = {'role': role, 'sources': sources, 'route': route_name, 'handler': handler}
        self.events.append(event)
        return '[Роль: {role}; источники: {sources}; маршрут: {route}; обработчик: {handler}]'.format(**event)

    def reply(self, text):
        value = text.strip().lower()
        if self.pending:
            self.pending = False
            if value not in ('да', 'yes'):
                return 'Согласие не получено. Обработка остановлена. Счётчик заглушки: ' + str(self.local.calls)
            document = json.loads((self.data_dir / 'contract.json').read_text())
            try:
                answer = self.local.answer([document])
            except ProviderError as error:
                return f'{error} Внешний API не используется как запасной маршрут.'
            return answer + f'\nВызовы закрытого обработчика: {self.local.calls}'
        branch, topic = route(text)
        if branch == 'public':
            trace = self.trace('Общий консультант', ['PUBLIC'], 'публичный', self.public.label)
            document = json.loads((self.data_dir / 'public.json').read_text())
            try:
                return trace + '\n' + self.public.answer(document, topic)
            except ProviderError as error:
                return trace + '\n' + str(error)
        if branch == 'private':
            self.pending = True
            return self.trace('Помощник по личным условиям', ['CONTRACT: data/contract.json'], 'закрытый', self.local.label) + '\nПередать вымышленный договор только закрытому обработчику? Ответьте да или нет. Отказ остановит обработку.'
        return 'Уточните: общий вопрос об услуге или условия конкретного договора? Например: «Каков стандартный лимит ожидания?»'
