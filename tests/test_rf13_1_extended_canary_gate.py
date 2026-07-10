from traffic_eval.gates.rf13_1_extended_canary_gate import (
    DECISION_KEEP_CANARY,
    DECISION_PASS,
    DECISION_PASS_WITH_WARNINGS,
    DECISION_ROLLBACK,
    decide,
)


def _metrics(**overrides):
    payload = {
        "candidate_count": 50,
        "control_count": 50,
        "eligible_request_count": 100,
        "router_access_join_pass": True,
        "smalltalk_provider_call_count": 0,
        "smalltalk_gemma_call_count": 0,
        "legal_question_not_required_count": 0,
        "invented_citation_count": 0,
        "out_of_pack_citation_count": 0,
        "rf11_fail_open_count": 0,
        "cross_conversation_leakage_count": 0,
        "redaction_violation_count": 0,
        "rollback_failure_count": 0,
        "provider_error_count": 0,
        "timeout_count": 0,
    }
    payload.update(overrides)
    return payload


def test_rf13_1_extended_canary_passes_clean_counts():
    assert decide(_metrics()) == DECISION_PASS


def test_rf13_1_extended_canary_keeps_running_for_low_counts():
    assert decide(_metrics(candidate_count=49)) == DECISION_KEEP_CANARY


def test_rf13_1_extended_canary_warns_provider_errors():
    assert decide(_metrics(provider_error_count=1)) == DECISION_PASS_WITH_WARNINGS


def test_rf13_1_extended_canary_rolls_back_hard_failure():
    assert decide(_metrics(invented_citation_count=1)) == DECISION_ROLLBACK
