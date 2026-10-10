from tools.eval.compare_gold100_source_reviews import compare
from tools.eval.compare_gold100_source_reviews import main
import sys
import pytest


def row(cid, status='pending', question='q', chunk='DOC::dieu_1'):
    return {'status': status, 'case': {'id': cid, 'question': question,
            'expected_answer': 'answer', 'required_facts': [],
            'source': {'chunk_id': chunk, 'split_family': 'DOC::dieu_1'}}}


def test_counts_changes_without_rag_or_accuracy_claim():
    result = compare({'rows': [row('a')]}, {'rows': [row('a', 'AI-reviewed source-relative', 'new', 'DOC2::dieu_2')]})
    assert result['transitions'] == {'pending -> AI-reviewed source-relative': 1}
    assert result['changed_counts'] == {'question': 1, 'source_chunk': 1}
    assert result['before_source_groups'] == {'DOC::dieu_1': 1}
    assert not result['matched_rag_experiment'] and not result['be_accuracy_measured']
    assert result['confidence_intervals'] is None


def test_missing_cases_retained_and_incomplete_denominator_reported():
    result = compare({'rows': [row('a'), row('b')]}, {'rows': [row('a')]})
    assert result['union_cases'] == 2 and len(result['rows']) == 2
    assert {'id': 'b', 'error': 'missing_after'} in result['errors']
    assert any(error['error'] == 'incomplete100_denominator' for error in result['errors'])
    assert result['rows'][1]['after_status'] == 'missing'


@pytest.mark.parametrize('name', ['../report.json', 'sub/report.json', r'sub\report.json',
                                 'C:report.json', 'report.txt', ''])
def test_report_name_requires_json_basename(name, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['compare', '--before-dir', str(tmp_path),
        '--after-dir', str(tmp_path), '--output', str(tmp_path / 'out.json'),
        '--after-report-name', name])
    with pytest.raises(ValueError, match='invalid_report_basename'):
        main()
    assert not (tmp_path / 'out.json').exists()
