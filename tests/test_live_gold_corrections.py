from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools/eval'))
from score_live_playwright_gold import apply_citation_corrections


def test_correction_changes_only_named_citations_in_copy():
    original = [{'id': 'a', 'expected_answer': 'unchanged', 'expected_citations': ['old'],
                 'relevant_chunk_ids': ['old'], 'required_facts': [{'text': 'fact', 'supported_by': ['old']}]}]
    result = apply_citation_corrections(original, {'corrections': [
        {'case_id': 'a', 'citation_replacements': {'old': 'new'}}]})
    assert original[0]['expected_citations'] == ['old']
    assert result[0]['expected_citations'] == ['new']
    assert result[0]['required_facts'][0] == {'text': 'fact', 'supported_by': ['new']}
    assert result[0]['expected_answer'] == original[0]['expected_answer']


@pytest.mark.parametrize('case_id,replacements', [('missing', {'old': 'new'}), ('a', {'other': 'new'}), ('a', {})])
def test_unknown_correction_fails_closed(case_id, replacements):
    with pytest.raises(ValueError):
        apply_citation_corrections([{'id': 'a', 'expected_citations': ['old']}],
                                  {'corrections': [{'case_id': case_id, 'citation_replacements': replacements}]})
