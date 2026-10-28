import hashlib
import json
from pathlib import Path

import pytest


def test_explicit_structural_gate_can_pass_without_claiming_semantic_coverage(tmp_path):
    from tools.data.prepare_proposition_review import inspect_preflight
    root = fixture(tmp_path, families=59)
    result = inspect_preflight(root, structural_gate=True)
    assert result['gate'] == 'PASS_STRUCTURAL_FEASIBILITY'
    assert result['semantic_capacity_verified'] is False
    assert result['metrics']['default_cap_query_slots_upper_bound'] == 354

from tools.data.prepare_proposition_review import export_preflight, inspect_preflight


def fixture(tmp_path, families=10, tables=0):
    split = tmp_path / 'split'
    split.mkdir()
    rows = []
    for i in range(families):
        # Two chunks do not create two articles or twelve query slots.
        for part in (1, 2):
            rows.append({'chunk_id': f'D::dieu_{i+1}::{part}',
                         'canonical_family': f'D::dieu_{i+1}', 'source_node_id': f'D::dieu_{i+1}',
                         'node_kind': 'article', 'split': 'train', 'road_domain_allowed': True,
                         'reason': 'canonical_article_pending_split', 'component_id': 'train-group'})
    for i in range(tables):
        rows.append({'chunk_id': f'table::D::{i}', 'canonical_family': None,
                     'source_node_id': f'table_group::D::{i}', 'node_kind': 'table_group',
                     'split': 'train', 'component_id': 'train-group'})
    rows.append({'chunk_id': 'D::dieu_900::1', 'canonical_family': 'D::dieu_900',
                 'node_kind': 'article', 'split': 'gold_blocked', 'road_domain_allowed': True})
    decisions = split / 'split-decisions.json'
    decisions.write_text(json.dumps(rows), encoding='utf8')
    manifest = {'edition': 'fixture-v2', 'outputs': {'split-decisions.json': hashlib.sha256(decisions.read_bytes()).hexdigest()}}
    (split / 'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
    return split


def test_default_cap_blocks_impossible_minimum_without_claiming_semantic_capacity(tmp_path):
    split = fixture(tmp_path, families=37)
    result = inspect_preflight(split)
    assert result['gate'] == 'STOP_NOT_MET_FEASIBILITY_DEFAULT_CAP'
    assert result['metrics']['eligible_train_canonical_families'] == 37
    assert result['metrics']['eligible_train_article_chunks'] == 74
    assert result['metrics']['default_cap_query_slots_upper_bound'] == 222
    assert result['metrics']['minimum_distinct_coverage_units'] == 350
    assert result['semantic_capacity_verified'] is False
    assert result['corpus_exhausted'] is False
    assert not (split / 'preflight.json').exists()


@pytest.mark.parametrize('families,tables,caps', [(60, 0, ()), (10, 1, ()), (10, 0, None),
                                                (10, 0, ({'family': 'D::dieu_1', 'max_queries': 400},))])
def test_unknown_tables_or_cap_exceptions_require_semantic_feasibility(tmp_path, families, tables, caps):
    result = inspect_preflight(fixture(tmp_path, families, tables), cap_exceptions=caps)
    assert result['gate'] == 'REQUIRE_SEMANTIC_FEASIBILITY'
    assert result['semantic_capacity_verified'] is False


def test_every_output_hash_is_verified_before_decision_parsing(tmp_path):
    split = fixture(tmp_path)
    (split / 'split-decisions.json').write_text('not valid json', encoding='utf8')
    with pytest.raises(ValueError, match='split_output_hash_mismatch'):
        inspect_preflight(split)


def test_export_is_create_only_and_includes_training_article_listing(tmp_path):
    result = inspect_preflight(fixture(tmp_path))
    output = tmp_path / 'preflight'
    export_preflight(result, output, execution_id='test-id')
    assert json.loads((output / 'gate.json').read_text(encoding='utf8'))['execution_id'] == 'test-id'
    assert len((output / 'training-articles.jsonl').read_text(encoding='utf8').splitlines()) == 10
    before = (output / 'manifest.json').read_bytes()
    with pytest.raises(FileExistsError):
        export_preflight(result, output, execution_id='new-id')
    assert (output / 'manifest.json').read_bytes() == before
