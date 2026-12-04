"""Blank metadata replay preserves exact text and remains a shadow review."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.eval.proposition_shadow import main
from tools.eval.proposition_whitespace_replay import normalize_blank_metadata, prepare, report
from traffic_rag.runtime.proposition_review import digest, validate_partition, validate_review
from traffic_rag.runtime.semantic_coverage import CoverageContractError


BODY = 'Drivers must hold a valid licence.'
BLANK = ' \n\t'


def segment(quote=BLANK, kind='nonlegal', **changes):
    return {'quote': quote, 'kind': kind, 'subject': None, 'action': None,
            'conditions': None, 'quantities': [], **changes}


def raw_partition():
    return {'segments': [segment(), segment(BODY, 'factual', subject='drivers',
                                          action='hold licence', conditions='')]}


def test_blank_metadata_normalization_is_a_deep_copy_with_explicit_changes():
    raw = raw_partition()
    original = copy.deepcopy(raw)
    effective, changes = normalize_blank_metadata(raw)
    assert raw == original
    assert effective is not raw and effective['segments'] is not raw['segments']
    assert effective['segments'][1] is not raw['segments'][1]
    assert effective['segments'][0] == segment(subject='', action='', conditions='')
    assert changes == [{'segment_index': 0, 'field': field, 'from': None, 'to': ''}
                       for field in ('subject', 'action', 'conditions')]
    effective['segments'][1]['quantities'].append({'value': 'mutation'})
    assert raw == original


def test_effective_partition_keeps_exact_text_offsets_and_hash():
    raw = raw_partition()
    with pytest.raises(CoverageContractError):
        validate_partition(raw, BLANK + BODY)
    effective, _ = normalize_blank_metadata(raw)
    validated = validate_partition(effective, BLANK + BODY)
    assert validated['draft_sha256'] == digest(BLANK + BODY)
    assert [s['quote'] for s in validated['segments']] == [BLANK, BODY]
    assert [(s['start'], s['end']) for s in validated['segments']] == [
        (0, len(BLANK)), (len(BLANK), len(BLANK + BODY))]
    assert normalize_blank_metadata(effective) == (effective, [])


@pytest.mark.parametrize('item', [
    segment(kind='factual'), segment(kind='unmapped'), segment('Hello!'),
    segment(''), segment(None), segment(123), segment([]), segment(kind=None),
    segment(' Drivers may ignore speed limits. '), None, [],
])
def test_nonblank_or_nonlegal_or_malformed_segments_are_never_normalized(item):
    raw = {'segments': [item]}
    original = copy.deepcopy(raw)
    assert normalize_blank_metadata(raw) == (original, [])
    assert raw == original


@pytest.mark.parametrize('raw', [None, [], 'payload', {}, {'segments': None}, {'segments': {}}])
def test_malformed_payload_is_preserved(raw):
    original = copy.deepcopy(raw)
    assert normalize_blank_metadata(raw) == (original, [])
    assert raw == original


@pytest.mark.parametrize('field,value', [
    ('subject', 1), ('action', []), ('conditions', {}), ('quantities', None),
    ('quantities', 'none'), ('quantities', [None]),
])
def test_wrong_types_and_quantities_are_not_repaired(field, value):
    item = {**segment(subject='', action='', conditions=''), field: value}
    effective, changes = normalize_blank_metadata({'segments': [item]})
    assert effective['segments'][0][field] == value
    assert changes == []
    with pytest.raises(CoverageContractError):
        validate_partition(effective, BLANK)


@pytest.mark.parametrize('field', ['subject', 'action', 'conditions'])
def test_missing_metadata_keys_remain_missing(field):
    item = segment(subject='', action='', conditions='')
    del item[field]
    effective, changes = normalize_blank_metadata({'segments': [item]})
    assert field not in effective['segments'][0] and changes == []
    with pytest.raises(CoverageContractError):
        validate_partition(effective, BLANK)


def test_invented_claim_hidden_as_nonlegal_is_not_supported_by_blank_repair():
    invented = 'Drivers may ignore all speed limits.'
    payload = {'segments': [segment(), segment(invented, subject='', action='', conditions='')]}
    effective, changes = normalize_blank_metadata(payload)
    assert {change['segment_index'] for change in changes} == {0}
    assert effective['segments'][1] == payload['segments'][1]
    partition = validate_partition(effective, BLANK + invented)
    review = {'checks': [
        {'id': 'p1', 'status': 'nonlegal', 'bindings': [], 'reason': 'Whitespace only.'},
        {'id': 'p2', 'status': 'unsupported', 'bindings': [], 'reason': 'Extraction hides a legal assertion.'},
    ]}
    result = validate_review(review, BLANK + invented, ['rule-1'],
                             [{'chunk_id': 'rule-1', 'text': BODY}], partition)
    assert result['supported_advisory'] is False and result['shadow_only'] is True


@pytest.fixture
def parent_run(tmp_path):
    fixture = tmp_path / 'fixture.json'
    fixture.write_text(json.dumps({'cases': [{
        'id': 'real-1', 'question': 'What must drivers hold?', 'draft': BLANK + BODY,
        'cited_ids': ['rule-1'], 'admitted_chunks': [{'chunk_id': 'rule-1', 'text': BODY}],
        'expected_supported': True,
    }]}), encoding='utf-8')
    parent = tmp_path / 'parent'
    main('prepare', parent, fixture)
    job = json.loads((parent / 'extract-jobs.json').read_text(encoding='utf-8'))[0]
    (parent / 'extract-results.json').write_text(json.dumps({'results': [{
        'id': 'real-1', 'ok': True,
        'prompt_sha256': hashlib.sha256(job['prompt'].encode()).hexdigest(),
        'response': raw_partition(),
    }]}), encoding='utf-8')
    (parent / 'report.json').write_text(json.dumps({'rows': [{'id': 'real-1', 'evaluated': False}]}), encoding='utf-8')
    return parent, tmp_path / 'replay'


def test_replay_prepare_and_report_pin_sources_and_preserve_raw_parent(parent_run):
    parent, root = parent_run
    original = {p.name: p.read_bytes() for p in parent.iterdir()}
    assert prepare(parent, root) == {'recovered_partitions': 1, 'review_jobs': 1, 'additional_extraction_calls': 0}
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['shadow_only'] is True
    for path, pinned_hash in manifest['pins'].items():
        assert pinned_hash == hashlib.sha256(Path(path).read_bytes()).hexdigest()
    assert all(str(parent / name) in manifest['pins'] for name in original)
    job = json.loads((root / 'jobs.json').read_text(encoding='utf-8'))[0]
    checks = [
        {'id': 'p1', 'status': 'nonlegal', 'bindings': [], 'reason': 'Whitespace only.'},
        {'id': 'p2', 'status': 'supported', 'bindings': [{'chunk_id': 'rule-1', 'source_quote': BODY}], 'reason': 'Exact source.'},
    ]
    (root / 'results.json').write_text(json.dumps({'results': [{
        'id': 'real-1', 'ok': True, 'prompt_sha256': hashlib.sha256(job['prompt'].encode()).hexdigest(),
        'response': {'checks': checks},
    }]}), encoding='utf-8')
    assert report(root) == {'recovered_final_reviews': 1, 'matched': 1}
    output = json.loads((root / 'report.json').read_text(encoding='utf-8'))
    assert output['promoted'] is False and output['parent_raw_report_unchanged'] is True
    assert {p.name: p.read_bytes() for p in parent.iterdir()} == original
    with pytest.raises(ValueError, match='immutable_output_exists'):
        report(root)


def test_replay_prepare_never_overwrites_existing_directory(parent_run):
    parent, root = parent_run
    root.mkdir()
    with pytest.raises(ValueError, match='replay_exists'):
        prepare(parent, root)


def test_replay_prepare_rejects_pinned_parent_drift(parent_run):
    parent, root = parent_run
    path = parent / 'contracts.json'
    path.write_bytes(path.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='parent_input_drift'):
        prepare(parent, root)
    assert not root.exists()


def test_replay_prepare_requires_a_failed_case_with_safe_normalization(parent_run):
    parent, root = parent_run
    (parent / 'report.json').write_text(json.dumps({'rows': [{'id': 'real-1', 'evaluated': True}]}), encoding='utf-8')
    with pytest.raises(ValueError, match='no_safe_blank_normalization'):
        prepare(parent, root)
    assert not root.exists()


def test_replay_report_rejects_drift_and_retains_failed_provider_reviews(parent_run):
    parent, root = parent_run
    prepare(parent, root)
    (root / 'results.json').write_text(json.dumps({'results': [{'id': 'real-1', 'ok': False}]}), encoding='utf-8')
    assert report(root) == {'recovered_final_reviews': 0, 'matched': 0}
    output = json.loads((root / 'report.json').read_text(encoding='utf-8'))
    assert output['rows'][0]['evaluated'] is False
    assert output['rows'][0]['error_class'] == 'ValueError'
    path = root / 'jobs.json'
    path.write_bytes(path.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='input_drift'):
        report(root)
