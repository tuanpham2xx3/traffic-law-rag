import importlib
import pytest


def test_rebinding_resolves_consumed_appendices_without_admission():
    m = importlib.import_module('tools.data.train432_appendix_rebinding')
    result = m.build()
    assert len(result['family-rebindings.jsonl']) == 3
    assert {r['resolved_family'] for r in result['family-rebindings.jsonl']} == {
        'ND-67-2023::phu_luc_I', 'TT-12-2025-BCA::phu_luc_IV',
        'TT-19-2026-BXD::phu_luc_06'}
    q = result['corrected-question.jsonl'][0]
    assert 'khảo sát' in q['query']
    assert q['train_admitted'] is False
    assert q['canonical_family'] == 'TT-19-2026-BXD::phu_luc_06'
    assert all(r['consumed_occurrences'] for r in result['family-rebindings.jsonl'])


def test_nonunique_or_missing_quote_is_rejected():
    m = importlib.import_module('tools.data.train432_appendix_rebinding')
    with pytest.raises(ValueError):
        m.match_span('repeat repeat', 'repeat')
    with pytest.raises(ValueError):
        m.match_span('other', 'absent')
