import hashlib

from traffic_eval.retrieval.legal_query_rewrite import (
    LegalQueryRewrite,
    reciprocal_rank_fuse,
    search_with_optional_rewrite,
    validate_rewrite,
)
from traffic_corpus.chunking.bm25 import build_bm25_index


def _record(query: str, rewrite: str, **overrides) -> LegalQueryRewrite:
    values = {
        "source_query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
        "rewritten_query": rewrite,
        "equivalent_terms": (),
        "status": "ok",
    }
    values.update(overrides)
    return LegalQueryRewrite(**values)


def test_rejects_rewrite_that_invents_legal_numbers():
    query = "xe may boc dau bi phat sao"
    result = validate_rewrite(query, _record(query, "xe máy bốc đầu phạt 8.000.000 đồng theo Điều 34"))

    assert result.accepted is False
    assert "invented_number_tokens" in result.reasons


def test_rejects_source_hash_mismatch():
    query = "xe may boc dau bi phat sao"
    result = validate_rewrite(query, _record("câu khác", "xe máy chạy một bánh bị xử phạt thế nào"))

    assert result.accepted is False
    assert "source_query_hash_mismatch" in result.reasons


def test_invalid_rewrite_falls_back_to_original_results_exactly():
    chunks = [
        {"chunk_id": "a", "doc_id": "ND-168-2024", "text": "Người điều khiển xe mô tô chạy bằng một bánh bị xử phạt."},
        {"chunk_id": "b", "doc_id": "LAW-TTATGTDB-2024", "text": "Quy tắc an toàn giao thông đường bộ."},
    ]
    index = build_bm25_index(chunks, text_mode="text_only")
    query = "bốc đầu xe máy"
    invalid = _record(query, "bốc đầu xe máy phạt 8 triệu")

    rows, trace = search_with_optional_rewrite(index, query, invalid, top_k=2)
    baseline, _ = search_with_optional_rewrite(index, query, None, top_k=2)

    assert [row["chunk_id"] for row in rows] == [row["chunk_id"] for row in baseline]
    assert trace["rewrite_applied"] is False


def test_rrf_preserves_original_top_result():
    original = [{"chunk_id": "exact", "doc_id": "D", "score": 10}, {"chunk_id": "other", "doc_id": "D", "score": 5}]
    rewritten = [{"chunk_id": "semantic", "doc_id": "D", "score": 9}, {"chunk_id": "other", "doc_id": "D", "score": 8}]

    rows = reciprocal_rank_fuse(original, rewritten, top_k=2)

    assert rows[0]["chunk_id"] == "exact"
