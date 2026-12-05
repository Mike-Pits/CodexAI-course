"""Детерминированная проверка учебных условий. Источник значений — документы JSON."""
from dataclasses import asdict, dataclass
from datetime import date
import hashlib
import json
from pathlib import Path


class NeedDetails(Exception):
    pass


@dataclass
class Case:
    date: str | None = None
    warehouse: str | None = None
    minutes: int | None = None

    def to_dict(self):
        return asdict(self)


WAREHOUSES = {'kazan': 'Казань, ул. Учебная, 10', 'other': 'другой склад (вне области дополнения №1)'}


def load_documents(data_dir, selected):
    documents = []
    for name in selected:
        path = Path(data_dir) / (name + '.json')
        if not path.exists():
            raise NeedDetails(f'Не найден выбранный документ: {name}. Нельзя молча исключить его из проверки.')
        try:
            documents.append(json.loads(path.read_text()))
        except (ValueError, OSError):
            raise NeedDetails(f'Не удалось прочитать документ {name}.') from None
    return documents


def fingerprint(data_dir, selected, case, mode, scenario):
    hashes = []
    for name in selected:
        path = Path(data_dir) / (name + '.json')
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except FileNotFoundError:
            digest = 'missing'
        hashes.append((name, digest))
    content = json.dumps([hashes, case.to_dict(), mode, scenario], sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def applicable_rule(documents, case):
    if case.date is None or case.warehouse is None or case.minutes is None:
        raise NeedDetails('Нужны дата выгрузки, склад и длительность ожидания. Используйте /case 2026-12-05 kazan 440. Склады: kazan или other.')
    if case.warehouse not in WAREHOUSES or type(case.minutes) is not int or not 0 <= case.minutes <= 10080:
        raise NeedDetails('Неизвестный склад или недопустимая длительность (0–10080 минут).')
    try:
        trip_date = date.fromisoformat(case.date)
    except ValueError:
        raise NeedDetails('Дата должна быть в формате ГГГГ-ММ-ДД.') from None
    contract = next((d for d in documents if d['id'] == 'CONTRACT'), None)
    if not contract or not contract.get('signed'):
        raise NeedDetails('Нет подписанного договора.')
    if trip_date < date.fromisoformat(contract['effective_from']):
        raise NeedDetails('Договор ещё не действовал в дату выгрузки.')
    clauses = {c['id']: c for c in contract['clauses']}
    chosen = clauses['C4.1']
    for addition in (d for d in documents if d['id'] == 'ADDENDUM'):
        if addition.get('contract_number') != contract['number'] or not addition.get('signed'):
            raise NeedDetails('Дополнение не подписано или относится к другому договору.')
        if trip_date >= date.fromisoformat(addition['effective_from']):
            for clause in addition['clauses']:
                if clause.get('warehouse') == case.warehouse:
                    chosen = clause
    return {'free_minutes': chosen['free_minutes'], 'rate_rub': clauses['C4.2']['rate_rub'], 'limit_source': chosen['id'], 'limit_quote': chosen['text'], 'rate_source': 'C4.2', 'rate_quote': clauses['C4.2']['text']}


def calculate(rule, case):
    excess = max(0, case.minutes - rule['free_minutes'])
    hours = (excess + 59) // 60
    return {'outcome': 'positive' if excess else 'negative', 'excess_minutes': excess, 'billable_hours': hours, 'amount_rub': hours * rule['rate_rub'], **rule}


def validate_extraction(result, rule):
    if result.get('status') != 'supported':
        raise NeedDetails('Закрытый обработчик сообщил: недостаточно данных. Зависимое поручение остановлено.')
    for key, expected in rule.items():
        if type(result.get(key)) is not type(expected) or result[key] != expected:
            raise NeedDetails(f'Вывод закрытого обработчика не подтверждён документами: поле {key}. Расчёт и черновик остановлены.')


def make_draft(summary, case, identity):
    """Третья роль получает итог, реквизиты и параметры рейса, а не весь договор."""
    return (f'ЧЕРНОВИК — требуется проверка менеджером\n'
            f'Кому: {identity["client"]}, {identity["contact"]}\n'
            f'Тема: ожидание на выгрузке по договору {identity["number"]}\n'
            f'По представленным данным выгрузки {case.date}, склад: {WAREHOUSES[case.warehouse]}, '
            f'ожидание составило {case.minutes} мин. Бесплатный лимит — {summary["free_minutes"]} мин. '
            f'Превышение — {summary["excess_minutes"]} мин., оплачиваемых часов — {summary["billable_hours"]}. '
            f'Предварительная сумма — {summary["amount_rub"]} руб. без НДС. '
            f'Основание: {summary["limit_source"]}, {summary["rate_source"]} договора и выбранных дополнений. '
            f'Просим сверить время с отметками в транспортных документах.\n'
            'Для подтверждения напишите «подтверждаю». Сообщение никуда не отправляется.')
