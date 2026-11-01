import pytest

from tools.data.question_controller_v2_contract import (
    ContractError,
    classify_question,
    summarize_terminal_rows,
    verify_question_row,
)


def valid_row():
    return {
        "id": "pilot-1",
        "parent_question_sha256": "a" * 64,
        "source_valid": True,
        "gate_valid": True,
        "train_admitted": True,
        "gate_results": {
            "source": True,
            "unit": True,
            "labels": True,
            "pair384": True,
            "split_witness": True,
            "protected_scope": True,
            "controller_admission": True,
        },
        "disposition": "TRAIN_ADMITTED",
        "blockers": [],
    }


def test_rejects_string_boolean_and_does_not_coerce_it():
    row = valid_row()
    row["gate_results"]["source"] = "true"
    assert "gate_boolean_invalid:source" in verify_question_row(row)


def test_rejects_missing_parent_hash():
    row = valid_row()
    row.pop("parent_question_sha256")
    assert "parent_question_sha256_missing_or_invalid" in verify_question_row(row)


def test_train_admitted_requires_every_gate_and_true_controller_admission():
    row = valid_row()
    row["gate_results"]["protected_scope"] = False
    assert "train_admitted_without_all_gates" in verify_question_row(row)


def test_blocked_requires_specific_blocker_code():
    row = valid_row()
    row.update({"gate_valid": False, "train_admitted": False, "disposition": "BLOCKED", "blockers": []})
    assert "blocked_without_blocker_code" in verify_question_row(row)


def test_classification_and_metrics_use_terminal_disposition_only():
    blocked = valid_row()
    blocked.update({
        "gate_valid": True,
        "train_admitted": False,
        "gate_results": {**blocked["gate_results"], "controller_admission": False},
        "disposition": "BLOCKED",
        "blockers": ["controller_not_published"],
        "source_status": "SOURCE_VALID",
    })
    admitted = valid_row()

    assert classify_question(blocked) == "BLOCKED"
    assert classify_question(admitted) == "TRAIN_ADMITTED"
    assert summarize_terminal_rows([blocked, admitted]) == {
        "source_valid": 2,
        "gate_valid": 2,
        "train_admitted": 1,
        "blocked": 1,
        "blocker_counts": {"controller_not_published": 1},
    }
    assert "passed" not in summarize_terminal_rows([blocked, admitted])


def test_metrics_reject_intermediate_or_unverified_rows():
    row = valid_row()
    row["disposition"] = "SOURCE_VALID"
    with pytest.raises(ContractError, match="terminal_disposition_invalid"):
        summarize_terminal_rows([row])
