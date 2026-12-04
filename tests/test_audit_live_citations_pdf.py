import pytest

from tools.eval.audit_live_citations_pdf import citation_location, metadata_failures


def test_citation_location_extracts_stable_legal_path() -> None:
    assert citation_location("ND-168-2024::dieu_7::khoan_11::diem_b::0214") == {
        "doc_id": "ND-168-2024",
        "article": "7",
        "clause": "11",
        "point": "b",
    }


def test_metadata_failures_accepts_verified_inline_pdf_page() -> None:
    citation_id = "ND-168-2024::dieu_7::khoan_11::diem_b::0214"
    detail = {
        "id": citation_id,
        "doc_id": "ND-168-2024",
        "article_path": {"article": "Điều 7", "clause": "11", "point": "b"},
        "page_start": 21,
        "pdf_url": "https://pdf.tuanpq.com/nd-168.pdf",
        "pdf_page_url": "https://pdf.tuanpq.com/nd-168.pdf#page=21",
        "verifier_status": "passed",
        "verified": True,
    }
    assert metadata_failures(citation_id, detail) == []


def test_metadata_failures_rejects_wrong_location_and_page_url() -> None:
    citation_id = "TT-79::dieu_6::khoan_3::0045"
    detail = {
        "id": citation_id,
        "doc_id": "TT-79",
        "article_path": {"article": "Điều 8", "clause": "3"},
        "page_start": 5,
        "pdf_url": "https://pdf.tuanpq.com/tt79.pdf",
        "pdf_page_url": "https://pdf.tuanpq.com/tt79.pdf#page=6",
        "verifier_status": "passed",
        "verified": True,
    }
    assert metadata_failures(citation_id, detail) == ["article_mismatch", "pdf_page_url_mismatch"]


def test_metadata_failures_maps_vietnamese_dd_point_to_chunk_slug() -> None:
    citation_id = "TT-65::dieu_6::khoan_3::diem_dd::0026"
    detail = {
        "id": citation_id,
        "doc_id": "TT-65",
        "article_path": {"article": "Điều 6", "clause": "3", "point": "đ"},
        "page_start": 3,
        "pdf_url": "https://pdf.tuanpq.com/tt65.pdf",
        "pdf_page_url": "https://pdf.tuanpq.com/tt65.pdf#page=3",
        "verifier_status": "passed",
        "verified": True,
    }
    assert metadata_failures(citation_id, detail) == []


@pytest.mark.parametrize('citation_id,doc_id', [
    ('table::TT-13-2025-BCA-P1::p90::t1::schema', 'TT-13-2025-BCA-P1'),
    ('table::TT-13-2025-BCA-P2::p2::t1::(1)', 'TT-13-2025-BCA-P2'),
    ('table::TT-51-2025-BCA::p6::t1::row16', 'TT-51-2025-BCA'),
])
def test_citation_location_table_namespace_not_document(citation_id, doc_id):
    assert citation_location(citation_id) == {'doc_id': doc_id}


def table_detail(citation_id):
    return {'id': citation_id, 'doc_id': 'TT-13-2025-BCA-P1', 'article_path': {},
            'page_start': 90, 'pdf_url': 'https://pdf.tuanpq.com/tt13-p1.pdf',
            'pdf_page_url': 'https://pdf.tuanpq.com/tt13-p1.pdf#page=90',
            'verified': True, 'verifier_status': 'passed'}


def test_table_metadata_accepts_matching_actual_document():
    citation_id = 'table::TT-13-2025-BCA-P1::p90::t1::schema'
    assert metadata_failures(citation_id, table_detail(citation_id)) == []


@pytest.mark.parametrize('field,value,expected', [
    ('doc_id', 'TT-13-2025-BCA-P2', 'doc_id_mismatch'),
    ('doc_id', 'table', 'doc_id_mismatch'),
    ('id', 'another-id', 'resolver_id_mismatch'),
    ('page_start', 0, 'invalid_page_start'),
    ('pdf_url', None, 'invalid_pdf_url'),
    ('pdf_page_url', 'https://pdf.tuanpq.com/tt13-p1.pdf#page=89', 'pdf_page_url_mismatch'),
    ('verified', False, 'citation_not_verified'),
])
def test_table_namespace_fix_does_not_waive_other_checks(field, value, expected):
    citation_id = 'table::TT-13-2025-BCA-P1::p90::t1::schema'
    detail = table_detail(citation_id)
    detail[field] = value
    assert expected in metadata_failures(citation_id, detail)


def test_table_namespace_retains_encoded_legal_location_checks():
    citation_id = 'table::TT-13-2025-BCA-P1::dieu_5::khoan_1::diem_b::p19::t1'
    assert citation_location(citation_id) == {'doc_id': 'TT-13-2025-BCA-P1', 'article': '5', 'clause': '1', 'point': 'b'}
    detail = table_detail(citation_id)
    detail['article_path'] = {'article': 'Điều 6', 'clause': '2', 'point': 'c'}
    assert metadata_failures(citation_id, detail) == ['article_mismatch', 'clause_mismatch', 'point_mismatch']


@pytest.mark.parametrize('citation_id', ['table', 'table::', 'table::::p2::t1'])
def test_malformed_table_identifier_does_not_invent_document(citation_id):
    assert citation_location(citation_id)['doc_id'] == ''
