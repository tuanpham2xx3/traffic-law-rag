import pytest

from tools.data.all33_semantic_closure import certify_semantic_closure


def _component(cid, unit_count=1):
    return {
        "component_id": cid,
        "families": [f"DOC::{cid}"],
        "instruments": ["DOC"],
        "candidate_units": unit_count,
        "disposition": "candidate",
        "reasons": [],
        "semantic_duplicate_closure_reviewed": False,
        "train_admitted": False,
    }


def _unit(uid, text):
    return {"unit_id": uid, "quote": text, "disposition": "eligible"}


def test_missing_review_for_suspicious_pair_fails_closed():
    components = [_component("A"), _component("B")]
    units = [_unit("u1", "same legal obligation for vehicle owner"),
             _unit("u2", "same legal obligation for the vehicle owner")]
    memberships = [{"unit_id": "u1", "component_id": "A"},
                   {"unit_id": "u2", "component_id": "B"}]

    with pytest.raises(ValueError, match="unreviewed_semantic_pair:A:B"):
        certify_semantic_closure(components, memberships, units, [])


def test_reviewed_duplicate_components_merge_and_remap_membership():
    components = [_component("A"), _component("B")]
    units = [_unit("u1", "same legal obligation for vehicle owner"),
             _unit("u2", "same legal obligation for the vehicle owner")]
    memberships = [{"unit_id": "u1", "component_id": "A"},
                   {"unit_id": "u2", "component_id": "B"}]
    reviews = [{"left_component_id": "A", "right_component_id": "B",
                "verdict": "duplicate", "reviewed": True}]

    revised, remapped, summary = certify_semantic_closure(components, memberships, units, reviews)

    assert len(revised) == 1
    assert revised[0]["candidate_units"] == 2
    assert revised[0]["semantic_duplicate_closure_reviewed"] is True
    assert len({row["component_id"] for row in remapped}) == 1
    assert summary["semantic_duplicate_closure_reviewed"] is True
    assert summary["reviewed_suspicious_pairs"] == 1
    assert summary["duplicate_pairs_merged"] == 1


def test_reviewed_distinct_components_stay_separate():
    components = [_component("A"), _component("B")]
    units = [_unit("u1", "same legal obligation for vehicle owner"),
             _unit("u2", "same legal obligation for the vehicle owner")]
    memberships = [{"unit_id": "u1", "component_id": "A"},
                   {"unit_id": "u2", "component_id": "B"}]
    reviews = [{"left_component_id": "A", "right_component_id": "B",
                "verdict": "distinct", "reviewed": True}]

    revised, remapped, summary = certify_semantic_closure(components, memberships, units, reviews)

    assert len(revised) == 2
    assert len({row["component_id"] for row in remapped}) == 2
    assert summary["duplicate_pairs_merged"] == 0

