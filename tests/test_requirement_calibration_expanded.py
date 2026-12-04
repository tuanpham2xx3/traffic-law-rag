import json

import pytest

from tools.eval import requirement_calibration_expanded as expanded


def read(directory, name):
    return json.loads((directory / name).read_text(encoding='utf-8'))


def test_real_pinned_controls_are_paired_and_exact(tmp_path):
    summary = expanded.prepare(tmp_path)
    assert summary == {'prepared_jobs': 20, 'source_chunks': 7,
                       'source_documents': 3, 'repeats_per_case': 1}
    controls = read(tmp_path, 'cases.json')
    contracts = read(tmp_path, 'contracts.json')
    spans = read(tmp_path, 'source-spans.json')
    assert {c['category'] for c in controls} == {
        'actor', 'vehicle', 'numeric', 'polarity', 'exception', 'cumulative_condition'}
    assert len({c['id'] for c in controls}) == 20
    for pair_id in {c['pair_id'] for c in controls}:
        pair = [c for c in controls if c['pair_id'] == pair_id]
        assert len(pair) == 2
        assert {c['expected'] for c in pair} == {'covered', 'noncovered'}
        for field in ('question', 'quote', 'source_id', 'role'):
            assert pair[0][field] == pair[1][field]
    for contract, span in zip(contracts, spans):
        body = contract['support_pack']['aspects'][0]['extractive_supports'][0]['source_context']
        assert body[span['start']:span['end']] == span['quote']


def test_prompts_omit_evaluator_metadata(tmp_path):
    expanded.prepare(tmp_path)
    for job, case in zip(read(tmp_path, 'jobs.json'), expanded.cases()):
        payload = json.loads(job['prompt'].split('\n', 1)[1])
        assert set(payload) == {'question', 'support_pack', 'requirements', 'draft'}
        assert payload['draft'] == case['draft']
        assert 'expected' not in job['prompt']
        assert 'pair_id' not in job['prompt']
        assert 'category' not in job['prompt']


def test_preparation_rejects_corpus_drift_before_writing(tmp_path):
    corpus = tmp_path / 'corpus.jsonl'
    corpus.write_text('{}\n', encoding='utf-8')
    target = tmp_path / 'experiment'
    with pytest.raises(ValueError, match='pinned_corpus_hash_drift'):
        expanded.prepare(target, corpus)
    assert not target.exists()


def test_preparation_rejects_fabricated_span_before_writing(tmp_path, monkeypatch):
    controls = expanded.cases()
    controls[-1]['quote'] = 'forged contiguous legal source span'
    monkeypatch.setattr(expanded, 'cases', lambda: controls)
    with pytest.raises(ValueError, match='nonexact_control_span'):
        expanded.prepare(tmp_path / 'experiment')
    assert not (tmp_path / 'experiment').exists()


def test_preparation_preserves_existing_experiment(tmp_path):
    expanded.prepare(tmp_path)
    original = (tmp_path / 'jobs.json').read_bytes()
    with pytest.raises(ValueError, match='experiment_directory_already_used'):
        expanded.prepare(tmp_path)
    assert (tmp_path / 'jobs.json').read_bytes() == original


def test_strict_report_accepts_valid_reviews_and_rejects_duplicate_result(tmp_path):
    expanded.prepare(tmp_path)
    # Synthetic responses exercise contracts, never measure provider accuracy.
    results = []
    for case in expanded.cases():
        covered = case['expected'] == 'covered'
        results.append({'id': case['id'], 'ok': True, 'response': {'checks': [
            {'requirement_id': 'r1', 'status': 'covered' if covered else 'missing',
             'draft_quote': case['draft'] if covered else ''}]}})
    expanded._write(tmp_path, 'results.json', {'results': results})
    assert expanded.report(tmp_path) == {'jobs': 20, 'valid_reviews': 20, 'expected_passed': 20}
    output = read(tmp_path, 'report.json')
    assert output['shadow_only'] and not output['sample_is_acceptance']
    expanded._write(tmp_path, 'results.json', {'results': results + [results[0]]})
    with pytest.raises(ValueError, match='unknown_or_duplicate_result_id'):
        expanded.report(tmp_path)


def test_strict_report_invalid_reviews_never_pass(tmp_path):
    expanded.prepare(tmp_path)
    expanded._write(tmp_path, 'results.json', {'results': [
        {'id': case['id'], 'ok': True, 'response': {'checks': []}}
        for case in expanded.cases()]})
    assert expanded.report(tmp_path) == {'jobs': 20, 'valid_reviews': 0, 'expected_passed': 0}
