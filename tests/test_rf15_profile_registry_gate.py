from traffic_eval.gates.rf15_profile_registry_gate import build_report


def test_rf15_profile_registry_gate_passes() -> None:
    report = build_report()
    assert report["decision"] == "rf15_profile_registry_pass"
    assert report["profile_count"] >= 10
