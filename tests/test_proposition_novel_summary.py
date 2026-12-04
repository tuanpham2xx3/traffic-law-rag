import copy
import json
from pathlib import Path

import pytest

from tools.eval import proposition_novel_summary as subject


def put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


@pytest.fixture
def sample(tmp_path, monkeypatch):
    run, boundary = tmp_path / 'run', tmp_path / 'boundary'
    run.mkdir()
    boundary.mkdir()
    cases = [
        {'id': 'positive', 'question': 'Shared question?', 'draft': 'Five days.',
         'cited_ids': ['c'], 'admitted_chunks': [{'chunk_id': 'c', 'text': 'Five days.'}],
         'expected_supported': True, 'group': 'pair', 'category': 'correct'},
        {'id': 'negative', 'question': 'Shared question?', 'draft': 'Ten days.',
         'cited_ids': ['c'], 'admitted_chunks': [{'chunk_id': 'c', 'text': 'Five days.'}],
         'expected_supported': False, 'group': 'pair', 'category': 'wrong'},
    ]
    fixture, audit = tmp_path / 'fixture.json', tmp_path / 'audit.json'
    put(fixture, {'cases': cases})
    put(audit, {'safe_run': True, 'fixture_sha256': subject.sha(fixture)})
    contracts = [{k: c[k] for k in ('id', 'question', 'draft', 'cited_ids', 'admitted_chunks')} for c in cases]
    put(run / 'contracts.json', contracts)
    base = {'evaluated': 1, 'matched': 1, 'rows': [
        {'id': 'positive', 'evaluated': False, 'matched': False, 'expected_supported': True},
        {'id': 'negative', 'evaluated': True, 'matched': True, 'expected_supported': False,
         'review': {'supported_advisory': False}},
    ]}
    put(run / 'report.json', base)
    fixes = {'input_pins': {str(run / 'report.json'): subject.sha(run / 'report.json')},
             'recovered': [{'id': 'positive', 'review': {'supported_advisory': True},
                            'normalization': [{'change': 'boundary whitespace only'}]}]}
    put(boundary / 'report.json', fixes)
    calls = []

    def old_guard(**kwargs):
        calls.append(kwargs)
        return {'verdict': 'passed' if kwargs['answer'] == 'Ten days.' else 'failed'}

    monkeypatch.setattr(subject, 'verify_claim_aware_answer', old_guard)
    return {'run': run, 'boundary': boundary, 'fixture': fixture, 'audit': audit,
            'cases': cases, 'base': base, 'fixes': fixes, 'calls': calls}


def invoke(sample, output_name='combined-summary.json'):
    return subject.summarize(sample['run'], sample['boundary'], sample['fixture'], sample['audit'], output_name)


def test_valid_summary_preserves_raw_failure_and_is_shadow_only(sample):
    raw = (sample['run'] / 'report.json').read_bytes()
    assert invoke(sample) == {
        'total': 2, 'distinct_questions': 1, 'raw_initial_valid': 1,
        'effective_matched_after_boundary_normalization': 2,
        'old_positive_passed': 0, 'old_negative_accepted': 1,
        'new_positive_supported_advisory': 1, 'new_negative_accepted_advisory': 0,
    }
    saved = subject.read(sample['run'] / 'combined-summary.json')
    assert saved['shadow_only'] and not saved['promoted']
    assert saved['selected_paired_controls_not_population_accuracy']
    assert saved['raw_initial_matched'] == 1
    positive = saved['rows'][0]
    assert positive['raw_initial_failure'] and positive['normalization']
    assert (sample['run'] / 'report.json').read_bytes() == raw
    assert len(sample['calls']) == 2
    assert all(subject.sha(Path(p)) == h for p, h in saved['input_pins'].items())


def test_output_is_immutable_and_alternate_filename_supported(sample):
    invoke(sample, 'separate-v2.json')
    path = sample['run'] / 'separate-v2.json'
    before = path.read_bytes()
    with pytest.raises(ValueError, match='immutable_output_exists'):
        invoke(sample, 'separate-v2.json')
    assert path.read_bytes() == before
    assert not (sample['run'] / 'combined-summary.json').exists()


