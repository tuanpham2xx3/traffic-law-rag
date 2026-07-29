from traffic_rag.runtime.rf15_rollout import (
    ELIGIBILITY_CONTRACT_BOUNDS,
    ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE,
    ELIGIBILITY_PROTECTED_BYPASS,
    ELIGIBILITY_PROVIDER_BUDGET,
)
from traffic_rag.runtime.rf15_rollout_integration import assess_rf15_query


def test_reviewed_multi_leaf_query_is_eligible_with_bounded_counts() -> None:
    assessment = assess_rf15_query(
        "Tôi đi xe máy chở 4 người và vượt đèn đỏ thì bị phạt sao?"
    )

    assert assessment.eligibility.candidate_eligible is True
    assert assessment.multi_plan_decision == "branch_cases"
    assert assessment.issue_count == 2
    assert assessment.answer_leaf_count == 2
    assert assessment.evidence_profile_count == 2


def test_unknown_legal_claim_uses_rf15_policy_terminal_without_answer_leaf() -> None:
    assessment = assess_rf15_query(
        "Người lái ô tô không cài dây an toàn bị xử phạt ra sao?"
    )

    assert assessment.eligibility.candidate_eligible is True
    assert assessment.scope_disposition == "unsupported_scope"
    assert assessment.answer_leaf_count == 0


def test_nonlegal_traffic_conversation_stays_outside_rf15() -> None:
    assessment = assess_rf15_query("Xe máy màu nào đẹp?")

    assert assessment.eligibility.candidate_eligible is False
    assert assessment.eligibility.rejection_reasons == (
        ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE,
        "planner_not_ready",
    )


def test_exact_citation_and_validity_queries_keep_protected_routes() -> None:
    exact = assess_rf15_query("Điều 7 khoản 7 điểm c Nghị định 168/2024 quy định gì?")
    validity = assess_rf15_query("Nghị định 168/2024 còn hiệu lực không?")

    assert exact.eligibility.candidate_eligible is False
    assert exact.eligibility.rejection_reasons[0] == ELIGIBILITY_PROTECTED_BYPASS
    assert validity.eligibility.candidate_eligible is False
    assert validity.eligibility.rejection_reasons[0] == ELIGIBILITY_PROTECTED_BYPASS


def test_contract_and_provider_budgets_fail_closed() -> None:
    bounded = assess_rf15_query(
        "Tôi đi xe máy chở 4 người và vượt đèn đỏ thì bị phạt sao?",
        max_candidate_leaves=1,
    )
    exhausted = assess_rf15_query(
        "Tôi đi xe máy vượt đèn đỏ thì bị phạt sao?",
        provider_budget_reserved=False,
    )

    assert ELIGIBILITY_CONTRACT_BOUNDS in bounded.eligibility.rejection_reasons
    assert ELIGIBILITY_PROVIDER_BUDGET in exhausted.eligibility.rejection_reasons


def test_safe_assessment_contains_no_query_text() -> None:
    query = "Tôi đi xe máy vượt đèn đỏ thì bị phạt sao?"
    rendered = str(assess_rf15_query(query).to_safe_dict())

    assert query not in rendered
    assert "vượt đèn đỏ" not in rendered
