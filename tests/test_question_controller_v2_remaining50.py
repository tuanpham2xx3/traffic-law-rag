from __future__ import annotations

from tools.data.question_controller_v2_remaining50 import (
    BLOCKED_IDS,
    REVIEW_REVISION,
    select_remaining50_ids,
)


def test_remaining50_selection_is_parent_order_and_two_known_blockers():
    parent = [{"id": f"q{i:03d}"} for i in range(100)]
    admitted = {f"q{i:03d}" for i in range(50)}
    selected = select_remaining50_ids(parent, admitted)
    assert selected == [f"q{i:03d}" for i in range(50, 100)]
    assert len(selected) == 50
    assert REVIEW_REVISION == "merged100-r6"
    assert BLOCKED_IDS == {
        "unified37-b02-b-006",
        "unified37-b02-a-031",
    }


def test_remaining50_selection_rejects_unexpected_parent_or_membership():
    parent = [{"id": f"q{i:03d}"} for i in range(99)]
    try:
        select_remaining50_ids(parent, {f"q{i:03d}" for i in range(50)})
    except ValueError as exc:
        assert "parent" in str(exc)
    else:
        raise AssertionError("invalid parent was accepted")


def test_remaining50_source_review_keeps_two_evidence_blockers_and_does_not_ocr():
    import hashlib
    import json
    from pathlib import Path

    revision = Path("reports/question-pool-controller-v2/merged100-r6")
    manifest = json.loads((revision / "manifest.json").read_text(encoding="utf-8"))
    receipt_path = revision / "review-receipt.json"
    assert manifest["outputs"][receipt_path.name] == hashlib.sha256(receipt_path.read_bytes()).hexdigest()
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["selected_question_count"] == 50
    assert receipt["train_eligible_pre_admission_count"] == 48
    assert receipt["source_reviewed_blocked_count"] == 2
    assert set(receipt["blocked_ids"]) == BLOCKED_IDS
    assert receipt["ocr_rerun"] is False
    assert receipt["provider_calls"] == 0
    assert receipt["gold_test_text_opened"] is False
    lifecycle = [json.loads(line) for line in (revision / "questions.lifecycle-prepublication.jsonl")
                 .read_text(encoding="utf-8").splitlines() if line.strip()]
    blocked_rows = [row for row in lifecycle if row.get("assessment_status") == "source_reviewed_blocked"]
    assert {row["id"] for row in blocked_rows} == BLOCKED_IDS
    assert all(row["train_admitted"] is False for row in blocked_rows)
