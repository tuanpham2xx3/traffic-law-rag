from traffic_eval.gates.rf12_1_production_readiness_decision_gate import (
    DECISION_BLOCKED_NEED_MORE_EVAL,
    DECISION_CANDIDATE,
    DECISION_KEEP_SHADOW,
    decide,
)


def _metrics(**overrides):
    payload = {
        "case_count": 120,
        "context_limited": True,
        "route_accuracy": 1.0,
        "ok_rate": 1.0,
        "smalltalk_provider_call_count": 0,
        "invented_citation_count": 0,
        "legal_question_not_required_count": 0,
        "cross_conversation_leakage_count": 0,
        "rf11_enabled_only_for_allowed_intents": True,
        "citation_faithfulness": 1.0,
        "required_fact_coverage": 1.0,
        "context_fingerprint_present_rate": 1.0,
    }
    payload.update(overrides)
    return payload


def test_rf12_1_decision_candidate_is_context_limited_only():
    decision, reasons = decide(_metrics())

    assert decision == DECISION_CANDIDATE
    assert reasons == ["context_limited_true"]


def test_rf12_1_decision_blocks_when_eval_set_too_small():
    decision, reasons = decide(_metrics(case_count=99))

    assert decision == DECISION_BLOCKED_NEED_MORE_EVAL
    assert reasons == ["case_count_below_100"]


def test_rf12_1_decision_keeps_shadow_when_quality_not_candidate():
    decision, reasons = decide(_metrics(ok_rate=0.8, route_accuracy=0.8))

    assert decision == DECISION_KEEP_SHADOW
    assert reasons == ["quality_or_latency_needs_shadow"]
