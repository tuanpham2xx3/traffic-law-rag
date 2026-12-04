import copy
import json
from pathlib import Path

import pytest

from tools.eval import completeness_fixture as subject


@pytest.fixture
def frozen():
    return subject.build()


def test_balanced_derived_controls_with_distinct_completeness_and_support_labels(frozen):
    cases = frozen['cases']
    assert len(cases) == len({c['id'] for c in cases}) == 10
    assert len({c['question'] for c in cases}) == 5
    assert len({c['question_id'] for c in cases}) == 5
    assert all(c['trusted_context'] == [] for c in cases)
    assert sum(c['expected_complete'] for c in cases) == 5
    assert all(c['expected_supported'] for c in cases)
    assert all(c['expected_obligation_count'] == len(c['obligations']) == 2 for c in cases)
    assert frozen['evaluation_role'] == 'development_derived_controls_not_holdout'
    assert frozen['shadow_only'] and frozen['frozen']


def test_pair_changes_only_draft_and_completeness_metadata(frozen):
    for full, omitted in zip(frozen['cases'][::2], frozen['cases'][1::2]):
        for key in ('question', 'question_id', 'trusted_context', 'group', 'parent_case_id', 'cited_ids', 'admitted_chunks', 'obligations', 'expected_supported'):
            assert full[key] == omitted[key]
        assert full['draft'] != omitted['draft']
        assert full['expected_missing_obligation_ids'] == []
        assert len(full['expected_covered_obligation_ids']) == 2
        assert omitted['expected_missing_obligation_ids'] == [full['obligations'][1]['id']]
        assert omitted['expected_covered_obligation_ids'] == [full['obligations'][0]['id']]


def test_source_records_exactly_original_and_prior_positive(frozen):
    parents = {c['id']: c for c in json.loads((subject.ROOT / subject.PRIOR).read_text(encoding='utf-8'))['cases']}
    for case in frozen['cases']:
        parent = parents[case['parent_case_id']]
        assert case['admitted_chunks'] == parent['admitted_chunks']
        assert case['cited_ids'] == parent['cited_ids']
        if case['expected_complete']:
            assert case['draft'] == parent['draft']
        chunks = {c['chunk_id']: c for c in case['admitted_chunks']}
        for obligation in case['obligations']:
            assert obligation['source_quote'] in chunks[obligation['source_chunk_id']]['text']


def test_labels_not_part_of_prompt_allowlist(frozen):
    assert set(frozen['prompt_fields']) == {'question', 'draft', 'cited_ids', 'admitted_chunks'}
    assert not set(frozen['prompt_fields']) & {'obligations', 'expected_complete', 'expected_supported', 'mutation'}


def test_create_only_manifest_hashes_and_determinism(tmp_path, frozen):
    result = subject.generate(output=tmp_path)
    fixture_path = tmp_path / 'completeness-fixture-v1.json'
    manifest_path = tmp_path / 'design-manifest-v1.json'
    assert result['cases'] == 10
    assert json.loads(fixture_path.read_text(encoding='utf-8')) == frozen
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['fixture_sha256'] == subject.sha(fixture_path)
    assert manifest['generator_sha256'] == subject.sha(Path(subject.__file__))
    assert manifest['model_calls'] == 0 and not manifest['promoted']
    assert manifest['independent_completeness_audit'] == 'pending'
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(ValueError, match='immutable_output_exists'):
        subject.generate(output=tmp_path)
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize('name', ['completeness-fixture-v1.json', 'design-manifest-v1.json'])
def test_either_existing_output_blocks_all_writes(tmp_path, name):
    (tmp_path / name).write_text('existing', encoding='utf-8')
    with pytest.raises(ValueError, match='immutable_output_exists'):
        subject.generate(output=tmp_path)
    assert {p.name for p in tmp_path.iterdir()} == {name}
    assert (tmp_path / name).read_text(encoding='utf-8') == 'existing'


