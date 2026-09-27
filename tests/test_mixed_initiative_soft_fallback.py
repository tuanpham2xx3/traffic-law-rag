from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan


def test_colloquial_query_is_not_hard_refused_or_forced_to_clarify() -> None:
    plan = build_legal_answer_plan("bốc đầu xe máy")

    assert plan.decision in {"direct", "branch_cases"}
    assert plan.decision not in {"clarify", "refuse"}
    assert plan.issues


def test_soft_fallback_preserves_original_query_for_safe_retrieval() -> None:
    query = "chở 5 người"
    plan = build_legal_answer_plan(query)

    if "soft_intent_fallback" in plan.reason_codes:
        assert plan.issues[0].retrieval_query == query
