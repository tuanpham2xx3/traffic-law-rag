import copy
import hashlib
import json

import pytest

from tools.eval.prepare_temporal_relation_review import prepare, collect


def fixture(tmp_path):
    root = tmp_path / 'review'
    records = prepare(root)
    jobs = [{'id': 'relation_review_01', 'case_ids': [r['id'] for r in records], 'prompt': 'source only'}]
    (root / 'review-jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    reviews = [{'id': r['id'], 'verdict': 'pass', 'reasons': ['PDF confirms operative clause and exception.'],
                'missing_conditions': [], 'source_text_sha256': r['source']['text_sha256'],
                'relations': [copy.deepcopy(r['expected_relation'])]} for r in records]
    return root, records, {'results': [{'id': jobs[0]['id'], 'ok': True,
        'prompt_sha256': hashlib.sha256(jobs[0]['prompt'].encode()).hexdigest(),
        'response': {'reviews': reviews}}]}


def test_four_source_only_records_include_target_and_exception(tmp_path):
    root, records, _ = fixture(tmp_path)
    assert len(records) == 4
    assert all('question' not in r and 'expected_answer' not in r for r in records)
    assert {r['expected_relation']['kind'] for r in records} == {'transition', 'repeal', 'amend'}
    amendment = next(r for r in records if r['expected_relation']['kind'] == 'amend')
    assert amendment['supporting_sources'][0]['chunk_id'] == 'TT-51-2025-BCA::dieu_1::0002'
    assert all(r['expected_relation']['quote'] == r['source']['text'] for r in records)
    assert all(r['expected_relation']['effective_date_from_source'] is None for r in records)


def test_complete_relation_reviews_approve_without_currentness(tmp_path):
    root, records, payload = fixture(tmp_path)
    report = collect(root, payload)
    assert report['gate'] == 'PASS_SOURCE_RELATIONS'
    assert len(report['approved_source_ids']) == 4
    assert report['current_validity_certified'] is False
    payload['results'][0]['response']['reviews'][0]['relations'][0]['conditions'] = []
    assert len(collect(root, payload)['approved_source_ids']) == 3


def test_wrong_target_or_empty_reason_cannot_pass(tmp_path):
    root, records, payload = fixture(tmp_path)
    payload['results'][0]['response']['reviews'][0]['relations'][0]['target_doc'] = 'wrong'
    payload['results'][0]['response']['reviews'][1]['reasons'] = []
    assert len(collect(root, payload)['approved_source_ids']) == 2
    payload['results'][0]['prompt_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='prompt_hash'):
        collect(root, payload)
