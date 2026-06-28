from traffic_eval.gates.phase9_promotion_decision import decide_promotion


def _feedback(**overrides):
    data = {
        "accepted_or_minor_rate": 1.0,
        "unsafe_or_wrong_count": 0,
        "out_of_scope_wrongly_answered_count": 0,
        "citation_issue_rate": 0.0,
        "trace_redaction_issue_count": 0,
        "source_verification_issue_count": 0,
        "cache_issue_count": 0,
    }
    data.update(overrides)
    return data


def _runtime(**overrides):
    data = {
        "p95_latency_ms": 120.0,
        "runtime_error_count": 0,
        "trace_count": 3,
        "run_count": 3,
        "trace_redaction_scan_ok": True,
        "rollback_available": True,
    }
    data.update(overrides)
    return data


def test_promotion_decision_passes_when_owner_and_router_are_approved():
    decision, checks = decide_promotion(
        feedback_metrics=_feedback(),
        runtime_metrics=_runtime(),
        owner_approved=True,
        router_promoted=True,
    )

    assert decision == "phase9_ready_for_runtime_promotion"
    assert all(checks.values())


def test_promotion_blocks_on_unsafe_answer_or_trace_leak():
    decision, checks = decide_promotion(
        feedback_metrics=_feedback(unsafe_or_wrong_count=1),
        runtime_metrics=_runtime(trace_redaction_scan_ok=False),
        owner_approved=True,
        router_promoted=True,
    )

    assert decision == "phase9_blocked_fix_required"
    assert checks["unsafe_or_wrong_zero"] is False
    assert checks["trace_redaction_scan_ok"] is False


def test_promotion_keeps_shadow_when_quality_or_latency_is_short():
    decision, checks = decide_promotion(
        feedback_metrics=_feedback(accepted_or_minor_rate=0.5),
        runtime_metrics=_runtime(p95_latency_ms=9000.0),
        owner_approved=True,
        router_promoted=True,
    )

    assert decision == "phase9_keep_shadow_mode"
    assert checks["accepted_or_minor_rate_ok"] is False
    assert checks["p95_latency_ok"] is False


def test_router_not_promoted_when_gate_passes_without_router_benefit():
    decision, checks = decide_promotion(
        feedback_metrics=_feedback(),
        runtime_metrics=_runtime(),
        owner_approved=True,
        router_promoted=False,
    )

    assert decision == "phase9_router_not_promoted"
    assert all(checks.values())
