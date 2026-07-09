from traffic_eval.gates.rf11_5_production_guard_decision_gate import (
    DECISION_BLOCKED,
    DECISION_ENABLE_ALL,
    DECISION_ENABLE_LEGAL_LOCATION,
    decide,
)


def test_rf11_5_enables_limited_scope_after_smoke_pass() -> None:
    decision, reasons = decide(
        {"decision": "rf11_3_runtime_integration_pass"},
        {"decision": "rf11_4_legal_enumeration_benchmark_pass", "metrics": {"case_count": 2, "citation_audit_pass_rate": 1.0}},
    )

    assert decision == DECISION_ENABLE_LEGAL_LOCATION
    assert reasons == ["rf11_passed_smoke_enable_limited_scope"]


def test_rf11_5_enables_all_only_after_scale_threshold() -> None:
    decision, _ = decide(
        {"decision": "rf11_3_runtime_integration_pass"},
        {"decision": "rf11_4_legal_enumeration_benchmark_pass", "metrics": {"case_count": 100, "citation_audit_pass_rate": 0.99}},
    )

    assert decision == DECISION_ENABLE_ALL


def test_rf11_5_blocks_when_prior_gate_missing() -> None:
    decision, reasons = decide(None, {"decision": "rf11_4_legal_enumeration_benchmark_pass", "metrics": {"case_count": 2}})

    assert decision == DECISION_BLOCKED
    assert "rf11_3_not_passed" in reasons
