import pytest

from tools.data.all33_question_allocation import allocate_reviewed_train_slots


def _unit(uid, component, instrument="DOC", priority="A", reviewed=True):
    return {
        "unit_id": uid,
        "instrument_id": instrument,
        "source_id": instrument,
        "source_sha256": f"hash-{instrument}",
        "family": f"{instrument}::{component}",
        "topic": "topic",
        "priority": priority,
        "disposition": "eligible",
        "semantic_reviewed": reviewed,
    }


def _membership(uid, component):
    return {"unit_id": uid, "component_id": component}


def _split(component, split="train"):
    return {"component_id": component, "split": split, "status": "frozen"}


def test_allocates_one_authorized_slot_per_train_component_before_paraphrases():
    units = [_unit("u1", "c1"), _unit("u2", "c1"), _unit("u3", "c2")]
    memberships = [_membership("u1", "c1"), _membership("u2", "c1"), _membership("u3", "c2")]
    split = [_split("c1"), _split("c2")]

    slots, targets, blockers = allocate_reviewed_train_slots(units, memberships, split)

    assert len(slots) == 2
    assert {row["component_id"] for row in slots} == {"c1", "c2"}
    assert all(row["status"] == "authorized" and row["authoring_authorized"] is True for row in slots)
    assert targets["passed"] is True
    assert targets["train_component_coverage"] == 1.0
    assert blockers == []


def test_validation_and_quarantine_components_receive_no_slot():
    units = [_unit("u1", "c1"), _unit("u2", "c2"), _unit("u3", "c3")]
    memberships = [_membership("u1", "c1"), _membership("u2", "c2"), _membership("u3", "c3")]
    split = [_split("c1"), _split("c2", "validation"), _split("c3", "quarantine")]

    slots, _, _ = allocate_reviewed_train_slots(units, memberships, split)

    assert [row["component_id"] for row in slots] == ["c1"]


def test_unreviewed_train_component_fails_closed_instead_of_receiving_slot():
    units = [_unit("u1", "c1", reviewed=False)]
    memberships = [_membership("u1", "c1")]
    split = [_split("c1")]

    with pytest.raises(ValueError, match="train_component_has_no_reviewed_eligible_unit:c1"):
        allocate_reviewed_train_slots(units, memberships, split)