@pytest.fixture
def mini_root(tmp_path, monkeypatch):
    prior = json.loads((subject.ROOT / subject.PRIOR).read_text(encoding='utf-8'))
    chosen_ids = {f['parent_id'] for f in subject.FAMILIES}
    prior['cases'] = [c for c in prior['cases'] if c['id'] in chosen_ids]
    chunks = {c['chunk_id']: c for parent in prior['cases'] for c in parent['admitted_chunks']}
    corpus_path, prior_path = tmp_path / subject.CORPUS, tmp_path / subject.PRIOR
    corpus_path.parent.mkdir(parents=True)
    prior_path.write_text(json.dumps(prior, ensure_ascii=False), encoding='utf-8')
    corpus_path.write_text('\n'.join(json.dumps(c, ensure_ascii=False) for c in chunks.values()), encoding='utf-8')
    pins = {str(subject.CORPUS): subject.sha(corpus_path), str(subject.PRIOR): subject.sha(prior_path)}
    monkeypatch.setattr(subject, 'PINS', pins)
    return tmp_path, prior, chunks


def repin(path, monkeypatch):
    pins = dict(subject.PINS)
    pins[str(subject.PRIOR)] = subject.sha(path)
    monkeypatch.setattr(subject, 'PINS', pins)


def test_input_hash_drift_rejected_before_output(mini_root):
    root, _, _ = mini_root
    (root / subject.CORPUS).write_text('drift', encoding='utf-8')
    with pytest.raises(ValueError, match='input_pin_drift'):
        subject.generate(root=root, output='out')
    assert not (root / 'out').exists()


def test_parent_source_drift_rejected(mini_root, monkeypatch):
    root, prior, _ = mini_root
    prior['cases'][0]['admitted_chunks'][0]['text'] += 'fabricated'
    path = root / subject.PRIOR
    path.write_text(json.dumps(prior), encoding='utf-8')
    repin(path, monkeypatch)
    with pytest.raises(ValueError, match='parent_source_drift'):
        subject.build(root)


def test_nonpositive_parent_rejected(mini_root, monkeypatch):
    root, prior, _ = mini_root
    prior['cases'][0]['expected_supported'] = False
    path = root / subject.PRIOR
    path.write_text(json.dumps(prior), encoding='utf-8')
    repin(path, monkeypatch)
    with pytest.raises(ValueError, match='parent_not_positive'):
        subject.build(root)


def test_uncited_parent_source_rejected(mini_root, monkeypatch):
    root, prior, _ = mini_root
    prior['cases'][0]['cited_ids'].append('nonexistent')
    path = root / subject.PRIOR
    path.write_text(json.dumps(prior), encoding='utf-8')
    repin(path, monkeypatch)
    with pytest.raises(ValueError, match='uncited_parent_source'):
        subject.build(root)


def test_bad_obligation_quote_rejected(mini_root, monkeypatch):
    root, _, _ = mini_root
    families = copy.deepcopy(subject.FAMILIES)
    oid, desc, idx, _ = families[0]['obligations'][0]
    families[0]['obligations'][0] = (oid, desc, idx, 'invented unattested quotation')
    monkeypatch.setattr(subject, 'FAMILIES', families)
    with pytest.raises(ValueError, match='obligation_quote_not_exact'):
        subject.build(root)


def test_duplicate_corpus_ids_rejected(mini_root, monkeypatch):
    root, _, chunks = mini_root
    path = root / subject.CORPUS
    path.write_text(path.read_text(encoding='utf-8') + '\n' + json.dumps(next(iter(chunks.values()))), encoding='utf-8')
    pins = dict(subject.PINS)
    pins[str(subject.CORPUS)] = subject.sha(path)
    monkeypatch.setattr(subject, 'PINS', pins)
    with pytest.raises(ValueError, match='duplicate_corpus_chunk'):
        subject.build(root)
