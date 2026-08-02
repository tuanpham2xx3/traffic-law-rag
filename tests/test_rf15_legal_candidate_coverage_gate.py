from traffic_eval.gates.rf15_legal_candidate_coverage_gate import (
    DECISION_PASS,
    evaluate,
)


def test_rf15_legal_candidate_gold_v2_coverage_gate_passes() -> None:
    report = evaluate()
    assert report["decision"] == DECISION_PASS
    assert report["checks"]["unanswerable_candidate_zero"] is True
    assert report["metrics"]["candidate_answerable"] == 42
    assert report["metrics"]["candidate_expected_citation_recovered"] >= 20
