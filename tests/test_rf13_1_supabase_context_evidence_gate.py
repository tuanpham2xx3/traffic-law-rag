from traffic_eval.gates.rf13_1_supabase_context_evidence_gate import DECISION_BLOCKED, DECISION_READY, DECISION_READY_LIMITED, decide


def _checks(**overrides):
    payload = {
        "encrypted_write_pass": True,
        "reload_pass": True,
        "owner_scope_pass": True,
        "sequence_number_pass": True,
        "idempotency_pass": True,
        "soft_delete_no_leak_pass": True,
        "memory_invalidation_pass": True,
        "cross_user_leakage_count": 0,
        "cross_conversation_leakage_count": 0,
    }
    payload.update(overrides)
    return payload


def test_rf13_1_supabase_context_ready_when_production_like():
    assert decide(_checks(), production_like=True) == DECISION_READY


def test_rf13_1_supabase_context_limited_without_live_env():
    assert decide(_checks(), production_like=False) == DECISION_READY_LIMITED


def test_rf13_1_supabase_context_blocks_cross_conversation_leakage():
    assert decide(_checks(cross_conversation_leakage_count=1), production_like=True) == DECISION_BLOCKED
