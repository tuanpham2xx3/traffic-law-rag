import json

from traffic_eval.gates import rf8_regression_gate as gate
from tests.rf8_test_helpers import write_rf7_1_report


def test_rf8_regression_gate_preserves_baseline(tmp_path):
    rf7_1 = write_rf7_1_report(tmp_path / "rf7_1_report.json")
    out_dir = tmp_path / "regression"
    assert gate.main(["--rf7-1-report", str(rf7_1), "--out-dir", str(out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "regression_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["checks"]["baseline_default_unchanged"] is True
