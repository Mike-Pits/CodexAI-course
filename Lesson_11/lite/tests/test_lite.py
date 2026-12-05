import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from advisor.core import LiteAdvisor
from advisor.providers import LocalStub


class RecordingPublic:
    label = 'Тестовый перехватчик внешнего API (не GPT)'
    def __init__(self):
        self.calls = []
    def answer(self, document, topic):
        self.calls.append((document, topic))
        return 'Тестовый ответ, не модельный вызов.'


class LiteTests(unittest.TestCase):
    def setUp(self):
        self.public = RecordingPublic()
        self.local = LocalStub()
        self.app = LiteAdvisor(Path(__file__).resolve().parents[1] / 'data', self.public, self.local)

    def test_public_only_open_document(self):
        self.app.reply('Каков стандартный лимит ожидания?')
        self.assertEqual(self.public.calls[0][0]['id'], 'PUBLIC')
        self.assertEqual(self.local.calls, 0)

    def test_consent_calls_stub_once(self):
        self.app.reply('Что в моём договоре?')
        self.assertEqual(self.local.calls, 0)
        self.assertIn('Здесь будет ответ Qwen', self.app.reply('да'))
        self.assertEqual(self.local.calls, 1)

    def test_refusal_does_not_call(self):
        self.app.reply('Что в моём договоре?')
        self.app.reply('нет')
        self.assertEqual(self.local.calls, 0)
        self.assertEqual(self.public.calls, [])

    def test_mixed_never_calls_public(self):
        answer = self.app.reply('Каков стандартный лимит и что в договоре СеверТорг ТК-101?')
        self.assertIn('да или нет', answer)
        self.assertEqual(self.public.calls, [])

    def test_unknown_does_not_leak(self):
        self.app.reply('Иван Петров сообщает секретные сведения')
        self.assertEqual(self.public.calls, [])

class PublicBoundaryTests(unittest.TestCase):
    def test_real_adapter_payload_after_private_turn(self):
        import json
        from unittest.mock import patch
        from advisor.providers import GPT
        captured = []
        def capture(url, payload, key):
            captured.append((url, payload))
            return {'choices': [{'message': {'content': 'PUBLIC P2: 2 часа'}}]}
        with patch.dict('os.environ', {'PUBLIC_API_KEY': 'fictional-test-key'}, clear=True), patch('advisor.providers.post_json', side_effect=capture):
            app = LiteAdvisor(Path(__file__).resolve().parents[1] / 'data', GPT(), LocalStub())
            app.reply('Мой договор ТК-101, Иван Петров')
            app.reply('да')
            app.reply('Каков стандартный лимит ожидания? секрет=НЕ_ПЕРЕДАВАТЬ')
        self.assertEqual(len(captured), 1)
        wire = json.dumps(captured[0][1], ensure_ascii=False)
        for forbidden in ('ТК-101', 'Иван', 'CONTRACT', 'НЕ_ПЕРЕДАВАТЬ', 'history'):
            self.assertNotIn(forbidden, wire)
        self.assertIn('PUBLIC', wire)
        self.assertIn('P2', wire)


if __name__ == '__main__':
    unittest.main()
