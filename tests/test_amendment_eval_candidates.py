from tools.data.amendment_eval_candidates import build_case_candidates


def test_builds_exact_positive_quotes_and_does_not_coerce_unreviewed_candidates():
    case = {
        "id": "v1", "question": "Mức phạt A?", "expected_doc_ids": ["LAW"],
        "required_facts": [{"text": "Mức phạt là 10 đồng", "supported_by": ["OLD"]}],
        "relevant_chunk_ids": ["OLD"],
    }
    chunks = [
        {"chunk_id": "NEW", "doc_id": "LAW", "text": "Mức phạt là 10 đồng.", "enriched_text": "Điều 1\nMức phạt là 10 đồng."},
        {"chunk_id": "N1", "doc_id": "OTHER", "text": "Quy định về đào tạo.", "enriched_text": "Điều 2\nQuy định về đào tạo."},
        {"chunk_id": "U1", "doc_id": "OTHER2", "text": "Nội dung gần truy vấn.", "enriched_text": "Nội dung gần truy vấn."},
    ]
    split = {
        "NEW": {"canonical_family": "LAW::dieu_1", "split": "gold_blocked"},
        "N1": {"canonical_family": "OTHER::dieu_2", "split": "gold_blocked"},
        "U1": {"canonical_family": "OTHER2::dieu_1", "split": "gold_blocked"},
    }
    row = build_case_candidates(case, chunks, split, {"OLD": "NEW"}, pool_size=3, min_negatives=1)
    assert row["gate"] == "PASS_CASE_CANDIDATES"
    positive = next(x for x in row["candidates"] if x["label"] == "positive")
    assert positive["quotes"] == ["Mức phạt là 10 đồng."]
    assert positive["supported_fact_indexes"] == [0]
    assert any(x["label"] == "negative" for x in row["candidates"])
    assert any(x["label"] == "unlabeled" for x in row["candidates"])


def test_train_family_and_missing_fact_binding_block_case():
    case = {"id": "v", "question": "Q", "expected_doc_ids": ["LAW"],
            "required_facts": [{"text": "F", "supported_by": ["OLD"]}], "relevant_chunk_ids": ["OLD"]}
    chunks = [{"chunk_id": "NEW", "doc_id": "LAW", "text": "F", "enriched_text": "F"}]
    split = {"NEW": {"canonical_family": "LAW::dieu_1", "split": "train"}}
    row = build_case_candidates(case, chunks, split, {}, pool_size=1, min_negatives=0)
    assert row["gate"] == "STOP_NOT_MET_CASE_CANDIDATES"
    assert "required_fact_source_rebind_missing" in row["reasons"]


def test_insufficient_verified_negatives_is_explicit_blocker():
    case = {"id": "v", "question": "Q", "expected_doc_ids": ["LAW"],
            "required_facts": [{"text": "F", "supported_by": ["NEW"]}], "relevant_chunk_ids": ["NEW"]}
    chunks = [{"chunk_id": "NEW", "doc_id": "LAW", "text": "F", "enriched_text": "F"}]
    split = {"NEW": {"canonical_family": "LAW::dieu_1", "split": "gold_blocked"}}
    row = build_case_candidates(case, chunks, split, {"NEW": "NEW"}, pool_size=1, min_negatives=2)
    assert "verified_negative_minimum_not_met" in row["reasons"]


def test_unanswerable_no_evidence_control_does_not_require_positive():
    case = {"id": "u", "question": "Ngoài corpus?", "answerable": False,
            "expected_doc_ids": [], "relevant_chunk_ids": [],
            "required_facts": [{"text": "Nêu không đủ căn cứ", "supported_by": []}]}
    chunks = [
        {"chunk_id": "N1", "doc_id": "D1", "text": "A", "enriched_text": "A"},
        {"chunk_id": "N2", "doc_id": "D2", "text": "B", "enriched_text": "B"},
    ]
    split = {
        "N1": {"canonical_family": "D1::dieu_1", "split": "gold_blocked"},
        "N2": {"canonical_family": "D2::dieu_1", "split": "gold_blocked"},
    }
    row = build_case_candidates(case, chunks, split, {}, pool_size=2, min_negatives=2)
    assert row["gate"] == "PASS_CASE_CANDIDATES"
    assert row["case_mode"] == "no_evidence_control"
    assert row["label_counts"]["positive"] == 0
