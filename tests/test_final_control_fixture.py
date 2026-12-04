"""Frozen control design invariants; provenance is not semantic certification."""
import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from tools.eval import final_control_fixture as design
from traffic_rag.runtime.answer_completeness import query_inputs
from traffic_rag.runtime.proposition_review import extraction_prompt, inputs


@pytest.fixture(scope='module')
def frozen():
    fixture_path = design.ROOT / design.OUT / 'control-fixture-v2.json'
    manifest_path = design.ROOT / design.OUT / 'design-manifest-v2.json'
    return json.loads(fixture_path.read_text(encoding='utf-8')), json.loads(manifest_path.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def source_data():
    raw = (design.ROOT / design.CORPUS).read_bytes()
    rows = {r['chunk_id']: r for r in map(json.loads, raw.decode('utf-8').splitlines())}
    development = {str(p): (design.ROOT / p).read_bytes() for p in design.DEVELOPMENT_INPUTS}
    return raw, rows, development


def test_exact_frozen_counts(frozen):
    fixture, manifest = frozen
    expected = {'cases': 80, 'questions': 40, 'families': 10, 'source_chunks': 41,
                'documents': 6, 'positive_drafts': 40, 'omission_controls': 8,
                'contradiction_controls': 32}
    assert fixture['counts'] == manifest['counts'] == expected
    assert len(fixture['cases']) == 80
    assert len({c['id'] for c in fixture['cases']}) == 80
    assert len({c['question'] for c in fixture['cases']}) == 40
    assert Counter(c['family'] for c in fixture['cases']) == {k: 8 for k in manifest['family_question_counts']}
    assert set(manifest['family_question_counts'].values()) == {4}


def test_not_marked_acceptance_ready_or_holdout_or_current_law(frozen):
    for artifact in frozen:
        assert artifact['shadow_only'] and not artifact['promoted']
        assert artifact['acceptance_ready'] is False
        assert artifact['independent_semantic_audit_required'] is True
        assert artifact['current_validity_and_pdf_correctness_certified'] is False
        assert artifact['gold_or_model_outputs_read'] is False
        assert artifact['evaluation_role'] == 'source_overlap_development_control_not_holdout'


def test_input_manifest_and_fixture_hash_pins_match_actual_bytes(frozen):
    fixture, manifest = frozen
    assert manifest['fixture_sha256'] == design.digest((design.ROOT / design.OUT / 'control-fixture-v2.json').read_bytes())
    assert manifest['generator_sha256'] == design.digest(Path(design.__file__).read_bytes())
    assert fixture['input_pins'] == manifest['input_pins']
    for name, digest in manifest['input_pins'].items():
        assert design.digest((design.ROOT / name).read_bytes()) == digest


def test_rebuild_is_deterministic_and_labels_do_not_depend_on_outputs(frozen, source_data):
    raw, _, development = source_data
    fixture, manifest = design.build(raw, development)
    assert design.serialized(fixture) == design.serialized(frozen[0])
    assert manifest == {k: v for k, v in frozen[1].items() if k != 'generator_sha256'}


def test_all_admitted_records_and_attestation_quotes_are_original_corpus(frozen, source_data):
    _, corpus, _ = source_data
    for case in frozen[0]['cases']:
        assert case['cited_ids'] == [c['chunk_id'] for c in case['admitted_chunks']]
        assert len(case['source_attestation']) == len(case['admitted_chunks'])
        for chunk, proof in zip(case['admitted_chunks'], case['source_attestation']):
            assert chunk == corpus[chunk['chunk_id']]
            assert proof['chunk_id'] == chunk['chunk_id']
            assert proof['source_quote'] == chunk['text']
            assert proof['body_sha256'] == proof['source_quote_sha256'] == design.digest(chunk['text'].encode('utf-8'))
            assert proof['record_sha256'] == design.digest(design.serialized(chunk))


def test_each_pair_shares_question_context_and_exact_sources(frozen):
    cases = frozen[0]['cases']
    for full, control in zip(cases[::2], cases[1::2]):
        for key in ('question', 'question_id', 'family', 'group', 'trusted_context',
                    'cited_ids', 'admitted_chunks', 'requested_facets', 'expected_obligation_count'):
            assert full[key] == control[key]
        assert full['draft'] == full['admitted_chunks'][0]['text']
        assert full['draft'] != control['draft']
        mutation = control['mutation']
        assert full['draft'].count(mutation['removed']) == 1
        assert full['draft'].replace(mutation['removed'], mutation['inserted'], 1) == control['draft']
        assert full['mutation'] is None


def test_omission_and_wrong_fact_labels_are_separate(frozen):
    cases = frozen[0]['cases']
    for full, control in zip(cases[::2], cases[1::2]):
        assert full['expected_supported'] is full['expected_complete'] is True
        assert control['expected_complete'] is False
        assert control['expected_supported'] is (control['control_category'] == 'omission')
        assert control['independent_semantic_audit_status'] == 'pending'
        assert control['label_justification']
        if control['control_category'] == 'omission':
            assert control['mutation']['inserted'] == ''


def test_explicit_requested_facets_counts_are_valid_and_present_in_question(frozen):
    for case in frozen[0]['cases']:
        assert type(case['expected_obligation_count']) is int
        assert 1 <= case['expected_obligation_count'] <= 16
        assert len(case['requested_facets']) == case['expected_obligation_count']
        assert len(set(case['requested_facets'])) == case['expected_obligation_count']
        for i, facet in enumerate(case['requested_facets'], 1):
            assert f'({i}) {facet}' in case['question']


def test_source_overlap_explicitly_disclosed_and_recomputed(frozen, source_data):
    _, _, development = source_data
    manifest = frozen[1]
    selected = set(manifest['selected_chunk_ids'])
    for name, raw in development.items():
        assert manifest['development_source_overlap'][name] == sorted(selected & design.referenced_ids(json.loads(raw)))
    assert any(manifest['development_source_overlap'].values())


def test_runtime_input_contracts_accept_every_case_without_reading_labels(frozen):
    for case in frozen[0]['cases']:
        inputs(case['draft'], case['cited_ids'], case['admitted_chunks'])
        query_inputs(case['question'], case['trusted_context'])
        prompt = extraction_prompt(case['question'], case['draft'], case['cited_ids'], case['admitted_chunks'])
        for label in ('expected_supported', 'expected_complete', 'expected_obligation_count',
                      'label_justification', 'independent_semantic_audit_status', 'control_category'):
            assert label not in prompt


def test_critical_exception_retained_in_time_only_omission_controls(frozen):
    controls = {c['id']: c for c in frozen[0]['cases']}
    for i in range(33, 37):
        c = controls[f'final-control-{i:02}-control']
        assert 'thời gian ' not in c['draft']
        assert 'trả lời sai vào câu hỏi được tính là điểm liệt thì không đạt yêu cầu' in c['draft']
        assert 'Kết quả' in c['draft']
        assert c['expected_supported'] is True and c['expected_complete'] is False


def test_red_only_negative_is_exclusive_not_true_subset_of_two_colours(frozen):
    c = next(c for c in frozen[0]['cases'] if c['id'] == 'final-control-22-control')
    assert 'chỉ màu đỏ' in c['draft']
    assert 'màu xanh và đỏ' in c['admitted_chunks'][0]['text']
    assert c['expected_supported'] is False


def test_superseded_v1_is_preserved_and_v2_discloses_correction(frozen):
    old = json.loads((design.ROOT / design.OUT / 'control-fixture-v1.json').read_text(encoding='utf-8'))
    assert old['version'] == 'final-source-control-fixture-v1'
    assert frozen[0]['version'] == 'final-source-control-fixture-v2'
    assert 'supersedes' in frozen[0]
    assert next(c for c in old['cases'] if c['id'] == 'final-control-22-control')['draft'] != next(c for c in frozen[0]['cases'] if c['id'] == 'final-control-22-control')['draft']


def test_corpus_drift_rejected(source_data):
    raw, _, development = source_data
    with pytest.raises(ValueError, match='corpus_drift'):
        design.build(raw + b'\n', development)


def test_non_unique_mutation_rejected(monkeypatch, source_data):
    raw, _, development = source_data
    seeds = copy.deepcopy(design.SEEDS)
    seeds[0]['old'] = 'nonexistent source phrase'
    monkeypatch.setattr(design, 'SEEDS', seeds)
    with pytest.raises(ValueError, match='mutation_not_unique'):
        design.build(raw, development)


def test_bad_design_count_rejected(monkeypatch, source_data):
    raw, _, development = source_data
    monkeypatch.setattr(design, 'FACETS', design.FACETS[:-1])
    with pytest.raises(ValueError, match='facet_design_count'):
        design.build(raw, development)


def test_existing_artifacts_not_overwritten(tmp_path):
    output = tmp_path / design.OUT
    output.mkdir(parents=True)
    existing = output / 'control-fixture-v2.json'
    existing.write_bytes(b'preserve original immutable artifact')
    before = existing.read_bytes()
    with pytest.raises(FileExistsError, match='immutable_control_artifacts_exist'):
        design.main(root=tmp_path)
    assert existing.read_bytes() == before
    assert not (output / 'design-manifest-v2.json').exists()
