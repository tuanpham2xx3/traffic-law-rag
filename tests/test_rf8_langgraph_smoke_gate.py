import json

from traffic_eval.gates import rf8_langgraph_smoke_gate as gate


def test_rf8_langgraph_smoke_gate_passes(tmp_path):
    out_dir = tmp_path / "graph_runtime"
    assert gate.main(["--out-dir", str(out_dir), "--ci"]) == 0
    report = json.loads((out_dir / "graph_smoke_report.json").read_text(encoding="utf-8"))
    assert report["decision"] == gate.DECISION_PASS
    assert report["metrics"]["route_mismatch_count"] == 0
