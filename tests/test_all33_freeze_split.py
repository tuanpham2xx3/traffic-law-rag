import pytest

from tools.data.all33_freeze_split import freeze_split


def _component(cid, family, *, disposition="candidate", instrument="DOC", units=1):
    return {
        "component_id": cid,
        "families": [family],
        "instruments": [instrument],
        "candidate_units": units,
        "disposition": disposition,
    }


def test_baseline_train_family_is_forced_to_train_and_quarantine_stays_closed():
    components = [
        _component("train", "DOC::dieu_1"),
        _component("closed", "DOC::dieu_2", disposition="quarantined"),
    ]
    baseline = [{"family": "DOC::dieu_1", "role": "train", "location_status": "exact_chunk_family"}]

    split, _, audit = freeze_split(
        components,
        old_decisions=[],
        baseline_metadata=baseline,
        protected_instruments=set(),
        semantic_closure_reviewed=True,
        baseline_lineage_verified=True,
    )

    by_id = {row["component_id"]: row for row in split}
    assert by_id["train"]["split"] == "train"
    assert by_id["closed"]["split"] == "quarantine"
    assert audit["passed"] is True
    assert audit["split_frozen_for_authoring"] is True


def test_unlocated_baseline_train_instrument_forces_all_its_candidates_to_train():
    components = [
        _component("a", "DOC::dieu_1"),
        _component("b", "DOC::dieu_2"),
    ]
    baseline = [{"family": "DOC::unlocated_baseline_chunk", "role": "train",
                 "location_status": "unlocated_chunk_requires_instrument_level_train_protection"}]

    split, _, _ = freeze_split(
        components,
        old_decisions=[],
        baseline_metadata=baseline,
        protected_instruments=set(),
        semantic_closure_reviewed=True,
        baseline_lineage_verified=True,
    )

    assert {row["split"] for row in split} == {"train"}


def test_protected_instrument_cannot_enter_train_even_if_component_was_candidate():
    components = [_component("locked", "LOCKED::dieu_1", instrument="LOCKED")]
    split, _, audit = freeze_split(
        components,
        old_decisions=[],
        baseline_metadata=[],
        protected_instruments={"LOCKED"},
        semantic_closure_reviewed=True,
        baseline_lineage_verified=True,
    )
    assert split[0]["split"] == "quarantine"
    assert audit["protected_train_leaks"] == []


def test_split_refuses_to_freeze_without_semantic_closure_or_lineage():
    components = [_component("a", "DOC::dieu_1")]
    with pytest.raises(ValueError, match="semantic_component_closure_not_certified"):
        freeze_split(components, [], [], set(), False, True)
    with pytest.raises(ValueError, match="baseline_lineage_not_verified"):
        freeze_split(components, [], [], set(), True, False)

