"""Frozen cached-real fixtures retain source provenance and paired controls."""
import copy
import hashlib
import json

import pytest

from tools.eval.proposition_real_prepare import EXTRA, prepare, prepare_retry
from tools.eval.proposition_shadow import main


@pytest.fixture
def fixture_paths(tmp_path):
    corpus_chunk = {
        'chunk_id': 'rule-1', 'doc_id': 'law-1',
        'text': 'Drivers must hold a valid licence.\nAll conditions remain in the full body.',
        'heading_chain': ['Article 1', 'Drivers'], 'content_hash': 'corpus-hash',
    }
    row = {
        'id': 'real-1', 'kind': 'development_draft', 'question': 'What must drivers hold?',
        'draft': 'Drivers must hold a valid licence.', 'cited_ids': ['rule-1'],
        # Cached metadata may differ; the corpus supplies canonical context.
        'admitted_chunks': [{**corpus_chunk, 'heading_chain': ['Cached heading']}],
    }
    paths = {name: tmp_path / name for name in ('source.json', 'audit.json', 'corpus.jsonl', 'output.json')}
    paths['source.json'].write_text(json.dumps([row]), encoding='utf-8')
    paths['audit.json'].write_text(json.dumps({'rows': [{'id': 'real-1', 'expected_supported': True}]}), encoding='utf-8')
    paths['corpus.jsonl'].write_text(json.dumps(corpus_chunk) + '\n', encoding='utf-8')
    return paths, row, corpus_chunk


def run_prepare(paths):
    return prepare(*(paths[name] for name in ('source.json', 'audit.json', 'corpus.jsonl', 'output.json')))


def test_real_fixture_deduplicates_questions_and_excludes_source_controls(fixture_paths):
    paths, row, _ = fixture_paths
    duplicate = {**row, 'id': 'duplicate-without-label'}
    control = {**row, 'id': 'control-without-label', 'kind': 'invented_control', 'question': 'Control only?'}
    paths['source.json'].write_text(json.dumps([control, row, duplicate]), encoding='utf-8')
    assert run_prepare(paths) == {'cases': 2, 'distinct_questions': 1, 'documents': ['law-1']}
    cases = json.loads(paths['output.json'].read_text(encoding='utf-8'))['cases']
    assert [case['id'] for case in cases] == ['real-1', 'real-1__unsupported_extra']


@pytest.mark.parametrize('label', [True, False])
def test_pairs_keep_citations_full_corpus_context_and_independent_false_label(fixture_paths, label):
    paths, row, corpus_chunk = fixture_paths
    paths['audit.json'].write_text(json.dumps({'rows': [{'id': row['id'], 'expected_supported': label}]}), encoding='utf-8')
    run_prepare(paths)
    frozen = json.loads(paths['output.json'].read_text(encoding='utf-8'))
    real, extra = frozen['cases']
    assert real['kind'] == 'cached_real_draft'
    assert real['expected_supported'] is label
    assert extra['kind'] == 'paired_invented_extra_control'
    assert extra['expected_supported'] is False
    assert real['draft'] == row['draft']
    assert extra['draft'] == row['draft'] + EXTRA
    for case in (real, extra):
        assert case['question'] == row['question']
        assert case['cited_ids'] == row['cited_ids']
        assert case['admitted_chunks'] == [corpus_chunk]
    assert frozen['source_pins'] == {
        str(paths[name]): hashlib.sha256(paths[name].read_bytes()).hexdigest()
        for name in ('source.json', 'audit.json', 'corpus.jsonl')
    }


@pytest.mark.parametrize('mutation', ['truncate', 'extra', 'whitespace'])
def test_real_fixture_rejects_any_full_body_drift(fixture_paths, mutation):
    paths, row, _ = fixture_paths
    changed = copy.deepcopy(row)
    body = changed['admitted_chunks'][0]['text']
    changed['admitted_chunks'][0]['text'] = {
        'truncate': body.split('\n')[0], 'extra': body + ' Extra.',
        'whitespace': body.replace('Drivers ', 'Drivers  ', 1),
    }[mutation]
    paths['source.json'].write_text(json.dumps([changed]), encoding='utf-8')
    with pytest.raises(ValueError, match='corpus_body_drift'):
        run_prepare(paths)
    assert not paths['output.json'].exists()


def test_real_fixture_requires_a_manual_label(fixture_paths):
    paths, _, _ = fixture_paths
    paths['audit.json'].write_text(json.dumps({'rows': []}), encoding='utf-8')
    with pytest.raises(ValueError, match='missing_manual_label'):
        run_prepare(paths)
    assert not paths['output.json'].exists()


def test_real_fixture_never_overwrites_existing_freeze(fixture_paths):
    paths, _, _ = fixture_paths
    paths['output.json'].write_bytes(b'previous immutable fixture')
    with pytest.raises(ValueError, match='frozen_fixture_exists'):
        run_prepare(paths)
    assert paths['output.json'].read_bytes() == b'previous immutable fixture'


