import importlib
import hashlib

import pytest


def gate():
    assert importlib.util.find_spec("tools.data.question_pilot50_gate"), "pilot batch verifier missing"
    return importlib.import_module("tools.data.question_pilot50_gate")


def fixture():
    source = {"chunk_id": "D::dieu_1::a", "canonical_family": "D::dieu_1", "passage": "Mức phí dành cho xe A là 100 đồng.",
        "doc_id": "D", "page_start": 1, "page_end": 1, "source_group": "groupD", "split_witness": {"path": "registry", "sha256": "hash"},
        "source_content_hash": "h", "selected37_exact_text_match": True, "exact_split_admission": {"train_admitted": True, "split": "train"}, "status": "TRAIN_AUTHORING_ALLOWED"}
    pool = {source["chunk_id"]: source}
    c = {**source, "source_group_id": source["source_group"], "label": "positive", "supported_fact_indices": [0]}
    negs = []
    for i, text in enumerate(("Quy định xử lý tai nạn đường bộ.", "Cơ sở đăng kiểm phải niêm yết thông tin.")):
        n = {**source, "chunk_id": f"N{i}::dieu_2::a", "canonical_family": f"N{i}::dieu_2", "passage": text}
        pool[n["chunk_id"]] = n
        negs.append({**n, "source_group_id": n["source_group"], "label": "negative", "supported_fact_indices": [], "review_reason": "Nội dung không quy định mức phí của xe A."})
    q = {"id": "q1", "query": "Theo nguồn D, mức phí xe A là bao nhiêu?", "intent": "lookup", "topic": "fees", "style": "direct",
        "required_facts": [{"text": "Xe A có mức phí 100 đồng.", "source_quote": "Mức phí dành cho xe A là 100 đồng.", "supported_by": [source["chunk_id"]]}],
        "candidates": [c, *negs], "reviewer": "Codex", "provider_calls": 0, "train_admitted": False}
    return q, pool


def test_source_supported_batch_reports_three_pairs_without_training_promotion():
    q, pool = fixture()
    r = gate().validate_batch([q], pool, protected_families=set(), existing_queries=set())
    assert r["source_supported_questions"] == 1
    assert r["pairs"] == 3
    assert r["train_admitted"] is False


@pytest.mark.parametrize("mutation", ["quote", "protected", "negative", "source", "duplicate"])
def test_batch_rejects_visibility_leakage_wrong_negative_or_source_drift(mutation):
    q, pool = fixture()
    protected, existing = set(), set()
    if mutation == "quote":
        q["required_facts"][0]["source_quote"] = "Không có trong passage"
    elif mutation == "protected":
        protected.add("D::dieu_1")
    elif mutation == "negative":
        q["candidates"][1]["supported_fact_indices"] = [0]
    elif mutation == "source":
        q["candidates"][0]["passage"] = "Mức phí dành cho xe A là 10 đồng."
    else:
        existing.add(q["query"])
    with pytest.raises(ValueError):
        gate().validate_batch([q], pool, protected_families=protected, existing_queries=existing)


def test_source_match_removes_only_page_marker_comments_never_numbers_or_markup():
    mod = gate()
    text = "Quy định mức" + chr(10) + "<!-- tc_page: 2 method: tesseract -->" + chr(10) + "thu 100 đồng."
    assert mod.source_contains(text, "Quy định mức thu 100 đồng.")
    assert not mod.source_contains(text, "Quy định mức thu 10 đồng.")
    assert not mod.source_contains("Quy định **100** đồng.", "Quy định 100 đồng.")


def test_fact_cannot_hide_missing_support_id_behind_one_valid_support():
    q, pool = fixture()
    q["required_facts"][0]["supported_by"].append("missing")
    with pytest.raises(ValueError, match="fact_support_id_missing"):
        gate().validate_batch([q], pool, protected_families=set(), existing_queries=set())


def test_added_runtime_country_heading_requires_exact_pinned_source(tmp_path):
    p = tmp_path / "law.md"
    p.write_text("Điều 44. Vận tải Việt Nam và Trung Quốc", encoding="utf-8")
    header = p.read_text(encoding="utf-8")
    source = {"passage": "Loại B", "runtime_passage_proposed": "Loại B", "selected37_markdown_matches": [
        {"markdown_path": str(p), "markdown_sha256": hashlib.sha256(p.read_bytes()).hexdigest()}]}
    candidate = {"passage": header + chr(10) + "Loại B", "runtime_context_binding": {
        "heading_quote_exact": header, "source_mdpath": str(p), "source_mdhash": hashlib.sha256(p.read_bytes()).hexdigest()}}
    assert gate().passage_matches_source(candidate, source)
    candidate["runtime_context_binding"]["heading_quote_exact"] = "Vận tải Việt Nam và Lào"
    assert not gate().passage_matches_source(candidate, source)


@pytest.mark.parametrize("field,value", [("page_start", 999), ("doc_id", "WRONG"), ("source_group_id", "WRONG"), ("split_witness", {})])
def test_candidate_provenance_must_match_exact_pool(field, value):
    q, pool = fixture()
    q["candidates"][0][field] = value
    with pytest.raises(ValueError, match="candidate_provenance_mismatch"):
        gate().validate_batch([q], pool, protected_families=set(), existing_queries=set())
