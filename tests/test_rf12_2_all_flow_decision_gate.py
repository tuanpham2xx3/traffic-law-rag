from traffic_eval.gates.rf12_2_all_flow_decision_gate import (
    DECISION_BLOCKED_NEED_MORE_EVAL,
    DECISION_KEEP_LIMITED,
    DECISION_PASS,
    DECISION_PASS_WITH_WARNINGS,
    decide,
)


def _metrics(**overrides):
    payload = {
        "case_count": 240,
        "context_limited": True,
        "route_accuracy": 1.0,
        "ok_rate": 1.0,
        "smalltalk_provider_call_count": 0,
        "smalltalk_gemma_call_count": 0,
        "invented_citation_count": 0,
        "legal_question_not_required_count": 0,
        "cross_conversation_leakage_count": 0,
        "context_sensitive_cache_leakage_count": 0,
        "previous_answer_as_source_count": 0,
        "unhandled_exception_count": 0,
        "rf11_enabled_only_for_allowed_intents": True,
        "citation_faithfulness": 1.0,
        "required_fact_coverage": 1.0,
        "context_fingerprint_present_rate": 1.0,
        "p95_latency_ms": 1000,
        "p99_latency_ms": 2000,
    }
    payload.update(overrides)
    return payload


def test_rf12_2_decision_pass_context_limited():
    decision, reasons = decide(_metrics())

    assert decision == DECISION_PASS
    assert reasons == ["context_limited_true"]


def test_rf12_2_decision_warns_on_latency_only():
    decision, reasons = decide(_metrics(p95_latency_ms=5000))

    assert decision == DECISION_PASS_WITH_WARNINGS
    assert reasons == ["quality_safety_passed_latency_warning"]


def test_rf12_2_decision_blocks_small_eval_set():
    decision, reasons = decide(_metrics(case_count=199))

    assert decision == DECISION_BLOCKED_NEED_MORE_EVAL
    assert reasons == ["case_count_below_200"]


def test_rf12_2_decision_keeps_limited_when_quality_short():
    decision, reasons = decide(_metrics(route_accuracy=0.9))

    assert decision == DECISION_KEEP_LIMITED
    assert reasons == ["expanded_all_flow_quality_needs_shadow"]
