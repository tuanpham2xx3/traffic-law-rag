from pathlib import Path

from tools.data.question_controller_v2_next15 import build_next15_rows
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative


def test_next_fifteen_source_review_and_admission_fail_closed():
    root = Path.cwd()
    parent = (root / "reports/unified37-merged100-v3/questions.jsonl").read_bytes()
    rows, receipt = build_next15_rows(
        root, tokenizer_path=Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json"))
    admitted, evidence = build_admission_derivative(root, rows)
    assert (root / "reports/unified37-merged100-v3/questions.jsonl").read_bytes() == parent
    assert len(rows) == len(admitted) == 15
    assert receipt["provider_calls"] == 0 and receipt["gold_test_text_opened"] is False
    assert len(receipt["source_pages_visually_reviewed"]) == 10
    assert evidence["report"]["exact_split_rows"] == 75
    assert evidence["report"]["protected_group_count"] == 7
    assert evidence["report"]["protected_clear_group_count"] == 7

    by_id = {row["id"]: row for row in admitted}
    assert all(row["source_valid"] is True and row["gate_results"]["unit"] is True
               and row["gate_valid"] is True for row in admitted)
    assert sum(row["gate_valid"] is True for row in admitted) == 15
    manual_reviews = receipt["manual_unit_crosswalk_reviews"]
    assert {row["question_id"] for row in manual_reviews} == {
        "unified37-pilot-b01-020", "unified37-pilot-b01-022", "unified37-pilot-b01-024"}
    assert all(row["unit_ledger_mutated"] is False for row in manual_reviews)
    assert all(row["train_admitted"] is False for row in admitted)

    partials = {
        row["id"]: [candidate for candidate in row["candidates"] if candidate["label"] == "partial"]
        for row in rows
    }
    assert len(partials["unified37-pilot-b01-019"]) == 1
    assert len(partials["unified37-pilot-b01-021"]) == 1
    assert len(partials["unified37-pilot-b01-022"]) == 1
    assert len(partials["unified37-pilot50-027"]) == 2
    assert all(candidate["verified"] is True and candidate["reason"]
               for candidates in partials.values() for candidate in candidates)


def test_next_fifteen_positive_quotes_visible_and_candidate_labels_are_complete():
    rows, _ = build_next15_rows(
        Path.cwd(), tokenizer_path=Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json"))
    for row in rows:
        assert row["pair384_audit"]["passed"] is True
        assert row["label_counts"]["positive"] == 1
        assert row["label_counts"]["negative"] >= 2
        assert all(candidate["fact_revision_sha256"] == row["fact_revision_sha256"]
                   for candidate in row["candidates"])
