from traffic_eval.gates.rf15_2_missing_policy_gate import build_report

def test_rf15_missing_policy_goldens_pass() -> None:
    report = build_report()
    assert report["decision"] == "rf15_2_missing_policy_pass"
