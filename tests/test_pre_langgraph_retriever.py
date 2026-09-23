from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_rag.runtime.pre_langgraph_retriever import (
    complete_structural_evidence,
    resolve_legal_scope,
    search_document_locked,
)


def test_exhaustive_query_adds_direct_sibling_without_crossing_document():
    index = {"documents": [
        {"chunk_id": "D::dieu_3::khoan_4::diem_a::1", "doc_id": "D", "article": "3", "clause": "4", "point": "a"},
        {"chunk_id": "D::dieu_3::khoan_4::diem_b::2", "doc_id": "D", "article": "3", "clause": "4", "point": "b"},
        {"chunk_id": "OTHER::dieu_3::khoan_4::diem_a::1", "doc_id": "OTHER", "article": "3", "clause": "4", "point": "a"},
    ]}
    rows = [{"chunk_id": "D::dieu_3::khoan_4::diem_b::2", "doc_id": "D", "article": "3", "clause": "4", "point": "b"}]

    expanded, trace = complete_structural_evidence(index, "hồ sơ gồm những hình thức nào", rows, top_k=2)

    assert [row["chunk_id"] for row in expanded] == ["D::dieu_3::khoan_4::diem_b::2", "D::dieu_3::khoan_4::diem_a::1"]
    assert trace["applied"] is True


def test_atomic_query_adds_no_structural_neighbors():
    index = {"documents": [
        {"chunk_id": "D::1", "doc_id": "D", "article": "3", "clause": "4", "point": "a"},
        {"chunk_id": "D::2", "doc_id": "D", "article": "3", "clause": "4", "point": "b"},
    ]}
    rows = [{"chunk_id": "D::2", "doc_id": "D", "article": "3", "clause": "4", "point": "b"}]

    expanded, trace = complete_structural_evidence(index, "mức phạt là bao nhiêu", rows, top_k=2)

    assert expanded == rows
    assert trace["applied"] is False


def _index():
    return build_bm25_index(
        [
            {
                "chunk_id": "TT-79-2024-BCA::dieu_38::0001",
                "doc_id": "TT-79-2024-BCA",
                "article_path": {"article": "Điều 38"},
                "text": "Thông tư này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.",
            },
            {
                "chunk_id": "TT-79-2024-BCA::dieu_6::khoan_1::0002",
                "doc_id": "TT-79-2024-BCA",
                "article_path": {"article": "Điều 6", "clause": "1"},
                "text": "Hồ sơ đăng ký xe gồm giấy khai đăng ký xe.",
            },
            {
                "chunk_id": "TT-47-2024-BGTVT::dieu_4::0001",
                "doc_id": "TT-47-2024-BGTVT",
                "article_path": {"article": "Điều 4"},
                "text": "Thông tư này quy định về kiểm định xe cơ giới.",
            },
        ],
        text_mode="text_only",
    )


def test_explicit_tt79_query_locks_document():
    scope = resolve_legal_scope("Thông tư 79/2024/TT-BCA có hiệu lực khi nào?", _index())

    assert scope.doc_id == "TT-79-2024-BCA"
    assert scope.confidence == "explicit"


def test_ambiguous_location_does_not_overlock():
    scope = resolve_legal_scope("Điểm b quy định thế nào?", _index())

    assert scope.location_filters == {}
    assert scope.ambiguous is True


def test_validity_query_locks_document_but_not_referenced_article():
    scope = resolve_legal_scope(
        "Thông tư 79/2024/TT-BCA có bãi bỏ Điều 2 Thông tư 28/2024/TT-BCA không?",
        _index(),
    )

    assert scope.doc_id == "TT-79-2024-BCA"
    assert scope.location_filters == {}


def test_document_locked_search_keeps_results_in_explicit_document():
    rows, filters = search_document_locked(
        _index(),
        "Thông tư 79/2024/TT-BCA có hiệu lực từ ngày nào?",
        top_k=10,
    )

    assert rows
    assert all(row["doc_id"] == "TT-79-2024-BCA" for row in rows)
    assert filters["scope_lock"]["doc_id"] == "TT-79-2024-BCA"


def test_empty_strict_location_falls_back_to_document_scope():
    rows, filters = search_document_locked(
        _index(),
        "Khoản 9 Điều 6 Thông tư 79/2024/TT-BCA quy định hồ sơ đăng ký xe thế nào?",
        top_k=10,
    )

    assert rows
    assert all(row["doc_id"] == "TT-79-2024-BCA" for row in rows)
    assert filters["scope_lock"]["fallback"] == "document_scope"
