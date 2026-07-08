import json

from traffic_eval.gates import rf7_config_drift_gate as gate

from tests.rf7_test_helpers import rf7_fixture


def test_rf7_config_drift_compares_rf6_fingerprint(tmp_path):
    paths = rf7_fixture(tmp_path)
    out_dir = tmp_path / "out"
    assert gate.main([
        "--fingerprint", str(paths["config"]),
        "--rf6-post-config", str(paths["rf6_post_config"]),
        "--out-dir", str(out_dir),
        "--ci",
    ]) == 0
    report = json.loads((out_dir / "config_drift_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["metrics"]["rf6_post_promotion_fingerprint_match"] is True
