import copy
import json

import pytest

from tools.eval import requirement_schema_retry as retry
from traffic_rag.runtime.requirement_ledger import ledger_prompt


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


@pytest.fixture
def experiment(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    corpus = tmp_path / 'corpus.jsonl'
    # Legitimate source_context is a strict contiguous subset of the corpus.
    context = 'A source predicate applies to actor. ' + 'x' * 180
    write(corpus, {'chunk_id': 'SOURCE', 'text': 'Heading\n' + context + '\nTail'})
    pack = {'aspects': [{'aspect_id': 'a1', 'role': 'actor', 'requested_query': 'question',
            'status': 'supported', 'extractive_supports': [
                {'chunk_id': 'SOURCE', 'quote': 'source predicate', 'source_context': context}]}],
            'semantic_vote_advisory': True}
    contracts = [{'id': 'case:per_aspect', 'case_id': 'case', 'question': 'A question?',
                  'support_pack': pack, 'gold_secret': 'never serialize'}]
    jobs = [{'id': 'case', 'prompt': ledger_prompt('A question?', pack)}]
    response = {'aspects': [{'aspect_id': 'a1', 'requirements': [
        {'id': 'r1', 'chunk_id': 'SOURCE', 'quote': 'x' * 165}]}]}
    record = {'id': 'case', 'ok': True, 'response': response,
              'prompt_sha256': retry._hash(jobs[0]['prompt'].encode())}
    write(source / 'contracts.json', contracts)
    write(source / 'ledger-jobs.json', jobs)
    write(source / 'ledger-results.json', {'results': [record]})
    write(source / 'corpus-manifest.json', {'sha256': retry._hash(corpus.read_bytes())})
    return source, corpus, tmp_path / 'retry', record, pack


def test_real_run_prepares_exactly_two_frozen_failed_jobs(tmp_path):
    before = {name: retry.SOURCE.joinpath(name).read_bytes() for name in retry.INPUTS}
    assert retry.prepare(tmp_path) == {'raw_ledgers': 8, 'raw_valid_ledgers': 6,
                                      'retry_jobs': 2, 'max_schema_retries': 1}
    manifest = retry._read(tmp_path / 'retry-manifest.json')
    eligible = [row for row in manifest['rows'] if row['original']['eligible']]
    assert sorted(row['original']['schema_feedback'][0]['observed_chars']
                  for row in eligible) == [161, 165]
    original_jobs = retry._indexed(retry._read(retry.SOURCE / 'ledger-jobs.json'))
    for job in retry._read(tmp_path / 'jobs.json'):
        assert job['prompt'].startswith(original_jobs[job['id']]['prompt'])
        suffix = job['prompt'][len(original_jobs[job['id']]['prompt']):]
        assert 'maximum_chars' in suffix
        assert 'Gold' not in suffix and 'draft' not in suffix and 'judge' not in suffix
    assert before == {name: retry.SOURCE.joinpath(name).read_bytes() for name in retry.INPUTS}


def test_subset_context_valid_and_original_output_preserved(experiment):
    source, corpus, directory, _, _ = experiment
    before = (source / 'ledger-results.json').read_bytes()
    assert retry.prepare(directory, source, corpus)['retry_jobs'] == 1
    assert before == (source / 'ledger-results.json').read_bytes()
    assert 'never serialize' not in (directory / 'jobs.json').read_text()
    with pytest.raises(ValueError, match='retry_directory_already_used'):
        retry.prepare(directory, source, corpus)


@pytest.mark.parametrize('mutation', ['provider', 'missing', 'wrong_id', 'wrong_source', 'short_quote'])
def test_non_length_failures_never_retry(experiment, mutation):
    _, _, _, record, pack = experiment
    if mutation == 'provider':
        record['ok'] = False
    elif mutation == 'missing':
        record = None
    elif mutation == 'wrong_id':
        record['response']['aspects'][0]['requirements'][0]['id'] = 'r17'
    elif mutation == 'wrong_source':
        record['response']['aspects'][0]['requirements'][0]['quote'] = 'z' * 165
    else:
        record['response']['aspects'][0]['requirements'][0]['quote'] = 'x'
    assert not retry._diagnose(record, pack)['eligible']


def test_report_separates_recovery_and_fails_closed_for_missing_result(experiment):
    source, corpus, directory, record, _ = experiment
    retry.prepare(directory, source, corpus)
    output = retry.report(directory, source, corpus)
    assert output['raw_valid_ledgers'] == 0 and output['recovered_ledgers'] == 0
    assert retry._read(directory / 'report.json')['rows'][0]['retry']['error'] == 'missing_retry_result'
    manifest = retry._read(directory / 'retry-manifest.json')
    record['prompt_sha256'] = manifest['rows'][0]['retry_prompt_sha256']
    record['response']['aspects'][0]['requirements'][0]['quote'] = 'source predicate'
    write(directory / 'results.json', {'results': [record]})
    output = retry.report(directory, source, corpus)
    assert output['raw_valid_ledgers'] == 0 and output['recovered_ledgers'] == 1


@pytest.mark.parametrize('kind', ['unknown', 'duplicate', 'hash', 'provider', 'overlength'])
def test_retry_records_fail_closed(experiment, kind):
    source, corpus, directory, record, _ = experiment
    retry.prepare(directory, source, corpus)
    record['prompt_sha256'] = retry._read(directory / 'retry-manifest.json')['rows'][0]['retry_prompt_sha256']
    if kind == 'unknown':
        record['id'] = 'unknown'
    elif kind == 'hash':
        record['prompt_sha256'] = 'forged'
    elif kind == 'provider':
        record['ok'] = False
    records = [record, copy.deepcopy(record)] if kind == 'duplicate' else [record]
    write(directory / 'results.json', {'results': records})
    if kind in ('unknown', 'duplicate'):
        with pytest.raises(ValueError, match='unknown_or_duplicate_record_id'):
            retry.report(directory, source, corpus)
    else:
        assert retry.report(directory, source, corpus)['recovered_ledgers'] == 0


@pytest.mark.parametrize('target', ['corpus', 'contracts', 'jobs', 'manifest'])
def test_drift_rejected(experiment, target):
    source, corpus, directory, _, _ = experiment
    retry.prepare(directory, source, corpus)
    if target == 'corpus':
        corpus.write_text('changed', encoding='utf-8')
    elif target == 'contracts':
        contracts = retry._read(source / 'contracts.json')
        contracts[0]['support_pack']['aspects'][0]['extractive_supports'][0]['source_context'] = 'forged'
        write(source / 'contracts.json', contracts)
    elif target == 'jobs':
        write(directory / 'jobs.json', [])
    else:
        manifest = retry._read(directory / 'retry-manifest.json')
        manifest['rows'][0]['original']['valid'] = True
        write(directory / 'retry-manifest.json', manifest)
    with pytest.raises(ValueError):
        retry.report(directory, source, corpus)


def test_original_duplicate_and_unknown_records_rejected(experiment):
    source, corpus, directory, record, _ = experiment
    write(source / 'ledger-results.json', {'results': [record, record]})
    with pytest.raises(ValueError, match='unknown_or_duplicate_record_id'):
        retry.prepare(directory, source, corpus)
    record['id'] = 'unknown'
    write(source / 'ledger-results.json', {'results': [record]})
    with pytest.raises(ValueError, match='unknown_or_duplicate_record_id'):
        retry.prepare(directory, source, corpus)
