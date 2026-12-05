import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from advisor.closed import ClosedHandler
from advisor.domain import Case, NeedDetails, applicable_rule, calculate
from advisor.providers import GPT, ProviderError
from advisor.team import ProAdvisor

DATA = Path(__file__).resolve().parents[1] / 'data'


class PublicSpy:
    label = 'Тестовый перехватчик, не GPT'
    def __init__(self):
        self.calls = 0
        self.inputs = []
    def answer(self, document, topic):
        self.calls += 1
        self.inputs.append((document, topic))
        return 'Тестовый ответ PUBLIC P2: 2 часа; договор может менять лимит.'


class TeamTests(unittest.TestCase):
    def app(self, scenario='positive', mode='stub', data=DATA):
        return ProAdvisor(data, PublicSpy(), ClosedHandler(mode, scenario))

    def ready(self, app, minutes=440):
        app.reply(f'/case 2026-12-05 kazan {minutes}')
        app.reply('Проверь договор и если есть простой составь уведомление')
        return app.reply('да')

    def test_positive_handoff_confirmation(self):
        app = self.app()
        answer = self.ready(app)
        self.assertIn('3000', answer)
        self.assertIn('ЧЕРНОВИК', answer)
        self.assertEqual(app.local.calls, 1)
        self.assertEqual(app.public.calls, 0)
        self.assertEqual([e['role'] for e in app.events][-2:], ['Специалист по договору', 'Помощник по обращению'])
        self.assertNotIn('documents', app.last_handoff)
        self.assertNotIn('history', app.last_handoff)
        self.assertIn('подтверждён', app.reply('подтверждаю'))
        self.assertTrue(app.confirmed)

    def test_negative_does_not_draft(self):
        app = self.app('negative')
        self.assertIn('не превышен', self.ready(app, 300))
        self.assertIsNone(app.draft)

    def test_refusal_no_handlers(self):
        app = self.app()
        app.reply('/case 2026-12-05 kazan 440')
        app.reply('нет')
        self.assertEqual(app.local.calls, 0)
        self.assertEqual(app.public.calls, 0)
        self.assertIsNone(app.pending_task)

    def test_insufficient_fixture(self):
        app = self.app('insufficient')
        self.assertIn('недостаточно данных', self.ready(app))
        self.assertIsNone(app.draft)

    def test_unavailable_stops_without_external_fallback(self):
        app = self.app('unavailable')
        self.assertIn('не перенаправляются', self.ready(app))
        self.assertEqual(app.public.calls, 0)
        self.assertIsNone(app.draft)

    def test_plain_stub_stops_dependent_task(self):
        app = self.app(None)
        answer = self.ready(app)
        self.assertIn('Здесь будет ответ Qwen', answer)
        self.assertIsNone(app.draft)

    def test_changed_case_requires_new_consent(self):
        app = self.app()
        self.ready(app)
        app.reply('/case 2026-12-05 kazan 300')
        self.assertIsNone(app.summary)
        self.assertIsNone(app.draft)
        self.assertIsNone(app.consent)
        self.assertEqual(app.local.calls, 1)
        self.assertIn('Нет актуального', app.reply('подтверждаю'))

    def test_addendum_followup_preserves_task_requires_consent(self):
        app = self.app()
        app.reply('/case 2026-12-05 kazan 440')
        app.reply('/documents contract')
        app.reply('Если есть простой составь уведомление')
        answer = app.reply('А по дополнению?')
        self.assertIn('да или нет', answer)
        self.assertEqual(app.selected, ['contract', 'addendum'])
        self.assertIsNotNone(app.pending_task)
        self.assertEqual(app.local.calls, 0)
        self.assertIn('ЧЕРНОВИК', app.reply('да'))

    def test_then_draft_reuses_verified_result(self):
        app = self.app()
        app.reply('/case 2026-12-05 kazan 440')
        app.reply('да')
        self.assertIsNone(app.draft)
        self.assertIn('ЧЕРНОВИК', app.reply('Тогда составь уведомление'))
        self.assertEqual(app.local.calls, 1)

    def test_missing_warehouse_stops_before_model(self):
        app = self.app()
        app.reply('Машина ожидание 5 часов, дата 05.12.2026, склад не указан')
        answer = app.reply('да')
        self.assertIn('Нужны дата', answer)
        self.assertEqual(app.local.calls, 0)

    def test_missing_selected_addendum_stops(self):
        with tempfile.TemporaryDirectory() as directory:
            shutil.copy(DATA / 'contract.json', directory)
            app = self.app(data=directory)
            self.assertIn('Не найден выбранный', self.ready(app))
            self.assertEqual(app.local.calls, 0)

    def test_document_change_between_prompt_and_yes(self):
        with tempfile.TemporaryDirectory() as directory:
            for path in DATA.glob('*.json'):
                shutil.copy(path, directory)
            app = self.app(data=directory)
            app.reply('/case 2026-12-05 kazan 440')
            path = Path(directory) / 'addendum.json'
            path.write_text(path.read_text() + '\n')
            self.assertIn('Объём изменился', app.reply('да'))
            self.assertEqual(app.local.calls, 0)

    def test_document_change_after_draft_blocks_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            for path in DATA.glob('*.json'):
                shutil.copy(path, directory)
            app = self.app(data=directory)
            self.ready(app)
            path = Path(directory) / 'addendum.json'
            path.write_text(path.read_text() + '\n')
            self.assertIn('Нет актуального', app.reply('подтверждаю'))
            self.assertFalse(app.confirmed)

    def test_mixed_question_stays_closed(self):
        app = self.app()
        app.reply('Каков стандартный лимит и что у клиента в договоре?')
        self.assertEqual(app.public.calls, 0)

    def test_public_after_private_has_no_private_payload(self):
        with patch.dict('os.environ', {'PUBLIC_API_KEY': 'test-only'}, clear=True):
            with patch('advisor.providers.post_json', return_value={'choices': [{'message': {'content': 'PUBLIC P2'}}]}) as request:
                app = ProAdvisor(DATA, GPT(), ClosedHandler('stub', 'positive'))
                self.ready(app)
                app.reply('Каков стандартный лимит ожидания?')
                wire = json.dumps(request.call_args.args[1], ensure_ascii=False)
        for forbidden in ('СеверТорг', 'Иван', 'ТК-101', 'CONTRACT', '440', 'history'):
            self.assertNotIn(forbidden, wire)

    def test_fake_qwen_extraction_is_rejected(self):
        app = self.app(None, 'qwen')
        with patch.object(app.local, 'extract', return_value={'status': 'supported', 'free_minutes': 1}):
            self.assertIn('не подтверждён', self.ready(app))
        self.assertIsNone(app.draft)

    def test_real_qwen_network_failure_no_gpt(self):
        app = self.app(None, 'qwen')
        with patch('advisor.closed.post_json', side_effect=ProviderError('Недоступен')):
            self.assertIn('не перенаправляются', self.ready(app))
        self.assertEqual(app.public.calls, 0)

    def test_remote_local_endpoint_rejected_before_network(self):
        app = self.app(None, 'qwen')
        with patch.dict('os.environ', {'OLLAMA_URL': 'https://external.invalid'}), patch('advisor.closed.post_json') as network:
            self.assertIn('loopback', self.ready(app))
            network.assert_not_called()

    def test_invalid_cli_input_no_processing(self):
        app = self.app()
        for command in ['/case 2026-99-99 kazan 10', '/case 2026-12-05 unknown 10', '/case 2026-12-05 kazan -1']:
            self.assertIn('Некорректные', app.reply(command))
        self.assertEqual(app.local.calls, 0)


