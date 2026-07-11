from traffic_eval.gates.rf15_mi_shared_axis_gate import build_report

def test_rf15_multi_issue_contract_gate_passes() -> None:
    report=build_report()
    assert report["decision"] == "rf15_mi_contract_pass"
    assert report["case_count"] >= 30
