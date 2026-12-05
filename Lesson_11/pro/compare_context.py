#!/usr/bin/env python3
"""Два реальных публичных GPT-вызова. Никаких закрытых источников."""
import argparse
import json
from pathlib import Path
import re
from advisor.providers import GPT, ProviderError, load_env, public_context


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent / 'evidence/context_comparison.json')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    load_env(root / '.env')
    load_env(root.parent / '.env')
    document = json.loads((root / 'data/public.json').read_text())
    provider = GPT()
    records = []
    for compact in (False, True):
        context = public_context(document, 'waiting', compact)
        try:
            answer = provider.answer(document, 'waiting', compact)
            # Это вспомогательные признаки; смысл дополнительно проверяется человеком.
            checks = {'mentions_two_hours': bool(re.search(r'(?:2|два|двух)\s*час', answer.lower())),
                      'mentions_contract_exception': 'договор' in answer.lower(),
                      'mentions_public_and_p2': 'PUBLIC' in answer and 'P2' in answer}
            records.append({'variant': 'relevant_clauses' if compact else 'full_card', 'sources': [c['id'] for c in context['clauses']],
                            'context_characters': len(json.dumps(context, ensure_ascii=False)), 'answer': answer,
                            'metrics': provider.last_metrics, 'checks': checks, 'actual_external_call': True})
        except ProviderError as error:
            records.append({'variant': 'relevant_clauses' if compact else 'full_card', 'error': str(error), 'actual_successful_call': False})
    report = {'topic': 'Стандартный лимит ожидания', 'sources': ['PUBLIC'], 'note': 'По одному запросу на вариант; время зависит от сети, кеша и провайдера. Проверки текста — вспомогательные, не доказательство корректности.', 'records': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if all('answer' in r and all(r['checks'].values()) for r in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