class CalculationTests(unittest.TestCase):
    def setUp(self):
        self.documents = [json.loads((DATA / (name + '.json')).read_text()) for name in ('contract', 'addendum')]

    def test_addendum_date_and_warehouse(self):
        for trip_date, warehouse, expected in [('2026-09-10', 'kazan', 240), ('2026-10-01', 'kazan', 360), ('2026-12-05', 'other', 240)]:
            with self.subTest(date=trip_date, warehouse=warehouse):
                self.assertEqual(applicable_rule(self.documents, Case(trip_date, warehouse, 300))['free_minutes'], expected)

    def test_rounding_boundaries(self):
        for duration, hours in [(359, 0), (360, 0), (361, 1), (420, 1), (421, 2), (440, 2)]:
            with self.subTest(duration=duration):
                case = Case('2026-12-05', 'kazan', duration)
                summary = calculate(applicable_rule(self.documents, case), case)
                self.assertEqual(summary['billable_hours'], hours)
                self.assertEqual(summary['amount_rub'], hours * 1500)

    def test_unknown_warehouse_or_before_contract(self):
        for case in [Case('2026-12-05', None, 300), Case('2026-08-31', 'kazan', 300)]:
            with self.assertRaises(NeedDetails):
                applicable_rule(self.documents, case)

