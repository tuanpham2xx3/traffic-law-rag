from traffic_eval.gates.rf15_benchmark_decision_gate import build_report

def test_rf15_local_decision_never_promotes_all_traffic(tmp_path) -> None:
    report = build_report(tmp_path)
    assert report["decision"] == "rf15_local_planning_pass"
    assert report["rf11_all_traffic_enabled"] is False
    assert report["all_traffic_rollout"] is False
