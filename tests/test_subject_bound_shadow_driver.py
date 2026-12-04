import copy
import hashlib
import json

import pytest

from tools.eval import subject_bound_shadow as driver
from traffic_rag.runtime import gemini


SOURCE = 'The driver must meet the health requirement before driving.'
QUOTE = 'meet the health requirement'
DRAFT = 'The driver must meet the health requirement.'
RID = 'case:repeat1'
CID = 'case'
GOLD_SENTINEL = 'PRIVATE_GOLD_LABEL_NOT_FOR_GENERATION'
LEDGER = {'aspects': [{'aspect_id': 'a1', 'requirements': [
    {'id': 'r1', 'chunk_id': 'SOURCE-1', 'quote': QUOTE}]}]}
REVIEW = {'checks': [{'requirement_id': 'r1', 'status': 'supported',
    'draft_quote': DRAFT, 'bindings': [{'chunk_id': 'SOURCE-1', 'source_quote': QUOTE}]}]}


def envelope(job_id, response=None, ok=True):
    return {'results': [{'id': job_id, 'ok': ok, 'response': response}]}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    source, output, corpus = tmp_path / 'source', tmp_path / 'out', tmp_path / 'corpus.jsonl'
    corpus.write_text(json.dumps({'chunk_id': 'SOURCE-1', 'text': SOURCE}) + '\n', encoding='utf-8')
    contract = {'id': RID, 'case_id': CID, 'question': 'What must the driver satisfy?',
        'support_pack': {'aspects': [{'aspect_id': 'a1', 'role': 'driver',
            'requested_query': 'What must the driver satisfy?', 'status': 'supported',
            'extractive_supports': [{'chunk_id': 'SOURCE-1', 'quote': QUOTE,
                'source_context': SOURCE}]}], 'semantic_vote_advisory': True},
        'admitted_chunks': [{'chunk_id': 'SOURCE-1', 'text': SOURCE}]}
    driver.write(source / 'contracts.json', [contract])
    driver.write(source / 'ledger-results.json', envelope(CID, LEDGER))
    driver.write(source / 'original-drafts.json', envelope(
        RID, {'answer': DRAFT, 'citations': ['SOURCE-1']}))
    driver.write(source / 'corpus-manifest.json', {'sha256': driver.digest(corpus)})

    def forbid_provider(*args, **kwargs):
        pytest.fail('offline driver attempted to initialize a model provider')

    monkeypatch.setattr(gemini.GeminiRuntime, '__init__', forbid_provider)
    return source, output, corpus, contract


def prepare(workspace, calibration=None):
    source, output, corpus, _ = workspace
    return driver.prepare(output, [source], calibration, corpus)


def results(output, response=REVIEW, **updates):
    job = driver.read(output / 'jobs.json')[0]
    result = {'id': job['id'], 'ok': True, 'response': copy.deepcopy(response),
        'prompt_sha256': hashlib.sha256(job['prompt'].encode('utf-8')).hexdigest()}
    result.update(updates)
    driver.write(output / 'results.json', {'results': [result]})
    return result


def test_prepare_never_reads_gold_labels_or_serializes_extra_metadata(workspace, monkeypatch):
    source, output, corpus, contract = workspace
    contract['gold_expected'] = GOLD_SENTINEL
    contract['support_pack']['gold_expected'] = GOLD_SENTINEL
    contract['support_pack']['aspects'][0]['model_reason'] = GOLD_SENTINEL
    driver.write(source / 'contracts.json', [contract])
    calibration = source.parent / 'calibration'
    driver.write(calibration / 'contracts.json', [{**contract, 'ledger': LEDGER, 'draft': DRAFT}])
    driver.write(calibration / 'cases.json', [{'id': RID, 'expected': GOLD_SENTINEL}])
    driver.write(calibration / 'corpus-manifest.json', {'sha256': driver.digest(corpus)})
    original_read = driver.read

    def guarded_read(path):
        assert path != calibration / 'cases.json', 'preparation loaded Gold labels'
        return original_read(path)

    monkeypatch.setattr(driver, 'read', guarded_read)
    assert prepare(workspace, calibration)['jobs'] == 2
    for job in original_read(output / 'jobs.json'):
        assert GOLD_SENTINEL not in job['prompt']
        assert SOURCE in job['prompt'] and DRAFT in job['prompt']


