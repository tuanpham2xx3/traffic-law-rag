from traffic_eval.gates.rf13_rollout_decision_gate import (
    DECISION_EXTENDED,
    DECISION_LIMITED,
    DECISION_ROLLBACK,
    decide,
)


def _inputs(**overrides):
    payload = {
        "inventory": "rf13_inventory_pass",
        "supabase_context": "rf13_supabase_context_ready",
        "flags_rollback": "rf13_flags_rollback_pass",
        "live_logging": "rf13_live_logging_ready",
        "shadow": "rf13_shadow_pass",
        "canary": "rf13_canary_5_percent_pass",
    }
    payload.update(overrides)
    return payload


def test_rf13_rollout_decision_limited_when_all_ready():
    decision, reasons = decide(_inputs(), {"redaction_violation_count": 0, "hard_safety_failure_count": 0})

    assert decision == DECISION_LIMITED
    assert reasons == ["all_rf13_gates_passed"]


def test_rf13_rollout_decision_extended_for_limited_context():
    decision, _ = decide(_inputs(supabase_context="rf13_supabase_context_ready_limited"))

    assert decision == DECISION_EXTENDED


def test_rf13_rollout_decision_rolls_back_on_hard_failure():
    decision, _ = decide(_inputs(), {"hard_safety_failure_count": 1})

    assert decision == DECISION_ROLLBACK
