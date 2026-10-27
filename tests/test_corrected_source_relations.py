import pytest

from tools.data.audit_corrected_source_relations import (
    classify_families, exact_body_edges, lexical_edges, verify_pinned_gold_inputs,
    domain_allowed,
)


def group(split, *families):
    return {'id': families[0], 'split': split, 'families': list(families)}


def test_link_to_gold_excludes_entire_component():
    out = classify_families({'A', 'B'}, [group('train', 'A')], [('A', 'B')], {'B'}, set())
    assert {v['status'] for v in out.values()} == {'excluded_gold_component'}


def test_split_conflict_is_not_resolved_by_moving_heldout():
    out = classify_families({'A', 'B'}, [group('train', 'A'), group('test', 'B')], [('A', 'B')], set(), set())
    assert {v['status'] for v in out.values()} == {'quarantine_split_conflict'}


def test_unknown_family_contaminates_linked_train_component():
    out = classify_families({'A', 'B'}, [group('train', 'A')], [('A', 'B')], set(), set())
    assert out['A']['status'] == 'quarantine_unassigned_family_component'


def test_foreign_origin_blocks_component_even_if_same_split():
    out = classify_families({'A', 'B'}, [group('train', 'A', 'B')], [], set(), {'B'})
    assert out['A']['status'] == 'quarantine_corrected_origin_component'


def test_clean_prior_train_retained_for_rejudge_only():
    out = classify_families({'A'}, [group('train', 'A')], [], set(), set())
    assert out['A']['status'] == 'retain_train_group_pending_semantic_reaudit'
    assert out['A']['train_admitted'] is False


def test_exact_body_normalizes_case_and_whitespace_but_not_empty():
    rows = [{'family':'A', 'chunk_id':'a', 'text':' QuY\nĐỊNH '},
            {'family':'B', 'chunk_id':'b', 'text':'quy định'},
            {'family':'C', 'chunk_id':'c', 'text':' '}]
    edges = exact_body_edges(rows)
    assert [(e['a'], e['b']) for e in edges] == [('A', 'B')]


def test_lexical_near_identical_cross_document_edge():
    body = 'người điều khiển xe ô tô phải chấp hành quy định về an toàn giao thông. ' * 8
    rows = [{'family':'A', 'chunk_id':'a', 'text':body},
            {'family':'B', 'chunk_id':'b', 'text':body+' ghi chú.'},
            {'family':'C', 'chunk_id':'c', 'text':'hồ sơ đăng ký gồm giấy tờ và chứng từ.' * 15}]
    edges, _ = lexical_edges(rows)
    assert any({e['a'],e['b']} == {'A','B'} for e in edges)
    assert not any('C' in {e['a'],e['b']} for e in edges)


def test_changed_gold_file_fails_before_inventory(tmp_path):
    p = tmp_path / 'gold.yaml'
    p.write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='gold_input_hash_mismatch'):
        verify_pinned_gold_inputs([{'path':str(p), 'sha256':'bad'}])


def test_tt13_domain_is_chunk_level_and_conservative():
    assert not domain_allowed({'doc_id':'TT-13-2025-BCA-P1', 'chunk_id':'a'}, {'a':1}, set())
    assert not domain_allowed({'doc_id':'TT-13-2025-BCA-P1', 'chunk_id':'a'}, {}, set())
    assert domain_allowed({'doc_id':'TT-13-2025-BCA-P1', 'chunk_id':'a'}, {'a':6}, set())
    assert not domain_allowed({'doc_id':'TT-13-2025-BCA-P1', 'chunk_id':'a'}, {'a':6}, {'a'})
