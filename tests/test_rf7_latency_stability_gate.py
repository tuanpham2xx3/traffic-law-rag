import json

from traffic_eval.gates import rf7_latency_stability_gate as gate

from tests.rf7_test_helpers import rf7_fixture


def test_rf7_latency_stability_passes_with_sample_minimum(tmp_path):
    paths = rf7_fixture(tmp_path)
    out_dir = tmp_path / "out"
    assert gate.main(["--policy", str(paths["policy"]), "--observation-log", str(paths["observation_log"]), "--out-dir", str(out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "stability_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["checks"]["latency_sample_minimum_pass"] is True
