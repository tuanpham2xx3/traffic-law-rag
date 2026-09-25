from scripts.run_gold_scale_answer_9router import (
    acknowledges_insufficient_context,
    balanced_cases,
    expand_internal_cross_references,
    expand_point_siblings,
    verify_input_manifest,
)
import hashlib
import json
import pytest


def test_balanced_cases_round_robins_query_groups():
    rows = [
        {"case_id": "a1", "query_group": "a"},
        {"case_id": "a2", "query_group": "a"},
        {"case_id": "b1", "query_group": "b"},
        {"case_id": "b2", "query_group": "b"},
    ]
    assert [row["case_id"] for row in balanced_cases(rows, 3)] == ["a1", "b1", "a2"]


def test_balanced_cases_zero_limit_means_all_cases():
    rows = [
        {"case_id": "a1", "query_group": "a"},
        {"case_id": "a2", "query_group": "a"},
        {"case_id": "b1", "query_group": "b"},
    ]
    assert {row["case_id"] for row in balanced_cases(rows, 0)} == {"a1", "a2", "b1"}


def test_expand_point_siblings_completes_dominant_clause_without_gold():
    chunks = {
        "a": {"chunk_id": "a", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "a"}},
        "b": {"chunk_id": "b", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "b"}},
        "c": {"chunk_id": "c", "doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "c"}},
    }
    row = expand_point_siblings(
        {"query_group": "exhaustive_list"}, {"retrieved_citations": ["a", "b"]}, chunks, limit=5,
    )
    assert row["retrieved_citations"] == ["a", "b", "c"]


def test_expand_internal_cross_references_adds_clause_that_mentions_named_clause():
    chunks = {
        "anchor": {
            "chunk_id": "anchor", "doc_id": "TT", "text": "5. Quy định phục hồi điểm.",
            "article_path": {"article": "Điều 6", "clause": "5", "point": None},
        },
        "reference": {
            "chunk_id": "reference", "doc_id": "TT",
            "text": "3. Quy định tại khoản 5 Điều này được tiếp tục đến hết ngày 30 tháng 6 năm 2027.",
            "article_path": {"article": "Điều 6", "clause": "3", "point": "a"},
        },
        "noise": {
            "chunk_id": "noise", "doc_id": "TT", "text": "2. Nội dung khác.",
            "article_path": {"article": "Điều 6", "clause": "2", "point": None},
        },
    }
    row = expand_internal_cross_references(
        {"query_group": "cross_reference", "query": "Khoản 5 Điều 6 được tiếp tục đến khi nào?"},
        {"retrieved_citations": ["anchor"]}, chunks, limit=5,
    )
    assert row["retrieved_citations"] == ["anchor", "reference"]


def test_acknowledges_insufficient_context_requires_explicit_uncertainty():
    assert acknowledges_insufficient_context("Câu hỏi còn thiếu dữ kiện về loại xe.")
    assert acknowledges_insufficient_context("Câu hỏi còn thiếu yếu tố quyết định.")
    assert acknowledges_insufficient_context("Câu hỏi còn thiếu tình tiết xác định chủ thể vi phạm.")
    assert acknowledges_insufficient_context("Phạt 4-6 triệu, trừ trường hợp có giấy phép lưu hành.")
    assert acknowledges_insufficient_context("Không thể xác định chính xác vì thiếu loại phương tiện.")
    assert acknowledges_insufficient_context("Cần biết chủ xe là cá nhân hay tổ chức để kết luận.")
    assert not acknowledges_insufficient_context("Mức phạt là 5 triệu đồng.")


def test_verify_input_manifest_rejects_stale_gold(tmp_path):
    gold = tmp_path / "gold.yaml"
    gold.write_text("cases: []\n", encoding="utf-8")
    eval_cases = tmp_path / "eval_cases_normalized.json"
    eval_cases.write_text("[]\n", encoding="utf-8")
    (tmp_path / "input_manifest.json").write_text(json.dumps({
        "source_gold_path": str(gold),
        "source_gold_sha256": hashlib.sha256(gold.read_bytes()).hexdigest(),
    }), encoding="utf-8")
    verify_input_manifest(eval_cases)

    gold.write_text("cases: [changed]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Stale benchmark inputs"):
        verify_input_manifest(eval_cases)
