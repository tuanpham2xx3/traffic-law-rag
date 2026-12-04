"""Independent source-attested fixtures exercise the offline completeness driver.

The synthetic source is a test contract, not a claim about actual law. No model
or external API is used; every source/draft/origin quote is directly attested.
"""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.eval import completeness_shadow as driver


QUESTION = 'Mức phạt và số điểm bị trừ là gì?'
SOURCE = 'Phạt 2 đồng. Trừ 1 điểm.'


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def cases():
    base = {'id': 'complete', 'question_id': 'shared-query', 'question': QUESTION,
            'draft': SOURCE, 'cited_ids': ['source'],
            'admitted_chunks': [{'chunk_id': 'source', 'text': SOURCE}],
            'expected_complete': True, 'expected_obligation_count': 2,
            'manual_reason': 'SECRET_MANUAL_LABEL', 'trusted_context': []}
    omitted = copy.deepcopy(base)
    omitted.update(id='omitted', draft='Phạt 2 đồng.', expected_complete=False)
    return [base, omitted]


def prepare(tmp_path, data=None):
    fixture = tmp_path / 'fixture.json'
    write_json(fixture, {'cases': cases() if data is None else data})
    root = tmp_path / 'run'
    result = driver.prepare(root, fixture)
    return root, fixture, result


def obligations(count=2):
    return {'obligations': [
        {'id': f'o{i}', 'kind': 'legal', 'request': request,
         'origin_id': 'question', 'origin_quote': quote}
        for i, (request, quote) in enumerate([
            ('Nêu mức phạt.', 'Mức phạt'), ('Nêu điểm bị trừ.', 'số điểm bị trừ')
        ][:count], 1)]}


def result(job, payload, **overrides):
    return {'id': job['id'], 'ok': True,
            'prompt_sha256': hashlib.sha256(job['prompt'].encode('utf-8')).hexdigest(),
            'response': payload, **overrides}


def extraction(root, payload=None, overrides=None, omit=False):
    jobs = read_json(root / 'extract-jobs.json')
    rows = [] if omit else [result(j, obligations() if payload is None else payload,
                                   **(overrides or {})) for j in jobs]
    write_json(root / 'extract-results.json', {'results': rows})
    return driver.review_prepare(root)


def check(rid, quote, missing=False):
    return {'obligation_id': rid, 'status': 'missing' if missing else 'addressed',
            'draft_quote': '' if missing else quote,
            'bindings': [] if missing else [{'chunk_id': 'source', 'source_quote': quote}],
            'reason': 'Intent absent.' if missing else 'Exact source-attested requested fact.'}


def reviews(root, count=2, overrides=None, omit_ids=()):
    jobs = read_json(root / 'review-jobs.json')
    rows = []
    for job in jobs:
        if job['id'] in omit_ids:
            continue
        checks = [check('o1', 'Phạt 2 đồng.')]
        if count == 2:
            checks.append(check('o2', 'Trừ 1 điểm.', missing=job['id'] == 'omitted'))
        rows.append(result(job, {'checks': checks}, **(overrides or {})))
    write_json(root / 'review-results.json', {'results': rows})


def test_prepare_groups_shared_question_but_keeps_both_drafts(tmp_path):
    root, _, prepared = prepare(tmp_path)
    assert prepared == {'questions': 1, 'draft_cases': 2, 'extraction_jobs': 1}
    assert len(read_json(root / 'contracts.json')) == 2
    prompt = read_json(root / 'extract-jobs.json')[0]['prompt']
    data = json.loads(prompt.split('\n', 1)[1])
    assert data == {'question': QUESTION, 'trusted_context': []}
    assert SOURCE not in prompt  # Extraction must not learn from the answer.


