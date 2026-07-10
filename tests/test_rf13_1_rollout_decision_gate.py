from traffic_eval.gates.rf13_1_rollout_decision_gate import (
    DECISION_CONTINUE,
    DECISION_LIMITED,
    DECISION_ROLLBACK,
    decide,
)


def _inputs(**overrides):
    payload = {
        "inventory": "rf13_1_inventory_pass_with_warnings",
        "supabase_context": "rf13_1_supabase_context_ready_limited",
        "extended_canary": "rf13_1_extended_canary_pass",
        "redaction": "rf13_1_redaction_pass",
        "rollback": "rf13_1_rollback_rehearsal_pass",
    }
    payload.update(overrides)
    return payload


def _metrics(**overrides):
    payload = {
        "candidate_count": 60,
        "control_count": 180,
        "redaction_violation_count": 0,
        "rollback_failure_count": 0,
        "cross_conversation_leakage_count": 0,
        "invented_citation_count": 0,
        "legal_not_required_count": 0,
        "smalltalk_provider_call_count": 0,
        "rf11_fail_open_count": 0,
        "gemma_legal_answer_count": 0,
        "supabase_context_limited_accepted": True,
    }
    payload.update(overrides)
    return payload


def test_rf13_1_rollout_decision_allows_limited_scope_with_caveat():
    decision, reasons = decide(_inputs(), _metrics())

    assert decision == DECISION_LIMITED
    assert reasons == ["limited_scope_rollout_only_with_context_limited_caveat"]


def test_rf13_1_rollout_decision_continues_if_limited_supabase_not_accepted():
    decision, _ = decide(_inputs(), _metrics(supabase_context_limited_accepted=False))

    assert decision == DECISION_CONTINUE


def test_rf13_1_rollout_decision_rolls_back_on_hard_failure_when_rollback_works():
    decision, _ = decide(_inputs(), _metrics(invented_citation_count=1))

    assert decision == DECISION_ROLLBACK