class ReviewRegressionTests(unittest.TestCase):
    app = TeamTests.app
    ready = TeamTests.ready
    def test_unknown_warehouse_change_invalidates_prior_draft(self):
        app = self.app()
        self.ready(app)
        answer = app.reply('Теперь склад Москва, составь уведомление')
        self.assertIn('да или нет', answer)
        self.assertIsNone(app.case.warehouse)
        self.assertIsNone(app.draft)
        self.assertIsNone(app.consent)
        self.assertEqual(app.local.calls, 1)

    def test_loading_change_cannot_confirm_old_unloading_draft(self):
        app = self.app()
        self.ready(app)
        app.reply('Теперь погрузка')
        self.assertIsNone(app.draft)
        self.assertIn('Нет актуального', app.reply('подтверждаю'))

    def test_decimal_duration_is_not_parsed_as_fractional_digits(self):
        app = self.app()
        self.ready(app)
        self.assertIn('Дробная', app.reply('А если ожидание 1,5 часа?'))
        self.assertIsNone(app.case.minutes)
        self.assertIsNone(app.consent)
        self.assertIsNone(app.draft)

class FollowupGuardTests(unittest.TestCase):
    app = TeamTests.app
    ready = TeamTests.ready

    def test_addendum_with_new_client_cannot_reuse_old_client(self):
        for name in ('Альфа', 'альфа'):
            with self.subTest(name=name):
                app = self.app()
                self.ready(app)
                answer = app.reply(f'А по дополнению для клиента {name} составь уведомление')
                self.assertIn('ТК-101', answer)
                self.assertFalse(app.client_supported)
                self.assertIsNone(app.draft)
                app.reply('да')
                self.assertIsNone(app.draft)
                self.assertEqual(app.local.calls, 1)

    def test_addendum_with_loading_cannot_reuse_unloading(self):
        app = self.app()
        self.ready(app)
        self.assertIn('только выгрузку', app.reply('А по дополнению для погрузки составь уведомление'))
        self.assertIsNone(app.draft)
        self.assertIsNone(app.consent)

    def test_unrecognized_change_does_not_leave_confirmable_draft(self):
        app = self.app()
        self.ready(app)
        app.reply('теперь ожидание полтора часа')
        self.assertIsNone(app.draft)
        self.assertIn('Нет актуального', app.reply('подтверждаю'))

    def test_negative_followup_does_not_leave_pending_notice(self):
        app = self.app('negative')
        self.ready(app, 300)
        app.reply('Тогда составь уведомление')
        self.assertIsNone(app.pending_task)
        self.assertIsNone(app.draft)


if __name__ == '__main__':
    unittest.main()
