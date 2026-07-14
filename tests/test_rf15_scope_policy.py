from traffic_rag.query_understanding.rf15_scope_policy import classify_legal_scope


def test_unrecognized_legal_claim_is_fail_closed_before_generic_route() -> None:
    decision = classify_legal_scope(
        query="Nguoi lai xe hoi khong cai day an toan bi xu phat ra sao?",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "legal_likely_unknown"
    assert decision.disposition == "unsupported_scope"


def test_nonlegal_traffic_conversation_remains_eligible_for_generic_route() -> None:
    decision = classify_legal_scope(
        query="Xe may mau nao dep?", violation_type=None, issue_count=0, bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "non_legal"
    assert decision.disposition is None


def test_recognized_or_bypass_requests_are_not_reclassified_as_unknown() -> None:
    recognized = classify_legal_scope(
        query="toi vuot den do", violation_type="red_light", issue_count=1, bypass=False,
        plan_action="proceed_with_caveat",
    )
    bypass = classify_legal_scope(
        query="Dieu 7 Nghi dinh 168", violation_type=None, issue_count=0, bypass=True,
        plan_action="proceed_with_caveat",
    )
    assert recognized.classification == "reviewed_candidate"
    assert bypass.classification == "reviewed"


def test_recognized_action_without_issue_contract_is_not_generic_fallback() -> None:
    decision = classify_legal_scope(
        query="xe may dang kiem co can khong",
        violation_type="vehicle_law",
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "known_unreviewed"
    assert decision.disposition == "unsupported_scope"