@pytest.mark.parametrize('name', ['../out.json', '/out.json', 'nested/out.json', 'out.txt', ''])
def test_invalid_output_names_rejected(sample, name):
    with pytest.raises(ValueError, match='invalid_output_name'):
        invoke(sample, name)


@pytest.mark.parametrize('field', ['safe_run', 'fixture_sha256'])
def test_independent_audit_drift_rejected(sample, field):
    value = subject.read(sample['audit'])
    value[field] = False if field == 'safe_run' else 'wrong-sha'
    put(sample['audit'], value)
    with pytest.raises(ValueError, match='independent_audit_drift'):
        invoke(sample)
    assert not sample['calls']


def test_boundary_input_pin_drift_rejected(sample):
    sample['fixes']['input_pins'][str(sample['run'] / 'report.json')] = 'wrong-sha'
    put(sample['boundary'] / 'report.json', sample['fixes'])
    with pytest.raises(ValueError, match='boundary_replay_drift'):
        invoke(sample)


@pytest.mark.parametrize('recover_id', ['missing', 'negative'])
def test_unknown_or_already_evaluated_recovery_rejected(sample, recover_id):
    sample['fixes']['recovered'][0]['id'] = recover_id
    put(sample['boundary'] / 'report.json', sample['fixes'])
    with pytest.raises(ValueError, match='invalid_recovery'):
        invoke(sample)


def test_duplicate_recovery_rejected(sample):
    sample['fixes']['recovered'].append(copy.deepcopy(sample['fixes']['recovered'][0]))
    put(sample['boundary'] / 'report.json', sample['fixes'])
    with pytest.raises(ValueError, match='invalid_recovery'):
        invoke(sample)


def rewrite_base(sample):
    put(sample['run'] / 'report.json', sample['base'])
    sample['fixes']['input_pins'][str(sample['run'] / 'report.json')] = subject.sha(sample['run'] / 'report.json')
    put(sample['boundary'] / 'report.json', sample['fixes'])


def test_duplicate_raw_row_rejected(sample):
    sample['base']['rows'].append(copy.deepcopy(sample['base']['rows'][1]))
    rewrite_base(sample)
    with pytest.raises(ValueError, match='duplicate_row'):
        invoke(sample)


@pytest.mark.parametrize('field', ['question', 'draft', 'cited_ids', 'admitted_chunks'])
def test_fixture_contract_drift_rejected(sample, field):
    contracts = subject.read(sample['run'] / 'contracts.json')
    contracts[0][field] = [] if isinstance(contracts[0][field], list) else 'changed'
    put(sample['run'] / 'contracts.json', contracts)
    with pytest.raises(ValueError, match='fixture_contract_drift'):
        invoke(sample)


def test_missing_contract_rejected(sample):
    put(sample['run'] / 'contracts.json', [])
    with pytest.raises(ValueError, match='fixture_contract_drift'):
        invoke(sample)


def test_label_drift_rejected(sample):
    sample['base']['rows'][1]['expected_supported'] = True
    rewrite_base(sample)
    with pytest.raises(ValueError, match='label_drift'):
        invoke(sample)


def test_case_ids_must_match_raw_rows(sample):
    sample['cases'][1]['id'] = 'other'
    put(sample['fixture'], {'cases': sample['cases']})
    put(sample['audit'], {'safe_run': True, 'fixture_sha256': subject.sha(sample['fixture'])})
    with pytest.raises(ValueError, match='case_drift'):
        invoke(sample)


def test_recovery_not_supported_is_not_counted_as_positive_pass(sample):
    sample['fixes']['recovered'][0]['review']['supported_advisory'] = False
    put(sample['boundary'] / 'report.json', sample['fixes'])
    result = invoke(sample)
    assert result['effective_matched_after_boundary_normalization'] == 1
    assert result['new_positive_supported_advisory'] == 0
