import json

import pytest

import scripts.generate_gold_pilot_blueprint_9router as generator
from scripts.generate_gold_pilot_blueprint_9router import BLUEPRINT, build_case_record, load_exclusions, select_sources, source_group, too_similar, validate_case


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


def test_file_exclusions_merge_with_individual_flags_and_filter_sources(tmp_path):
    path = tmp_path / "exclusions.json"
    path.write_text(json.dumps({"schema_version": "holdout-v2-contamination-registry-v1",
        "normalized_questions": [], "citation_ids": ["file-id"], "source_groups": ["D|1|1"],
        "profile_targets": [], "observed_case_ids": []}), encoding="utf-8")
    ids, groups = load_exclusions(path, ["flag-id"], ["E|2|1"])
    assert ids == {"file-id", "flag-id"}
    assert groups == {"D|1|1", "E|2|1"}
    chunks = [
        {"chunk_id": "file-id", "doc_id": "A", "page_start": 1, "text": "x" * 300, "article_path": {"article": "1"}},
        {"chunk_id": "group-id", "doc_id": "D", "page_start": 1, "text": "x" * 300, "article_path": {"article": "1", "clause": "1"}},
        {"chunk_id": "fresh", "doc_id": "F", "page_start": 1, "text": "x" * 300, "article_path": {"article": "3"}},
    ]
    selected = select_sources(chunks, seed=1, quotas={"direct": 1}, excluded_ids=ids, excluded_groups=groups)
    assert selected["direct"][0]["chunk_id"] == "fresh"


@pytest.mark.parametrize("payload", [
    {},
    {"schema_version": "holdout-v2-contamination-registry-v1"},
    {"schema_version": "holdout-v2-contamination-registry-v1", "normalized_questions": [],
     "citation_ids": [], "source_groups": [], "profile_targets": []},
    {"schema_version": "holdout-v2-contamination-registry-v1", "normalized_questions": [],
     "citation_ids": {}, "source_groups": [], "profile_targets": [], "observed_case_ids": []},
    {"schema_version": "holdout-v2-contamination-registry-v999", "normalized_questions": [],
     "citation_ids": [], "source_groups": [], "profile_targets": [], "observed_case_ids": []},
])
def test_invalid_exclusions_schema_fails_before_router_lookup(tmp_path, monkeypatch, payload):
    exclusions = tmp_path / "exclusions.json"
    exclusions.write_text(json.dumps(payload), encoding="utf-8")
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text("", encoding="utf-8")
    gold = tmp_path / "gold.yaml"
    gold.write_text("cases: []\n", encoding="utf-8")
    monkeypatch.setattr(generator, "active_router_key", lambda *_: pytest.fail("Router key lookup occurred"))
    with pytest.raises(ValueError, match="exclusions JSON"):
        generator.main(["--chunks", str(chunks), "--existing-gold", str(gold),
                        "--out", str(tmp_path / "out.yaml"), "--exclusions-json", str(exclusions)])


def test_complete_empty_exclusions_schema_is_valid(tmp_path):
    path = tmp_path / "exclusions.json"
    path.write_text(json.dumps({"schema_version": "holdout-v2-contamination-registry-v1",
        "normalized_questions": [], "citation_ids": [], "source_groups": [],
        "profile_targets": [], "observed_case_ids": []}), encoding="utf-8")
    assert load_exclusions(path, [], []) == (set(), set())


def test_source_group_is_article_clause_level():
    row = {"doc_id": "D", "article_path": {"article": "Điều 1", "clause": "2", "point": "a"}}
    assert source_group(row) == "D|Điều 1|2"
