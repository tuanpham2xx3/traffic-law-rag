import json

from traffic_eval.gates import rf7_config_drift_gate
from traffic_eval.gates import rf7_issue_safety_gate
from traffic_eval.gates import rf7_latency_stability_gate
from traffic_eval.gates import rf7_monitoring_policy_gate
from traffic_eval.gates import rf7_post_promotion_decision_gate as decision_gate
from traffic_eval.gates import rf7_post_promotion_monitoring_gate
from traffic_eval.gates import rf7_rollback_probe_gate
from traffic_eval.gates import rf7_route_protection_gate

from tests.rf7_test_helpers import rf7_fixture


def test_rf7_decision_gate_declares_post_promotion_stable(tmp_path):
    paths = rf7_fixture(tmp_path)
    rf7 = paths["base"] / "rf7"
    assert rf7_monitoring_policy_gate.main(["--policy", str(paths["policy"]), "--out-dir", str(rf7 / "monitoring_config"), "--ci"]) == 0
    assert rf7_config_drift_gate.main([
        "--fingerprint", str(paths["config"]),
        "--rf6-post-config", str(paths["rf6_post_config"]),
        "--out-dir", str(rf7 / "monitoring_config"),
        "--ci",
    ]) == 0
    assert rf7_post_promotion_monitoring_gate.main([
        "--policy", str(paths["policy"]),
        "--fingerprint", str(paths["config"]),
        "--observation-log", str(paths["observation_log"]),
        "--router-access-log", str(paths["router_log"]),
        "--out-dir", str(rf7 / "live_monitoring"),
        "--ci",
    ]) == 0
    assert rf7_route_protection_gate.main(["--observation-log", str(paths["observation_log"]), "--out-dir", str(rf7 / "route_protection"), "--ci"]) == 0
    assert rf7_issue_safety_gate.main(["--observation-log", str(paths["observation_log"]), "--out-dir", str(rf7 / "live_monitoring"), "--ci"]) == 0
    assert rf7_latency_stability_gate.main(["--policy", str(paths["policy"]), "--observation-log", str(paths["observation_log"]), "--out-dir", str(rf7 / "live_monitoring"), "--ci"]) == 0
    assert rf7_rollback_probe_gate.main(["--rollback-report", str(paths["rollback"]), "--out-dir", str(rf7 / "rollback_probe"), "--ci"]) == 0
    assert decision_gate.main([
        "--rf6-freeze", str(paths["rf6_manifest"]),
        "--rf6-snapshot", str(paths["rf6_snapshot"]),
        "--policy-report", str(rf7 / "monitoring_config" / "monitoring_policy_report.json"),
        "--config-report", str(rf7 / "monitoring_config" / "config_drift_report.json"),
        "--monitoring-report", str(rf7 / "live_monitoring" / "monitoring_report.json"),
        "--route-report", str(rf7 / "route_protection" / "route_protection_report.json"),
        "--issue-report", str(rf7 / "live_monitoring" / "issue_safety_report.json"),
        "--stability-report", str(rf7 / "live_monitoring" / "stability_report.json"),
        "--rollback-report", str(rf7 / "rollback_probe" / "rollback_probe_gate_report.json"),
        "--out-dir", str(rf7 / "decision"),
        "--ci",
        "--require-stable",
    ]) == 0
    report = json.loads((rf7 / "decision" / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == decision_gate.DECISION_STABLE
    assert report["scope"]["exact_validity_route"] == "bm25_validity_location_locked_candidate"
