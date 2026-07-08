import json

from traffic_eval.gates import rf7_monitoring_policy_gate as gate
from traffic_rag.runtime.framework_post_promotion_monitoring import monitoring_policy

from tests.rf7_test_helpers import write_json


def test_rf7_monitoring_policy_passes(tmp_path):
    policy = write_json(tmp_path / "monitoring_policy.json", monitoring_policy())
    out_dir = tmp_path / "out"
    assert gate.main(["--policy", str(policy), "--out-dir", str(out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "monitoring_policy_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["checks"]["query_type_diversity_thresholds_defined"] is True
