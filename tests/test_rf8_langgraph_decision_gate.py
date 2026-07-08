import json

from traffic_eval.gates import rf8_langgraph_decision_gate as gate
from tests.rf8_test_helpers import run_rf8_gates


def test_rf8_langgraph_decision_gate_experimental_pass(tmp_path):
    paths = run_rf8_gates(tmp_path / "rf8")
    out_dir = tmp_path / "decision"
    assert gate.main([
        "--rf7-1-freeze", str(paths["freeze"]),
        "--rf7-1-snapshot", str(paths["snapshot"]),
        "--node-contracts", str(paths["node_contracts"]),
        "--route-policy", str(paths["route_policy"]),
        "--smoke-report", str(paths["smoke"]),
        "--trace-redaction-report", str(paths["trace"]),
        "--parity-report", str(paths["parity"]),
        "--regression-report", str(paths["regression"]),
        "--out-dir", str(out_dir),
        "--ci",
        "--require-pass",
    ]) == 0
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["scope"]["current_natural_scenario_default"] == "framework_scenario_candidate"
