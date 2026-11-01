import pytest

from tools.data.unified37_relation_bindings import bind_quote, audit_relationship, run_audit


def source(source_id, text):
    return {'source_id': source_id, 'instrument_id': source_id.split('-PART')[0],
            'markdown_path': source_id + '.md', 'markdown_sha256': 'hash',
            'text': text, 'part_id': source_id.split('-')[-1], 'pdf_bindings': []}


def test_whitespace_only_binding_retains_quote_page_and_offsets():
    text = '<!-- tc_page: 2 method: tesseract -->\nĐiều 7.\nSố tiền  150 đồng.'
    result = bind_quote('Điều 7. Số tiền 150 đồng.', 'ND-1-2024', [source('ND-1-2024-PART1', text)])
    assert result['status'] == 'PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE'
    assert result['matches'][0]['physical_pages'] == [2]
    assert result['matches'][0]['exact_source_excerpt'] == 'Điều 7.\nSố tiền  150 đồng.'


def test_numbers_accents_and_d_d_are_not_normalized():
    sources = [source('ND-1-2024-PART1', 'Điểm d số tiền 150 đồng.')]
    for quote in ['Điểm đ số tiền 150 đồng.', 'Điểm d số tiền 15 đồng.', 'Diem d số tiền 150 đồng.']:
        assert bind_quote(quote, 'ND-1-2024', sources)['status'] == 'QUOTE_NOT_FOUND_CURRENT_MARKDOWN'


def test_same_quote_in_two_parts_is_ambiguous():
    result = bind_quote('Số tiền 150 đồng.', 'ND-1-2024',
        [source('ND-1-2024-PART1', 'Số tiền 150 đồng.'), source('ND-1-2024-PART2', 'Số tiền 150 đồng.')])
    assert result['status'] == 'AMBIGUOUS_MULTIPLE_CURRENT_MATCHES'
    assert len(result['matches']) == 2


def test_external_target_is_absence_not_source_evidence_failure():
    row = {'edge_id': 'e', 'source_doc': 'ND-1-2024', 'target_doc': 'ND-2-2024',
           'operative_quote': 'Sửa đổi Điều 1.', 'inherited_disposition': 'blocked_no_source_promotion',
           'final_acceptance_v13': {'disposition': 'blocked_no_source_promotion', 'admitted': False}}
    result = audit_relationship(row, [source('ND-1-2024-PART1', 'Sửa đổi Điều 1.')])
    assert result['source_quote']['status'] == 'PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE'
    assert result['target_quote']['status'] == 'EXTERNAL_INSTRUMENT_NOT_IN_SELECTED37'
    assert result['inherited_closure_disposition'] == 'blocked_no_source_promotion'
    assert result['train_admitted'] is False
    assert result['current_legal_validity_certified'] is False


def test_crosspage_marker_is_metadata_but_pages_stay_physical():
    text = '<!-- tc_page: 1 method: tesseract -->\nSửa đổi\n<!-- tc_page: 2 method: tesseract -->\nĐiều 7.'
    result = bind_quote('Sửa đổi Điều 7.', 'ND-1-2024', [source('ND-1-2024-PART1', text)])
    assert result['matches'][0]['physical_pages'] == [1, 2]


def test_no_page_marker_is_not_a_verified_pdf_page():
    result = bind_quote('Điều 7.', 'ND-1-2024', [source('ND-1-2024-PART1', 'Điều 7.')])
    assert result['matches'][0]['physical_pages'] == []
    assert result['matches'][0]['pdf_fidelity_certified'] is False


def test_run_refuses_existing_binding_revision(tmp_path):
    output = tmp_path / 'current-bindings-v1'
    output.mkdir()
    with pytest.raises(FileExistsError):
        run_audit(tmp_path, output)


def test_metadata_cannot_supply_a_quote_and_missing_quote_stays_missing():
    sources = [source('ND-1-2024-PART1', '---\ntitle: Điều 7.\n---\nĐiều 8.')]
    assert bind_quote('Điều 7.', 'ND-1-2024', sources)['status'] == 'QUOTE_NOT_FOUND_CURRENT_MARKDOWN'
    assert bind_quote(None, 'ND-1-2024', sources)['status'] == 'NO_HISTORICAL_QUOTE_AVAILABLE'
