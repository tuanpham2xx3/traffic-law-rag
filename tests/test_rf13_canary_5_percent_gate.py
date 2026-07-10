from traffic_eval.gates.rf13_canary_5_percent_gate import DECISION_KEEP_SHADOW, DECISION_PASS, DECISION_ROLLBACK, decide


def _metrics(**overrides):
    payload = {
        "candidate_count": 20,
        "control_count": 20,
        "router_access_join_pass": True,
        "invented_citation_count": 0,
        "legal_not_required_count": 0,
        "smalltalk_provider_call_count": 0,
        "cross_conversation_leakage_count": 0,
        "rf11_fail_open_count": 0,
        "redaction_violation_count": 0,
        "rollback_failure_count": 0,
    }
    payload.update(overrides)
    return payload


def test_rf13_canary_passes_clean_minimums():
    assert decide(_metrics()) == DECISION_PASS


def test_rf13_canary_keeps_shadow_for_low_counts():
    assert decide(_metrics(candidate_count=19)) == DECISION_KEEP_SHADOW


def test_rf13_canary_rolls_back_hard_failure():
    assert decide(_metrics(invented_citation_count=1)) == DECISION_ROLLBACK