@pytest.mark.parametrize('ledger_records', [
    {'results': []}, envelope(CID, {'aspects': []}), envelope(CID, ok=False),
])
def test_missing_invalid_or_failed_ledger_remains_in_denominator(workspace, ledger_records):
    source, output, _, _ = workspace
    driver.write(source / 'ledger-results.json', ledger_records)
    assert prepare(workspace) == {'jobs': 0, 'prepare_failures': 1}
    driver.write(output / 'results.json', {'results': []})
    assert driver.report(output)['valid_reviews'] == 0
    report = driver.read(output / 'report.json')
    manifest = driver.read(output / 'manifest.json')
    assert manifest['raw_development_cases'] == 1
    assert len(report['rows']) + len(report['prepare_failures']) == manifest['raw_development_cases']
    assert report['prepare_failures'][0]['id'] == 'source/' + RID


@pytest.mark.parametrize('target', ['corpus', 'ledger', 'jobs', 'contracts', 'failures'])
def test_report_fails_closed_on_input_hash_drift(workspace, target):
    source, output, corpus, _ = workspace
    prepare(workspace)
    results(output)
    path = {'corpus': corpus, 'ledger': source / 'ledger-results.json',
        'jobs': output / 'jobs.json', 'contracts': output / 'contracts.json',
        'failures': output / 'prepare-failures.json'}[target]
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='input_hash_drift'):
        driver.report(output)
    assert not (output / 'report.json').exists()


@pytest.mark.parametrize('mode,error', [('duplicate', 'duplicate_result_id'), ('unknown', 'unknown_result_id')])
def test_report_rejects_duplicate_or_unknown_result_ids(workspace, mode, error):
    _, output, _, _ = workspace
    prepare(workspace)
    row = results(output)
    second = dict(row)
    if mode == 'unknown':
        second['id'] = 'unknown/case'
    driver.write(output / 'results.json', {'results': [row, second]})
    with pytest.raises(ValueError, match=error):
        driver.report(output)
    assert not (output / 'report.json').exists()


def test_prompt_hash_mismatch_is_failed_review_without_verifier(workspace, monkeypatch):
    _, output, _, _ = workspace
    prepare(workspace)
    results(output, prompt_sha256='0' * 64)
    monkeypatch.setattr(driver, 'verify_claim_aware_answer', lambda **kwargs: pytest.fail('bad review reached verifier'))
    assert driver.report(output)['valid_reviews'] == 0
    row = driver.read(output / 'report.json')['rows'][0]
    assert 'error_class' in row and 'binding' not in row


def test_failed_repair_never_falls_back_to_original_draft(workspace):
    source, output, _, _ = workspace
    before = (source / 'original-drafts.json').read_bytes()
    driver.write(source / 'repair-results.json', envelope(RID, ok=False))
    assert prepare(workspace) == {'jobs': 0, 'prepare_failures': 1}
    assert driver.read(output / 'jobs.json') == []
    assert (source / 'original-drafts.json').read_bytes() == before


@pytest.mark.parametrize('field', ['admitted_chunks', 'source_context'])
def test_exact_source_body_or_context_drift_prevents_review(workspace, field):
    source, output, _, contract = workspace
    if field == 'admitted_chunks':
        contract['admitted_chunks'][0]['text'] += ' Forged legal condition.'
    else:
        contract['support_pack']['aspects'][0]['extractive_supports'][0]['source_context'] += ' Forged legal condition.'
    driver.write(source / 'contracts.json', [contract])
    assert prepare(workspace) == {'jobs': 0, 'prepare_failures': 1}
    assert driver.read(output / 'jobs.json') == []


def test_valid_review_preserves_hard_verifier_and_shadow_status(workspace, monkeypatch):
    _, output, _, _ = workspace
    prepare(workspace)
    results(output)
    calls = []

    def hard_verifier(**kwargs):
        calls.append(kwargs)
        return {'passed': False, 'error': 'existing_hard_guard'}

    monkeypatch.setattr(driver, 'verify_claim_aware_answer', hard_verifier)
    assert driver.report(output)['valid_reviews'] == 1
    report = driver.read(output / 'report.json')
    assert report['shadow_only'] and not report['promoted'] and not report['sample_is_acceptance']
    row = report['rows'][0]
    assert row['binding']['citation_complete_advisory']
    assert row['unchanged_hard_verifier']['passed'] is False
    assert calls[0]['answer'] == DRAFT
    assert calls[0]['citations'] == ['SOURCE-1']
    assert calls[0]['admitted_chunks'] == [{'chunk_id': 'SOURCE-1', 'text': SOURCE}]