def test_labels_and_notes_never_enter_either_model_prompt(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    for filename in ('extract-jobs.json', 'review-jobs.json'):
        for job in read_json(root / filename):
            for forbidden in ('SECRET_MANUAL_LABEL', 'expected_complete',
                              'expected_obligation_count', 'manual_reason'):
                assert forbidden not in job['prompt']


def test_valid_complete_and_missing_intent_pair_match_full_denominator(tmp_path):
    root, _, _ = prepare(tmp_path)
    assert extraction(root) == {'valid_query_ledgers': 1, 'review_jobs': 2, 'preparation_errors': 0}
    reviews(root)
    assert driver.report(root) == {'total': 2, 'question_families': 1, 'evaluated': 2,
                                   'matched': 2, 'false_complete': 0}
    report = read_json(root / 'report.json')
    assert report['shadow_only'] and not report['promoted']
    assert report['semantic_and_extraction_truth_unverified']
    for row in report['rows']:
        assert row['review']['may_override_guard'] is False


def test_extraction_omission_cannot_pass_even_when_review_votes_complete(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root, obligations(count=1))
    reviews(root, count=1)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['evaluated'] == 2
    assert summary['matched'] == 0 and summary['false_complete'] == 1
    rows = read_json(root / 'report.json')['rows']
    assert all(not r['extraction_count_matches'] for r in rows)
    assert rows[0]['review']['complete_advisory'] is True


def test_missing_extractions_remain_two_failed_cases_not_empty_success(tmp_path):
    root, _, _ = prepare(tmp_path)
    assert extraction(root, omit=True) == {'valid_query_ledgers': 0, 'review_jobs': 0,
                                           'preparation_errors': 2}
    reviews(root)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['evaluated'] == summary['matched'] == 0
    assert all(r['error'] for r in read_json(root / 'report.json')['rows'])


@pytest.mark.parametrize('missing_ids,matched', [(('complete',), 1), (('omitted',), 1),
                                              (('complete', 'omitted'), 0)])
def test_missing_reviews_stay_in_denominator(tmp_path, missing_ids, matched):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root, omit_ids=missing_ids)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['matched'] == summary['evaluated'] == matched
    assert len(read_json(root / 'report.json')['rows']) == 2


@pytest.mark.parametrize('overrides', [{'ok': False}, {'prompt_sha256': 'wrong'}])
def test_bad_extraction_provider_or_prompt_pin_cannot_pass(tmp_path, overrides):
    root, _, _ = prepare(tmp_path)
    assert extraction(root, overrides=overrides)['preparation_errors'] == 2
    reviews(root)
    assert driver.report(root)['matched'] == 0


@pytest.mark.parametrize('overrides', [{'ok': False}, {'prompt_sha256': 'wrong'}])
def test_bad_review_provider_or_prompt_pin_cannot_pass(tmp_path, overrides):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root, overrides=overrides)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['evaluated'] == summary['matched'] == 0


def test_result_prompt_pin_is_exact_not_whitespace_normalized(tmp_path):
    root, _, _ = prepare(tmp_path)
    job = read_json(root / 'extract-jobs.json')[0]
    wrong_hash = hashlib.sha256((job['prompt'] + ' ').encode('utf-8')).hexdigest()
    assert extraction(root, overrides={'prompt_sha256': wrong_hash})['review_jobs'] == 0


@pytest.mark.parametrize('drift', ['question', 'trusted_context'])
def test_shared_question_id_cannot_share_different_context_or_text(tmp_path, drift):
    data = cases()
    data[1][drift] = QUESTION + ' Khác.' if drift == 'question' else [{'id': 'previous', 'text': 'Xe máy.'}]
    with pytest.raises(ValueError, match='question_group_drift'):
        prepare(tmp_path, data)
    assert not (tmp_path / 'run').exists()


@pytest.mark.parametrize('data', [[], [cases()[0], cases()[0]]])
def test_empty_or_duplicate_case_ids_rejected_before_outputs(tmp_path, data):
    with pytest.raises(ValueError, match='duplicate_or_empty_cases'):
        prepare(tmp_path, data)
    assert not (tmp_path / 'run').exists()


@pytest.mark.parametrize('key,value', [('expected_complete', 1), ('expected_complete', None),
                                     ('expected_obligation_count', True), ('expected_obligation_count', '2')])
def test_wrong_label_types_are_not_coerced(tmp_path, key, value):
    data = cases()
    data[0][key] = value
    with pytest.raises(ValueError, match='invalid_label'):
        prepare(tmp_path, data)


def snapshot(root):
    return {p.name: p.read_bytes() for p in root.glob('*.json')}


def test_prepare_is_immutable_and_preserves_existing_bytes(tmp_path):
    root, fixture, _ = prepare(tmp_path)
    before = snapshot(root)
    with pytest.raises(ValueError, match='immutable_run_exists'):
        driver.prepare(root, fixture)
    assert snapshot(root) == before


def test_review_prepare_is_immutable_and_preserves_existing_bytes(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    before = snapshot(root)
    with pytest.raises(ValueError, match='immutable_output_exists'):
        driver.review_prepare(root)
    assert snapshot(root) == before


def test_report_is_immutable_and_preserves_existing_bytes(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root)
    driver.report(root)
    before = snapshot(root)
    with pytest.raises(ValueError, match='immutable_output_exists'):
        driver.report(root)
    assert snapshot(root) == before


@pytest.mark.parametrize('filename', ['contracts.json', 'labels.json', 'extract-jobs.json'])
def test_prepared_input_drift_blocks_later_stage(tmp_path, filename):
    root, _, _ = prepare(tmp_path)
    (root / filename).write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='input_drift'):
        driver.review_prepare(root)


