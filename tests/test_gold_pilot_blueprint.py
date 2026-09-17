from scripts.generate_gold_pilot_blueprint_9router import BLUEPRINT, build_case_record, source_group, too_similar, validate_case


def test_generated_insufficient_case_preserves_review_fields():
    row = build_case_record(
        model_row={"question": "q", "answerable": False, "expected_answer": "a",
                   "required_facts": ["f"], "citation_chunk_ids": ["c"],
                   "clarification_fields": ["vehicle"], "covered_scenarios": ["car", "bike"]},
        category="insufficient_context",
        primary={"chunk_id": "c", "doc_id": "D", "page_start": 1,
                 "topics": ["penalty_points"], "article_path": {}},
        split="holdout_candidate",
    )
    assert row["clarification_fields"] == ["vehicle"]
    assert row["covered_scenarios"] == ["car", "bike"]
    assert row["source_provenance"]["primary_chunk_id"] == "c"


def test_dev_direct_case_keeps_optional_answerable_fallback():
    row = build_case_record(
        model_row={"question": "q", "expected_answer": "a", "required_facts": ["f"], "citation_chunk_ids": ["c"]},
        category="direct", primary={"chunk_id": "c", "doc_id": "D", "page_start": 1, "topics": []}, split="dev",
    )
    assert row["answerable"] is False


def base(category):
    return {"category": category, "question": "Người lái xe ô tô bị phạt thế nào?", "answerable": True,
            "expected_answer": "Có căn cứ.", "required_facts": ["a", "b", "c"], "citation_chunk_ids": ["a", "b"]}


def test_blueprint_has_30_cases():
    assert sum(BLUEPRINT.values()) == 30


def test_penalty_requires_vehicle():
    row = base("penalty_vehicle_specific")
    row["question"] = "Vi phạm này bị phạt bao nhiêu?"
    assert validate_case(row, "penalty_vehicle_specific", {"a", "b"}) == "penalty_missing_vehicle"


def test_cross_reference_requires_two_citations():
    row = base("cross_reference")
    row["citation_chunk_ids"] = ["a"]
    assert validate_case(row, "cross_reference", {"a"}) == "cross_reference_missing_second_source"


def test_insufficient_must_be_unanswerable():
    row = base("insufficient_context")
    assert validate_case(row, "insufficient_context", {"a", "b"}) == "insufficient_must_be_unanswerable"


def test_insufficient_requires_named_clarification_fields():
    row = base("insufficient_context")
    row["answerable"] = False
    assert validate_case(row, "insufficient_context", {"a", "b"}) == "insufficient_missing_clarification_fields"


def test_rejects_ambiguous_document_reference():
    row = base("direct")
    row["question"] = "Nghị định này quy định thế nào?"
    assert validate_case(row, "direct", {"a", "b"}) == "ambiguous_document_reference"


def test_insufficient_requires_multiple_supported_scenarios():
    row = base("insufficient_context")
    row["answerable"] = False
    row["clarification_fields"] = ["loại phương tiện"]
    row["covered_scenarios"] = ["ô tô"]
    assert validate_case(row, "insufficient_context", {"a", "b"}) == "insufficient_missing_supported_scenarios"


def test_near_duplicate_questions_are_rejected():
    seen = {"nguoi lai xe o to vuot den do bi phat bao nhieu"}
    assert too_similar("Người lái xe ô tô vượt đèn đỏ bị phạt bao nhiêu?", seen)


def test_source_group_is_article_clause_level():
    row = {"doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "a"}}
    assert source_group(row) == "D|Điều 1|2"
