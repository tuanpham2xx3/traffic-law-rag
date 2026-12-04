import json

import pytest

from tools.eval.final_shadow_usage import summarize


def test_accounting_preserves_failed_attempts_and_provider_discrepancy(tmp_path):
    p = tmp_path / 'result.json'
    p.write_text(json.dumps({'provider': 'test', 'results': [
        {'id': '1', 'ok': True, 'elapsed_ms': 100, 'usage': {'input_tokens': 10, 'output_tokens': 2, 'total_tokens': 17}},
        {'id': '2', 'ok': False, 'elapsed_ms': 300},
    ]}), encoding='utf-8')
    report = summarize([p])
    assert report['attempts'] == 2
    r = report['runs'][0]
    assert r['ok'] == 1 and r['usage_missing'] == 1
    assert r['reported_total_minus_input_output_thought'] == 5
    assert r['single_call_p95_ms'] == 300
    assert report['not_money_or_quota_estimate']


def test_duplicate_attempt_ids_rejected(tmp_path):
    p = tmp_path / 'result.json'
    p.write_text(json.dumps({'results': [{'id': 'x'}, {'id': 'x'}]}), encoding='utf-8')
    with pytest.raises(ValueError, match='duplicate_attempt_id'):
        summarize([p])