def test_fixture_drift_blocks_even_if_prepared_files_unchanged(tmp_path):
    root, fixture, _ = prepare(tmp_path)
    fixture.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='fixture_drift'):
        driver.review_prepare(root)


def test_code_hash_pin_blocks_drift_without_modifying_actual_code(tmp_path):
    root, _, _ = prepare(tmp_path)
    manifest = read_json(root / 'manifest.json')
    assert len(manifest['code_pins']) == 5
    for path, digest in manifest['code_pins'].items():
        assert driver.sha(Path(path)) == digest
    first = next(iter(manifest['code_pins']))
    manifest['code_pins'][first] = 'wrong'
    write_json(root / 'manifest.json', manifest)
    with pytest.raises(ValueError, match='code_drift'):
        driver.review_prepare(root)


@pytest.mark.parametrize('filename', ['extract-results.json', 'ledgers.json',
                                     'extract-errors.json', 'review-jobs.json'])
def test_review_input_drift_blocks_report(tmp_path, filename):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root)
    (root / filename).write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='review_input_drift'):
        driver.report(root)


@pytest.mark.parametrize('stage', ['extract', 'review'])
@pytest.mark.parametrize('bad', ['duplicate', 'unknown'])
def test_duplicate_or_unknown_result_identity_rejected(tmp_path, stage, bad):
    root, _, _ = prepare(tmp_path)
    if stage == 'review':
        extraction(root)
        reviews(root)
    else:
        jobs = read_json(root / 'extract-jobs.json')
        write_json(root / 'extract-results.json', {'results': [result(jobs[0], obligations())]})
    filename = root / f'{stage}-results.json'
    data = read_json(filename)
    extra = copy.deepcopy(data['results'][0])
    if bad == 'unknown':
        extra['id'] = 'unplanned-case'
    data['results'].append(extra)
    write_json(filename, data)
    action = driver.report if stage == 'review' else driver.review_prepare
    with pytest.raises(ValueError, match='duplicate_unknown_results'):
        action(root)


def test_invalid_source_quote_cannot_be_complete(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root)
    path = root / 'review-results.json'
    data = read_json(path)
    data['results'][0]['response']['checks'][0]['bindings'][0]['source_quote'] = 'Phạt 200 đồng.'
    write_json(path, data)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['evaluated'] == summary['matched'] == 1


def test_invalid_origin_quote_prevents_shared_ledger_and_both_reviews(tmp_path):
    root, _, _ = prepare(tmp_path)
    payload = obligations()
    payload['obligations'][0]['origin_quote'] = 'Không tồn tại trong câu hỏi.'
    prepared = extraction(root, payload)
    assert prepared['valid_query_ledgers'] == 0
    assert prepared['review_jobs'] == 0 and prepared['preparation_errors'] == 2


def test_missing_obligation_check_is_not_a_complete_review(tmp_path):
    root, _, _ = prepare(tmp_path)
    extraction(root)
    reviews(root, count=1)
    summary = driver.report(root)
    assert summary['total'] == 2 and summary['evaluated'] == summary['matched'] == 0
    assert all(r['error'] for r in read_json(root / 'report.json')['rows'])


def test_followup_context_is_frozen_in_extraction_and_review(tmp_path):
    data = cases()
    context = [{'id': 'prior-user', 'text': 'Tôi đang hỏi về xe máy.'}]
    for c in data:
        c['question'] = 'Còn mức phạt và số điểm?'
        c['trusted_context'] = copy.deepcopy(context)
    root, _, _ = prepare(tmp_path, data)
    extract_data = json.loads(read_json(root / 'extract-jobs.json')[0]['prompt'].split('\n', 1)[1])
    assert extract_data['trusted_context'] == context
    payload = obligations()
    payload['obligations'][0]['origin_quote'] = 'mức phạt'
    payload['obligations'][1].update(origin_id='prior-user', origin_quote='xe máy')
    assert extraction(root, payload)['review_jobs'] == 2
    for job in read_json(root / 'review-jobs.json'):
        review_data = json.loads(job['prompt'].split('\n', 1)[1])
        assert review_data['trusted_context'] == context
        assert review_data['obligations']['obligations'][1]['origin_id'] == 'prior-user'
