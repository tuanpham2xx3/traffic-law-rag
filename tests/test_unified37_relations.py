import copy
import io
import json
import sys

import pytest

from tools.data.unified37_relations import normalize_relationships, scan_source, build_relationships


DOCUMENTS = [
    {'instrument_id': 'ND-218-2026', 'source_ids': ['ND-218-2026-PART1', 'ND-218-2026-PART2']},
    {'instrument_id': 'ND-158-2024', 'source_ids': ['ND-158-2024-PART1']},
]


def test_alias_identity_keeps_original_parts_and_raw_immutable():
    row = {'edge_id': 'e', 'source_doc': 'ND-218-2026-PART2',
           'target_doc': 'ND-158-2024-PART1', 'operation': 'amends',
           'operative_quote': 'Sửa đổi', 'physical_pages': [3]}
    original = copy.deepcopy(row)
    result = normalize_relationships([row], DOCUMENTS)[0]
    assert row == original
    assert result['source_doc'] == 'ND-218-2026'
    assert result['source_alias'] == 'ND-218-2026-PART2'
    assert result['source_part_id'] == 'PART2'
    assert result['target_doc'] == 'ND-158-2024'
    assert result['physical_pages'] == [3]
    assert result['historical_record'] == original


def test_missing_target_is_explicitly_external_without_fabricated_text():
    result = normalize_relationships([{'source_doc': 'ND-218-2026',
        'target_doc': 'ND-135-2021', 'operation': 'repeals'}], DOCUMENTS)[0]
    assert result['target_resolution'] == 'external_missing_from_bundle'
    assert result['target_doc'] == 'ND-135-2021'
    assert result['current_source_binding_verified'] is False


def test_blocked_review_and_unknown_dates_are_never_promoted():
    row = {'source_doc': 'ND-218-2026', 'target_doc': 'ND-158-2024',
           'operation': 'amends', 'verdict': 'verified_scope', 'admitted': True,
           'final_acceptance_v13': {'disposition': 'blocked_no_source_promotion', 'admitted': False},
           'effective_from': None}
    result = normalize_relationships([row], DOCUMENTS)[0]
    assert result['inherited_disposition'] == 'blocked_no_source_promotion'
    assert result['admitted'] is False
    assert result['date_certified'] is False
    assert result['current_legal_validity_certified'] is False
    assert result['historical_record']['admitted'] is True


@pytest.mark.parametrize('operation', ['duplicate', 'lexical_overlap', 'split', 'same_source_group'])
def test_structural_and_lexical_edges_are_not_legal_effects(operation):
    result = normalize_relationships([{'source_doc': 'ND-218-2026',
        'target_doc': 'ND-158-2024', 'operation': operation}], DOCUMENTS)[0]
    assert result['relationship_class'] == 'structural_link'
    assert result['verified_atomic_event'] is False


def test_mention_of_amendment_is_not_an_atomic_event():
    result = normalize_relationships([{'source_doc': 'ND-218-2026',
        'target_doc': None, 'operation': 'amends', 'record_type': 'source_discovery_mention'}], DOCUMENTS)[0]
    assert result['relationship_class'] == 'discovery_mention'
    assert result['verified_atomic_event'] is False


def test_nd236_override_preserves_literal_reference_without_blanket_approval():
    row = {'source_doc': 'ND-236-2026-PART1', 'target_doc': 'ND-236-2026',
           'operation': 'citation', 'operative_quote': 'tại Điều 12 Nghị định này',
           'source_internal_reference_conflict': 'literal Article12 criticism'}
    result = normalize_relationships([row], DOCUMENTS)[0]
    assert result['operative_quote'] == row['operative_quote']
    assert result['provenance_override']['scope'] == 'internal_reference_criticism_only'
    assert result['current_legal_validity_certified'] is False
    assert result['admitted'] is False


def test_scan_keeps_exact_quote_line_hash_and_part_local_page():
    text = '---\ndoc_id: ND-218-2026-PART2\n---\n<!-- tc_page: 3 method: tesseract -->\nSửa đổi Điều 7 Nghị định số 158/2024/NĐ-CP.\nDẫn chiếu khoản 2 Điều 8.\n'
    source = {'source_id': 'ND-218-2026-PART2', 'instrument_id': 'ND-218-2026',
              'part_id': 'PART2', 'markdown_sha256': 'hash', 'markdown_path': 'source.md'}
    rows = scan_source(text, source)
    assert len(rows) == 2
    assert rows[0]['quote'] == 'Sửa đổi Điều 7 Nghị định số 158/2024/NĐ-CP.'
    assert rows[0]['line_start'] == 5
    assert rows[0]['physical_page'] == 3
    assert rows[0]['part_id'] == 'PART2'
    assert len(rows[0]['quote_sha256']) == 64
    assert rows[0]['verified_atomic_event'] is False


def test_scan_unknown_page_stays_unknown():
    rows = scan_source('Điều 7 được sửa đổi.', {'source_id': 'X', 'instrument_id': 'X'})
    assert rows[0]['physical_page'] is None
    assert rows[0]['page_binding_verified'] is False


def test_build_refuses_existing_output(tmp_path):
    output = tmp_path / 'relationships'
    output.mkdir()
    with pytest.raises(FileExistsError):
        build_relationships(tmp_path, tmp_path / 'discovery.json', output)


def test_build_rejects_changed_bundle_bytes_before_output(tmp_path):
    bundle = tmp_path / 'bundle'
    bundle.mkdir()
    discovery = tmp_path / 'discovery.json'
    discovery.write_text(json.dumps({'inputs': []}), encoding='utf-8')
    (bundle / 'documents.jsonl').write_text('\n'.join(json.dumps({'instrument_id': str(i)}) for i in range(33)), encoding='utf-8')
    (bundle / 'sources.jsonl').write_text('\n'.join(json.dumps({'source_id': str(i)}) for i in range(37)), encoding='utf-8')
    (bundle / 'source.md').write_text('changed source', encoding='utf-8')
    (bundle / 'source-manifest.json').write_text(json.dumps({'files': [{'path': 'source.md', 'sha256': 'wrong'}]}), encoding='utf-8')
    with pytest.raises(ValueError, match='Bundle input hash mismatch'):
        build_relationships(bundle, discovery)
    assert not (bundle / 'relationships').exists()


def test_cli_can_report_success_on_windows_ascii_console(monkeypatch):
    from tools.data import unified37_relations as module
    monkeypatch.setattr(module, 'build_relationships', lambda *args: {'policy': 'Điều12', 'input_pins': []})
    stream = io.TextIOWrapper(io.BytesIO(), encoding='ascii')
    monkeypatch.setattr(sys, 'stdout', stream)
    assert module.main([]) == 0
    stream.flush()
