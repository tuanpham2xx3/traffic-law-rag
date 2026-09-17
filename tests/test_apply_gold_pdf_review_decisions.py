import pytest

from scripts.apply_gold_pdf_review_decisions import apply_decisions, merge_review_rounds


def test_separates_review_and_preserves_source():
    gold = {"schema_version": "pilot", "cases": [{"id": "a", "status": "provisional"}, {"id": "b"}]}
    review = {"schema_version": "gold-pdf-review-v1", "decisions": [
        {"id": "a", "verdict": "approve", "note": "ok"},
        {"id": "b", "verdict": "risk", "note": "missing context"},
    ]}
    approved, backlog = apply_decisions(gold, review)
    assert approved["cases"][0]["status"] == "human_reviewed_pilot"
    assert backlog["cases"][0]["note"] == "missing context"
    assert gold["cases"][0]["status"] == "provisional"


def test_rejects_missing_decision():
    with pytest.raises(ValueError, match="match Gold"):
        apply_decisions({"cases": [{"id": "a"}]}, {"schema_version": "gold-pdf-review-v1", "decisions": []})


def test_merge_followup_only_replaces_prior_pending_ids():
    base = {"schema_version": "gold-pdf-review-v1", "decisions": [
        {"id": "a", "verdict": "approve", "note": "first round"},
        {"id": "b", "verdict": "risk", "note": "fix"},
    ]}
    followup = {"schema_version": "gold-pdf-review-v1", "decisions": [
        {"id": "b", "verdict": "approve", "note": "fixed"},
    ]}
    merged = merge_review_rounds(base, followup)
    assert merged["decisions"] == [base["decisions"][0], followup["decisions"][0]]
    assert base["decisions"][1]["verdict"] == "risk"
    with pytest.raises(ValueError, match="pending cases exactly"):
        merge_review_rounds(base, {**followup, "decisions": [{"id": "a", "verdict": "approve"}]})
