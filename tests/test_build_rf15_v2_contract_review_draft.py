from tools.build_rf15_v2_contract_review_draft import build_rows


def _row(*, outcome: str, intent: str | None, vehicle: str | None) -> dict:
    return {
        "id": "case-1", "category": "signal", "expected_outcome": outcome,
        "expected_policy_reason": "reviewed", "expected_source_verdict": "passed",
        "source_basis": {"chunk_ids": ["ND-168-2024::dieu_7::khoan_7::diem_c::0164"]},
        "expected_leaf_rules": [{"intent": intent, "vehicle_type": vehicle, "expected_disposition": "applicable"}],
    }


def test_review_draft_never_mints_reviewer_or_review_ref() -> None:
    draft, unresolved = build_rows([_row(outcome="answer", intent="traffic_light_violation", vehicle="motorcycle")])
    assert not unresolved
    assert draft[0]["legal_review"] == {"reviewer": None, "review_ref": None, "decision": None, "notes": None}
    assert draft[0]["proposed_contract"]["evidence_contract"]["profile_ids"] == ["traffic_light_motorcycle"]
    assert draft[0]["proposed_contract"]["route_contract"]["expected_route"] == "single_leaf_focused"
    assert draft[0]["proposed_contract"]["evidence_contract"]["validity_required"] is False
    assert draft[0]["fixture_snapshot"]["category"] == "signal"


def test_answer_without_reviewed_profile_is_unresolved_not_runnable_draft() -> None:
    draft, unresolved = build_rows([_row(outcome="answer", intent="vehicle_inspection", vehicle="car")])
    assert not draft
    assert unresolved[0]["reason"] == "answer_or_partial_without_reviewed_profile"


def test_root_policy_is_citation_free_and_marks_validity_requirement() -> None:
    row = _row(outcome="clarify", intent=None, vehicle=None)
    row["expected_policy_reason"] = "validity_metadata_required"
    draft, unresolved = build_rows([row])
    assert not unresolved
    contract = draft[0]["proposed_contract"]
    assert contract["mode"] == "root_policy"
    assert contract["route_contract"]["expected_route"] == "ask_clarification"
    assert contract["evidence_contract"] == {
        "profile_ids": [], "citation_ids": [], "validity_required": True,
    }
