from traffic_eval.gates.rf15_disposition_coverage_gate import build_report


def test_rf15_disposition_coverage_gate_passes() -> None:
    report = build_report()
    assert report["decision"] == "rf15_disposition_coverage_pass"
    assert report["case_count"] >= 5
    assert report["disposition_counts"]["answer"] >= 1
    assert report["disposition_counts"]["clarify"] >= 1
    assert report["disposition_counts"]["unsupported_scope"] >= 1
