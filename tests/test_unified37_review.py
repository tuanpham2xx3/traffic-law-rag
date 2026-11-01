import hashlib
import json

import pytest

from tools.data.build_unified37_review import build_review, contextual_statement, pdf_url, render_html, overlay_exact_units, unreliable_caption


def test_embedded_json_cannot_close_script():
    html = render_html({'tables': [{'raw_table': '</script><script>alert(1)</script>'}], 'sources': [], 'documents': [], 'relations': {}, 'counts': {}})
    assert '</script><script>alert(1)</script>' not in html
    assert '\\u003c/script' in html
    assert '.textContent' in html


def test_numeric_statement_requires_context_and_never_inherits_approval():
    assert contextual_statement({'statement': '910', 'semantic_admitted': True})['semantic_admitted'] is False
    assert contextual_statement({'statement': 'Xe: 910 đồng', 'subject': 'Xe', 'inherited_review': 'verified_visual'})['semantic_admitted'] is False


def test_fee_overlay_binds_exact_ids_and_preserves_history():
    base = [{'unit_id':'A','source_relative_usable':False,'inherited_review':'verified_visual'}]
    result = overlay_exact_units(base,[{'unit_id':'A','source_relative_usable':True}])
    assert result[0]['source_relative_usable'] is True
    assert result[0]['inherited_review'] == 'verified_visual'
    assert result[0]['prior_context_revision']['source_relative_usable'] is False
    with pytest.raises(ValueError):
        overlay_exact_units(base,[{'unit_id':'unknown'}])


def test_actual_garbled_caption_is_marked_without_altering_raw():
    assert unreliable_caption('ND-158-2024-PART1::L3790','2+Y3+xIBI') is True
    assert unreliable_caption('other','ròa caption') is True
    assert unreliable_caption('other','Biểu mức thu lệ phí') is False


def test_pdf_url_is_exact_physical_pdf_local_page():
    source = {'pdf_bindings': [{'path': 'sources/pdfs/abc.pdf', 'sha256': 'abc', 'page_count': 12}]}
    assert pdf_url(source, 4) == '../sources/pdfs/abc.pdf#page=4'
    assert pdf_url(source, 13) is None
    assert pdf_url(source, None) is None


def test_build_groups_inherited_tables_and_refuses_review_overwrite(tmp_path):
    def put(name, data):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(''.join(json.dumps(row) + '\n' for row in data))
    put('sources.jsonl', [{'source_id': 'X', 'instrument_id': 'X', 'pdf_bindings': []}])
    put('documents.jsonl', [{'instrument_id': 'X', 'source_ids': ['X']}])
    put('tables/markdown-tables.jsonl', [])
    put('semantic/table-units.jsonl', [])
    put('tables/inherited-evidence.jsonl', [
        {'origin': 'historical_table_manifest', 'inherited_review': 'approved', 'raw_record': {'table_id': 'T', 'doc_id': 'X', 'pages': [1]}},
        {'origin': 'inherited_fact', 'inherited_review': 'verified_visual', 'raw_record': {'table_id': 'T', 'doc_id': 'X', 'fact_text': '910'}}])
    put('semantic/inherited-context-units-v1.jsonl', [{'raw_record': {'table_id': 'T', 'doc_id': 'X'}, 'statement': 'Xe: 910 đồng', 'source_relative_usable': True, 'source_pdf_identity_bound': True, 'new_visual_fidelity_verified': False, 'inherited_review': 'verified_visual'}])
    result = build_review(tmp_path)
    assert result['counts']['inherited_tables'] == 1
    assert result['counts']['inherited_facts'] == 1
    assert result['counts']['semantic_admitted'] == 0
    assert result['counts']['reusable_inherited'] == 1
    assert result['counts']['source_relative_units'] == 1
    assert any(x['path']=='semantic/inherited-context-units-v1.jsonl' for x in result['input_pins'])
    assert (tmp_path / 'review/index.html').is_file()
    assert result['html_sha256'] == hashlib.sha256((tmp_path / 'review/index.html').read_bytes()).hexdigest()
    with pytest.raises(FileExistsError):
        build_review(tmp_path)


def test_verified_overlay_replaces_active_draft_and_preserves_details(tmp_path):
    def put(name, data):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(''.join(json.dumps(row) + '\n' for row in data))
    put('sources.jsonl', [])
    put('documents.jsonl', [])
    put('tables/markdown-tables.jsonl', [{'table_id': 'T', 'source': {}, 'blocked_reasons': ['old']}])
    put('semantic/table-units.jsonl', [{'table_id': 'T', 'statement': 'Old draft'}])
    put('tables/inherited-evidence.jsonl', [])
    put('semantic/verified-table-units-v1.jsonl', [{'table_id': 'T', 'statement': 'Xe: 910 đồng', 'current_source_binding_verified': True, 'semantic_admitted': True, 'source_relative_usable': True, 'table_pdf_visual_verified': True}])
    build_review(tmp_path)
    import re
    html = (tmp_path / 'review/index.html').read_text(encoding='utf-8')
    data = json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])
    table = data['tables'][0]
    assert len(table['units']) == 1
    assert table['units'][0]['display_statement'] == 'Xe: 910 đồng'
    assert table['draft_units'][0]['display_statement'] == 'Old draft'
    assert table['blocked_reasons'] == []
