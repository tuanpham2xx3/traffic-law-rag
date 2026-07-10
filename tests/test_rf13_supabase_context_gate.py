from traffic_eval.gates.rf13_supabase_context_gate import DECISION_BLOCKED, DECISION_READY, DECISION_READY_LIMITED, decide


def _checks(**overrides):
    payload = {
        "encrypted_write_pass": True,
        "reload_pass": True,
        "owner_scope_pass": True,
        "sequence_number_pass": True,
        "idempotency_pass": True,
        "cross_conversation_leakage": 0,
        "cross_user_leakage": 0,
    }
    payload.update(overrides)
    return payload


def test_rf13_supabase_context_ready_limited_without_live_env():
    assert decide(_checks(), production_like=False) == DECISION_READY_LIMITED


def test_rf13_supabase_context_ready_with_live_env():
    assert decide(_checks(), production_like=True) == DECISION_READY


def test_rf13_supabase_context_blocks_leakage():
    assert decide(_checks(cross_user_leakage=1), production_like=True) == DECISION_BLOCKED
