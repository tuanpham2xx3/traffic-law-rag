from traffic_eval.gates.rf15_legal_candidate_coverage_gate import (
    DECISION_PASS,
    evaluate,
)


def test_rf15_legal_candidate_gold_v2_coverage_gate_passes() -> None:
    report = evaluate()
    assert report["decision"] == DECISION_PASS
    assert report["checks"]["unanswerable_candidates_are_reviewed_negative_probes"] is True
    assert report["metrics"]["candidate_unanswerable_ids"] == [
        "gqv2_rag_unanswerable_foreign_license_conversion",
        "gqv2_rag_unanswerable_vehicle_insurance",
        "gqv2_slot_056",
        "gqv2_slot_057",
    ]
    assert report["metrics"]["candidate_answerable"] == 67
    assert report["metrics"]["candidate_expected_citation_recovered"] >= 20
