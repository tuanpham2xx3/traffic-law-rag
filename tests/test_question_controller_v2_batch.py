import hashlib
import json

import pytest

from tools.data.question_controller_v2_batch import build_lifecycle_batch


def _parent_rows(count=100):
    return [{"id": f"q-{index:03d}", "revision": "parent-r1"} for index in range(count)]


def _pilot_row(parent):
    question_id = parent["id"]
    return {
        "id": question_id,
        "parent_question_sha256": hashlib.sha256(
            json.dumps(parent, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")).encode("utf-8")).hexdigest(),
        "fact_revision_sha256": "b" * 64,
        "source_valid": True,
        "gate_valid": True,
        "gate_results": {
            "source": True, "unit": True, "labels": True, "pair384": True,
            "split_witness": True, "protected_scope": True,
            "controller_admission": False,
        },
        "train_admitted": False,
        "disposition": "BLOCKED",
        "blockers": ["awaiting_controller_publication"],
        "candidates": [{"label": "positive", "chunk_id": "doc::c1"}],
    }


def test_batch_creates_100_pinned_lifecycle_rows_and_admits_only_gate_valid_pilot():
    parents = _parent_rows()
    pilot = [_pilot_row(parents[0]), _pilot_row(parents[1])]
    result = build_lifecycle_batch(parents, pilot)

    assert len(result["lifecycle_rows"]) == 100
    assert len({row["id"] for row in result["lifecycle_rows"]}) == 100
    assert [row["id"] for row in result["gate_valid_rows"]] == ["q-000", "q-001"]
    assert result["train_rows"] == []
    assert all(row["disposition"] == "BLOCKED" for row in result["lifecycle_rows"][2:])
    assert all(row["blockers"] == ["not_revalidated_in_current_controller_revision"]
               for row in result["lifecycle_rows"][2:])
    assert all(len(row["parent_question_sha256"]) == 64 for row in result["lifecycle_rows"])
    assert result["summary"]["question_count"] == 100
    assert result["summary"]["train_admitted"] == 0
    assert result["summary"]["gate_valid"] == 2
    assert result["summary"]["blocked"] == 100


@pytest.mark.parametrize("parents,pilot", [
    (_parent_rows(99), []),
    (_parent_rows() + [_parent_rows()[0]], []),
    (_parent_rows(), [_pilot_row({"id": "missing-id"})]),
])
def test_batch_rejects_wrong_parent_count_duplicates_or_unpinned_pilot(parents, pilot):
    with pytest.raises(ValueError):
        build_lifecycle_batch(parents, pilot)


def test_batch_rejects_pilot_without_all_quality_gates():
    parents = _parent_rows()
    pilot = _pilot_row(parents[0])
    pilot["gate_results"]["labels"] = False
    pilot["gate_valid"] = False
    with pytest.raises(ValueError, match="pilot_row_not_gate_valid"):
        build_lifecycle_batch(parents, [pilot])


def test_batch_pins_requested_controller_revision_on_every_row():
    result = build_lifecycle_batch(_parent_rows(), [], revision="merged100-r2")
    assert {row["controller_revision"] for row in result["lifecycle_rows"]} == {"merged100-r2"}


def test_batch_preserves_explicitly_reviewed_blocked_rows_with_real_gate_failure():
    parents = _parent_rows()
    blocked = _pilot_row(parents[0])
    blocked["gate_results"]["unit"] = False
    blocked["gate_valid"] = False
    blocked["assessment_status"] = "source_reviewed_blocked"
    blocked["blockers"] = ["bounded_unit_mapping_not_certified"]

    result = build_lifecycle_batch(parents, [], revision="merged100-r3",
                                   blocked_review_rows=[blocked])
    first = result["lifecycle_rows"][0]
    assert first["assessment_status"] == "source_reviewed_blocked"
    assert first["gate_results"]["unit"] is False
    assert first["blockers"] == ["bounded_unit_mapping_not_certified"]
    assert first["train_admitted"] is False
    assert result["summary"]["reviewed_blocked_count"] == 1


def test_batch_rejects_reviewed_blocked_row_without_specific_blocker():
    parents = _parent_rows()
    blocked = _pilot_row(parents[0])
    blocked["gate_results"]["unit"] = False
    blocked["gate_valid"] = False
    blocked["assessment_status"] = "source_reviewed_blocked"
    blocked["blockers"] = []

    with pytest.raises(ValueError, match="blocked_review_row_invalid"):
        build_lifecycle_batch(parents, [], blocked_review_rows=[blocked])
