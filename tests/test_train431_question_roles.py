from tools.eval.build_train431_question_roles import (
    NO_SINGLE_CHUNK_SUPPORTS_ALL,
    RAW,
    REPLACEMENT_SOURCE_SLOT,
    adjudicate_diagnostic_roles,
)
from tools.eval.freeze_train431_question_role_taxonomy import TAXONOMY


def test_validation_review_covers_exactly_70_slots():
    assert len(RAW) == 70
    assert len(set(RAW)) == 70
    assert len(REPLACEMENT_SOURCE_SLOT) == 8


def test_multi_passage_cases_are_all_two_fact_diagnostics():
    assert NO_SINGLE_CHUNK_SUPPORTS_ALL == {
        "v3-val-007", "v3-val-012", "v3-val-026",
        "v3-val-028", "v3-val-040", "v3-val-042",
    }
    assert all(len(RAW[qid][4].split(",")) >= 2 for qid in NO_SINGLE_CHUNK_SUPPORTS_ALL)


def test_taxonomy_axes_are_separate_and_include_unknown():
    assert "unknown" in TAXONOMY["topics"]
    assert "unknown" in TAXONOMY["difficulty"]
    assert "unknown" in TAXONOMY["legal_risk"]
    assert "multi_fact_completeness" in TAXONOMY["diagnostic_roles"]
    assert "locked_test_acceptance" in TAXONOMY["process_roles"]


def test_multi_fact_and_natural_language_labels_follow_operational_definitions():
    roles, changes = adjudicate_diagnostic_roles(["actor_vehicle_scope", "multi_fact_completeness"], 1, "scenario")
    assert roles == ["actor_vehicle_scope", "natural_language_robustness"]
    assert "removed_multi_fact_completeness_from_single_required_fact" in changes
    roles, changes = adjudicate_diagnostic_roles(["actor_vehicle_scope"], 2, "direct")
    assert roles == ["actor_vehicle_scope", "multi_fact_completeness"]
