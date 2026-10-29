import pytest

from tools.data.audit_appendix_composition import composition_verdict, payload_span


def test_payload_scope_excludes_contents_and_adjacent_forms():
    text='Phụ lục II\nMẫu số 01\nTOC one\nMẫu số 02\nTOC two\nMẫu số 01\nActual first body\nMẫu số 02\nActual second body\nPhụ lục III\nNext appendix\n'
    start,end,quote=payload_span(text,'Mẫu số 01 Phụ lục II')
    assert quote==text[start:end]
    assert 'Actual first body' in quote
    assert 'TOC' not in quote and 'Actual second body' not in quote


def test_composition_cannot_clear_old_phrase_still_present():
    assert composition_verdict('SỞ GIAO THÔNG\nVẬN TẢI tiếp nhận hồ sơ','Sở Giao thông vận tải')=='blocked_old_phrase_remains_in_replacement'
    assert composition_verdict('SỞ XÂY DỰNG tiếp nhận hồ sơ','Sở Giao thông vận tải')=='compatible_replacement_body_supersedes_old_term'


def test_missing_full_form_boundary_fails_closed():
    with pytest.raises(ValueError,match='expected_contents_and_payload_headings'):
        payload_span('Phụ lục II\nMẫu số 01\nOnly one uncertain heading\n','Mẫu số 01 Phụ lục II')
