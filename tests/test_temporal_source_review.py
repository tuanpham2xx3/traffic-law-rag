import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.eval.prepare_temporal_source_review import prepare, collect


def test_preparation_has_eight_unique_witnesses(tmp_path):
    root = tmp_path / 'review'
    records = prepare(root)
    assert len(records) == 8
    assert len({r['source']['chunk_id'] for r in records}) == 8
    assert all(r['source']['text_sha256'] == hashlib.sha256(r['source']['text'].encode()).hexdigest()
               for r in records)
    nd = next(r for r in records if r['source']['chunk_id'].startswith('ND-166'))
    assert len(nd['expected_dates']) == 2
    with pytest.raises(ValueError, match='immutable_output'):
        prepare(root)


def make_success(root):
    records = prepare(root)
    jobs = [{'id': 'source_review_01', 'case_ids': [r['id'] for r in records], 'prompt': 'test'}]
    (root / 'review-jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    reviews = [{'id': r['id'], 'verdict': 'pass', 'reasons': ['Original PDF confirms exact date and target.'],
                'missing_conditions': [], 'source_text_sha256': r['source']['text_sha256'],
                'dates': copy.deepcopy(r['expected_dates'])} for r in records]
    response = {'results': [{'id': 'source_review_01', 'ok': True,
                 'prompt_sha256': hashlib.sha256(b'test').hexdigest(),
                 'response': {'reviews': reviews}}]}
    return records, response


def test_pass_requires_complete_exact_source_date_and_target(tmp_path):
    root = tmp_path / 'review'
    records, response = make_success(root)
    report = collect(root, response)
    assert report['gate'] == 'PASS_SOURCE_DATES'
    assert len(report['approved_source_ids']) == 8
    assert report['current_validity_certified'] is False
    response['results'][0]['response']['reviews'][0]['dates'][0]['date'] = '1900-01-01'
    report = collect(root, response)
    assert report['gate'] == 'STOP_NOT_MET'
    assert len(report['approved_source_ids']) == 7


def test_incomplete_reason_or_duplicate_reviews_cannot_approve(tmp_path):
    root = tmp_path / 'review'
    records, response = make_success(root)
    response['results'][0]['response']['reviews'][0]['reasons'] = []
    assert len(collect(root, response)['approved_source_ids']) == 7
    duplicate = copy.deepcopy(response['results'][0]['response']['reviews'][1])
    response['results'][0]['response']['reviews'].append(duplicate)
    with pytest.raises(ValueError, match='duplicate_review'):
        collect(root, response)
