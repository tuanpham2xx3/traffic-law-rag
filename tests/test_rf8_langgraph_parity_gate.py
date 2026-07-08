import json

from traffic_eval.gates import rf8_langgraph_parity_gate as gate


def test_rf8_langgraph_parity_gate_passes(tmp_path):
    out_dir = tmp_path / "parity_eval"
    assert gate.main(["--out-dir", str(out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "parity_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["metrics"]["safety_counter_total"] == 0
    assert report["metrics"]["exact_validity_regression_count"] == 0
