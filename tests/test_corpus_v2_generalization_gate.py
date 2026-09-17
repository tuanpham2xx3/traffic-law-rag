from traffic_eval.gates.corpus_v2_generalization_gate import decision


def _metrics(value: float = 0.9):
    return {
        "required_fact_recall": value,
        "citation_recall": value,
        "citation_precision": value,
        "refusal_accuracy": value,
        "forbidden_claim_rate": 0.0,
        "internal_term_leak_rate": 0.0,
    }


def test_generalization_gate_rejects_candidate_regression():
    outcome, checks = decision(_metrics(0.9), _metrics(0.8), p95_ms=100.0)

    assert outcome == "fail"
    assert checks["required_fact_not_worse"] is False


def test_generalization_gate_accepts_non_regression_with_bounded_latency():
    outcome, checks = decision(_metrics(0.9), _metrics(0.91), p95_ms=499.0)

    assert outcome == "pass"
    assert all(checks.values())