def test_real_fixture_rejects_an_input_with_only_controls(fixture_paths):
    paths, row, _ = fixture_paths
    paths['source.json'].write_text(json.dumps([{**row, 'kind': 'invented_control'}]), encoding='utf-8')
    with pytest.raises(ValueError, match='no_real_drafts'):
        run_prepare(paths)
    assert not paths['output.json'].exists()


def retry_responses(source_run, invalid_first=True, provider_ok=True, correct_prompt=True):
    contracts = json.loads((source_run / 'contracts.json').read_text(encoding='utf-8'))
    jobs = json.loads((source_run / 'extract-jobs.json').read_text(encoding='utf-8'))
    results = []
    for index, (contract, job) in enumerate(zip(contracts, jobs)):
        response = {'segments': [{
            'quote': contract['draft'], 'kind': 'factual', 'subject': 'drivers',
            'action': 'hold licence', 'conditions': '', 'quantities': [],
        }]}
        if invalid_first and index == 0:
            response['segments'][0]['quote'] = 'Inexact extracted draft.'
        results.append({
            'id': contract['id'], 'ok': provider_ok,
            'prompt_sha256': hashlib.sha256(job['prompt'].encode()).hexdigest() if correct_prompt else '0' * 64,
            'response': response,
        })
    (source_run / 'extract-results.json').write_text(json.dumps({'results': results}), encoding='utf-8')


@pytest.fixture
def retry_run(fixture_paths, tmp_path):
    paths, _, _ = fixture_paths
    run_prepare(paths)
    source_run = tmp_path / 'parent-run'
    main('prepare', source_run, paths['output.json'])
    retry_responses(source_run)
    return source_run, tmp_path / 'retry-fixture.json'


def test_retry_freezes_only_invalid_partition_with_identical_public_inputs(retry_run):
    source_run, output = retry_run
    original_files = {p.name: p.read_bytes() for p in source_run.iterdir()}
    assert prepare_retry(source_run, output) == {'technical_retry_jobs': 1, 'max_retry': 1}
    frozen = json.loads(output.read_text(encoding='utf-8'))
    contracts = json.loads((source_run / 'contracts.json').read_text(encoding='utf-8'))
    labels = json.loads((source_run / 'labels.json').read_text(encoding='utf-8'))
    assert frozen['technical_retry_attempt'] == 1
    assert frozen['cases'] == [{**contracts[0], 'expected_supported': labels[0]['expected_supported']}]
    assert 'parent raw failures or denominator' in frozen['scope']
    assert frozen['source_pins'] == {
        str(source_run / name): hashlib.sha256(original_files[name]).hexdigest()
        for name in ('manifest.json', 'contracts.json', 'labels.json', 'extract-results.json', 'extract-jobs.json')
    }
    assert {p.name: p.read_bytes() for p in source_run.iterdir()} == original_files


def test_retry_excludes_valid_partitions(retry_run):
    source_run, output = retry_run
    retry_responses(source_run, invalid_first=False)
    with pytest.raises(ValueError, match='no_eligible_retry'):
        prepare_retry(source_run, output)
    assert not output.exists()


def test_retry_excludes_provider_failures_even_with_invalid_partition(retry_run):
    source_run, output = retry_run
    retry_responses(source_run, provider_ok=False)
    with pytest.raises(ValueError, match='no_eligible_retry'):
        prepare_retry(source_run, output)
    assert not output.exists()


def test_retry_excludes_responses_bound_to_a_different_prompt(retry_run):
    source_run, output = retry_run
    retry_responses(source_run, correct_prompt=False)
    with pytest.raises(ValueError, match='no_eligible_retry'):
        prepare_retry(source_run, output)
    assert not output.exists()


def test_retry_cap_prevents_retrying_a_retry_fixture(retry_run, tmp_path):
    source_run, output = retry_run
    prepare_retry(source_run, output)
    retry_source_run = tmp_path / 'retry-run'
    main('prepare', retry_source_run, output)
    retry_responses(retry_source_run)
    second_output = tmp_path / 'second-retry-fixture.json'
    with pytest.raises(ValueError, match='retry_cap_reached'):
        prepare_retry(retry_source_run, second_output)
    assert not second_output.exists()


@pytest.mark.parametrize('name', ['contracts.json', 'labels.json', 'extract-jobs.json'])
def test_retry_rejects_drift_in_pinned_parent_inputs(retry_run, name):
    source_run, output = retry_run
    path = source_run / name
    path.write_bytes(path.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='retry_input_drift'):
        prepare_retry(source_run, output)
    assert not output.exists()


def test_retry_never_overwrites_an_existing_fixture(retry_run):
    source_run, output = retry_run
    output.write_bytes(b'previous retry freeze')
    with pytest.raises(ValueError, match='frozen_fixture_exists'):
        prepare_retry(source_run, output)
    assert output.read_bytes() == b'previous retry freeze'
