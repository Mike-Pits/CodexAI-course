import json
import re
from .core import LiteAdvisor, route
from .domain import (Case, NeedDetails, WAREHOUSES, applicable_rule, calculate,
                     fingerprint, load_documents, make_draft, validate_extraction)
from .providers import ProviderError

HELP = '''Команды:
/case 2026-12-05 kazan 440 — дата выгрузки, склад, минуты ожидания
Склады: kazan = Казань, ул. Учебная, 10; other = вне области дополнения.
/documents all — договор и дополнение; /documents contract — только договор
/status — память и счётчики; /new — очистить память; /exit — выйти
Примеры: «Каков стандартный лимит ожидания?»; «Проверь мой договор и, если есть платный простой, составь уведомление»; «А по дополнению?»; «Тогда составь уведомление».
Поддерживаются только вымышленный ТК-101, выгрузка и две категории склада. Другие условия требуют уточнения, а не предположения.'''


class ProAdvisor(LiteAdvisor):
    def __init__(self, data_dir, public, local):
        super().__init__(data_dir, public, local)
        self.case = Case()
        self.selected = ['contract', 'addendum']
        self.topic = 'простой на выгрузке'
        self.consent = None
        self.consent_requested = None
        self.summary = None
        self.summary_scope = None
        self.pending_task = None
        self.draft = None
        self.confirmed = False
        self.last_handoff = None
        self.client_supported = True

    def scope(self):
        return fingerprint(self.data_dir, self.selected, self.case, self.local.mode, self.local.scenario)

    def invalidate(self):
        self.pending = False
        self.consent = None
        self.consent_requested = None
        self.summary = None
        self.summary_scope = None
        self.draft = None
        self.confirmed = False
        self.last_handoff = None

    def status(self):
        return json.dumps({'topic': self.topic, 'case': self.case.to_dict(), 'documents': self.selected,
                           'conclusion': self.summary, 'pending_task': self.pending_task,
                           'draft_confirmed': self.confirmed, 'stub_or_qwen_calls': self.local.calls,
                           'public_calls': self.public.calls,
                           'client_supported': self.client_supported,
                           'last_closed_metrics': self.local.last_metrics,
                           'last_closed_extraction': self.local.last_result,
                           'consent_current': self.consent is not None and self.consent == self.scope()}, ensure_ascii=False, indent=2)

    def ask_consent(self):
        self.consent_requested = self.scope()
        self.pending = True
        return (self.trace('Специалист по договору', self.selected, 'закрытый', self.local.label)
                + '\nПередаются выбранные документы и параметры выгрузки: '
                + json.dumps(self.case.to_dict(), ensure_ascii=False)
                + '\nТема: простой на выгрузке. Документы: ' + ', '.join('data/' + n + '.json' for n in self.selected)
                + '\nСогласны на обработку этого объёма закрытым обработчиком? Ответьте да или нет.')

    def process_closed(self):
        if not self.client_supported:
            return 'Клиент не выбран из учебной базы. Только /new вернёт к СеверТорг, ТК-101.'
        if self.consent != self.scope():
            return self.ask_consent()
        trace = self.trace('Специалист по договору', self.selected, 'закрытый', self.local.label)
        self.summary = None
        self.summary_scope = None
        self.draft = None
        self.confirmed = False
        self.last_handoff = None
        try:
            documents = load_documents(self.data_dir, self.selected)
            rule = applicable_rule(documents, self.case)
            result = self.local.extract(documents, self.case)
            if result.get('status') == 'not_connected':
                self.summary = None
                return trace + '\n' + result['message'] + '\nЗависимое поручение остановлено: реального вывода нет.'
            label = result.get('test_label', 'Реальный ответ локальной Qwen; выполнена программная проверка.')
            validate_extraction(result, rule)
            summary = calculate(rule, self.case)
            if 'test_outcome' in result and result['test_outcome'] != summary['outcome']:
                raise NeedDetails('Тестовый исход не соответствует условиям примера. positive: kazan 440; negative: kazan 300.')
            if self.consent != self.scope():
                self.invalidate()
                return 'Документы изменились во время обработки. Вывод сброшен.\n' + self.ask_consent()
            self.summary = summary
            self.summary_scope = self.scope()
            answer = (trace + '\n' + label + '\n'
                      + f'По выбранным документам бесплатный лимит: {summary["free_minutes"]} мин.; '
                      + f'превышение: {summary["excess_minutes"]} мин.; оплачиваемых часов: {summary["billable_hours"]}; '
                      + f'сумма: {summary["amount_rub"]} руб. без НДС.\n'
                      + f'Основания: {summary["limit_source"]}: {summary["limit_quote"]}\n'
                      + f'{summary["rate_source"]}: {summary["rate_quote"]}')
            if summary['outcome'] == 'negative':
                self.pending_task = None
                return answer + '\nБесплатный лимит не превышен. Условие для уведомления не выполнено, черновик не создаётся.'
            if self.pending_task:
                return answer + '\n' + self.create_draft(documents)
            return answer + '\nМожно запросить черновик: «Тогда составь уведомление».'
        except NeedDetails as error:
            self.summary = None
            self.draft = None
            return trace + '\n' + str(error)
        except ProviderError as error:
            self.summary = None
            self.draft = None
            return trace + '\n' + str(error) + '\nЗависимое поручение остановлено. Закрытые документы во внешний API не перенаправляются.'

    def create_draft(self, documents=None):
        if not self.summary or self.summary_scope != self.scope() or self.consent != self.scope():
            self.invalidate()
            return self.ask_consent()
        if self.summary['outcome'] != 'positive':
            self.pending_task = None
            return 'Нет подтверждённого превышения лимита. Черновик не создаётся.'
        if self.selected != ['contract', 'addendum']:
            return 'Для итогового черновика требуется проверить договор вместе с дополнением: /documents all.'
        documents = documents or load_documents(self.data_dir, self.selected)
        contract = next(d for d in documents if d['id'] == 'CONTRACT')
        identity = {k: contract[k] for k in ('client', 'contact', 'number')}
        # Явная передача между ролями: без документов и без истории.
        self.last_handoff = {'verified_summary': self.summary.copy(), 'case': self.case.to_dict(), 'identity': identity}
        self.draft = make_draft(self.summary, self.case, identity)
        self.confirmed = False
        self.pending_task = 'подтверждение черновика'
        return self.trace('Помощник по обращению', [self.summary['limit_source'], self.summary['rate_source']], 'локальный шаблон', 'Python, без модельного вызова') + '\n' + self.draft

    def update_case_command(self, text):
        self.invalidate()
        parts = text.split()
        if len(parts) != 4:
            return 'Формат: /case 2026-12-05 kazan 440'
        try:
            from datetime import date
            date.fromisoformat(parts[1])
            minutes = int(parts[3])
            if parts[2] not in WAREHOUSES or not 0 <= minutes <= 10080:
                raise ValueError()
        except ValueError:
            return 'Некорректные данные. Нужны дата ГГГГ-ММ-ДД, kazan/other и 0–10080 минут.'
        self.case = Case(parts[1], parts[2], minutes)
        self.invalidate()
        return 'Параметры обновлены. Старый вывод и согласие сброшены.\n' + self.ask_consent()

    def parse_details(self, text):
        """Ограниченный ввод естественным языком; /case даёт однозначный ввод."""
        value = text.lower().replace('ё', 'е')
        previous = self.case.to_dict()
        if re.search(r'\d+[,.]\d+\s*(?:час|ч\b|мин)', value) or re.search(r'[-−]\s*\d+\s*(?:час|ч\b|мин)', value):
            self.case.minutes = None
            self.invalidate()
            raise NeedDetails('Дробная или отрицательная длительность не поддерживается. Укажите целые минуты через /case; старый расчёт сброшен.')
        if 'другая перевозка' in value or 'другой рейс' in value:
            self.case = Case()
        match = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', value)
        if match:
            self.case.date = match[1]
        else:
            match = re.search(r'\b(\d{2})\.(\d{2})\.(\d{4})\b', value)
            if match:
                self.case.date = f'{match[3]}-{match[2]}-{match[1]}'
        if 'склад не указан' in value or 'склад неизвестен' in value:
            self.case.warehouse = None
        elif 'казан' in value and ('учебная' in value or 'тот же склад' in value):
            self.case.warehouse = 'kazan'
        elif 'другой склад' in value or 'другом склад' in value:
            self.case.warehouse = 'other'
        elif 'склад' in value and not any(s in value for s in ('том же склад', 'тот же склад')):
            self.case.warehouse = None
        if any(s in value for s in ('ожидан', 'ждала', 'простоя', 'а если')):
            hours = re.search(r'(?<![\d-])(\d+)\s*(?:час|ч\b)', value)
            minutes = re.search(r'(?<![\d-])(\d+)\s*(?:минут|мин\b)', value)
            if hours or minutes:
                self.case.minutes = (int(hours[1]) * 60 if hours else 0) + (int(minutes[1]) if minutes else 0)
            elif value.startswith(('теперь', 'а если', 'измени')) and 'ожидан' in value:
                self.case.minutes = None
                self.invalidate()
                raise NeedDetails('Длительность не распознана. Укажите целые минуты через /case; старый расчёт сброшен.')
        if previous != self.case.to_dict():
            self.invalidate()

    def reply(self, text):
        text = text.strip()
        value = text.lower().replace('ё', 'е')
        if value == '/help':
            return HELP
        if value == '/status':
            return self.status()
        if value == '/new':
            self.client_supported = True
            self.case = Case()
            self.selected = ['contract', 'addendum']
            self.pending_task = None
            self.pending = False
            self.invalidate()
            return 'Память очищена. Счётчики вызовов сохранены.'
        if value.startswith('/case'):
            return self.update_case_command(text)
        if 'погрузк' in value:
            self.invalidate()
            self.case = Case()
            return 'Этот прототип поддерживает только выгрузку. Условия погрузки не определены; расчёт остановлен.'
        named_client = re.search(r'(?:клиент[ау]?|заказчик[ау]?|ооо)\s+[«\"“]?([а-яa-z][\w-]*)', value)
        generic_words = {'в', 'по', 'на', 'из', 'и', 'с', 'у', 'есть', 'нет', 'этого', 'нашего', 'моего'}
        unsupported_name = named_client is not None and named_client[1] not in generic_words | {'северторг'}
        if 'другой клиент' in value or 'другой заказчик' in value or unsupported_name or re.search(r'тк[-–](?!101\b)\d+', value):
            self.invalidate()
            self.case = Case()
            self.client_supported = False
            return 'Поддерживается только вымышленный клиент СеверТорг и договор ТК-101. Выберите /new для возврата к учебному примеру.'
        if value.startswith('/documents') or 'а по дополнению' in value:
            if value.startswith('/documents') and value not in ('/documents all', '/documents contract'):
                return 'Допустимо: /documents all или /documents contract'
            self.selected = ['contract'] if value == '/documents contract' else ['contract', 'addendum']
            self.invalidate()
            if not value.startswith('/documents'):
                try:
                    self.parse_details(text)
                except NeedDetails as error:
                    return str(error)
                if any(word in value for word in ('составь', 'подготовь', 'черновик', 'уведомлен')):
                    self.pending_task = 'если есть превышение — подготовить уведомление'
            return 'Состав источников обновлён; вывод и согласие перепроверяются.\n' + self.ask_consent()
        if value in ('нет', 'не согласен', 'отказываюсь', 'отмена'):
            self.pending = False
            self.pending_task = None
            self.invalidate()
            return f'Обработка отменена. Согласие отозвано. Вызовы закрытого обработчика: {self.local.calls}. Внешних вызовов нет.'
        if value == 'да':
            if not self.pending or self.consent_requested is None:
                return 'Сейчас нет запроса согласия. Сначала задайте вопрос или параметры выгрузки.'
            if self.consent_requested != self.scope():
                self.invalidate()
                return 'Объём изменился после запроса согласия. Подтвердите новый объём.\n' + self.ask_consent()
            self.pending = False
            self.consent = self.consent_requested
            return self.process_closed()
        if value == 'подтверждаю':
            if self.draft and self.summary_scope == self.scope() and self.consent == self.scope():
                self.confirmed = True
                self.pending_task = None
                return 'Черновик подтверждён менеджером. Реальной отправки нет.'
            self.draft = None
            return 'Нет актуального черновика для подтверждения. Сначала перепроверьте условия.'
        branch, topic = route(text)
        if branch == 'public':
            trace = self.trace('Общий консультант', ['PUBLIC'], 'публичный', self.public.label)
            try:
                return trace + '\n' + self.public.answer(json.loads((self.data_dir / 'public.json').read_text()), topic)
            except ProviderError as error:
                return trace + '\n' + str(error)
        action = any(word in value for word in ('составь', 'подготовь', 'черновик', 'уведомлен'))
        followup = value.startswith(('а если', 'а по', 'тогда'))
        if branch != 'private' and not followup and not action:
            self.invalidate()
            return 'Уточните общий вопрос или условия договора. Для примеров: /help'
        if action:
            self.pending_task = 'если есть превышение — подготовить уведомление'
        try:
            self.parse_details(text)
        except NeedDetails as error:
            return str(error)
        if self.summary_scope is not None and self.summary_scope != self.scope():
            self.invalidate()
        if self.summary and action and self.consent == self.scope():
            return self.create_draft()
        return self.process_closed()
