import json

from traffic_eval.gates import rf8_4_adapter_preflight_gate as gate
from traffic_rag.runtime import langgraph_production_adapter as adapter


def _seed_rf8_3(tmp_path):
    files = [
        "data/laws/eval/rf8_3/decision/report.json",
        "data/laws/eval/rf8_3/baseline_freeze/architecture/current_architecture_state.json",
        "data/laws/eval/rf8_3/baseline_freeze/route_matrix/route_matrix.json",
        "data/laws/eval/rf8_3/baseline_freeze/rollback/rollback_playbook.json",
    ]
    for rel in files:
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"campaign": "RF8.3", "decision": "langgraph_rollout_bundle_complete"}), encoding="utf-8")
    doc = tmp_path / "docs/06-campaigns/traffic-rag-rf8-3-implementation-run-2026-07-08.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text("RF8.3 fixture\n", encoding="utf-8")


def test_rf8_4_preflight_passes_with_valid_rf8_3_freeze(tmp_path, monkeypatch):
    _seed_rf8_3(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert gate.main(["--materialize-adapter", "--ci", "--require-pass"]) == 0
    report = adapter.load_json(tmp_path / "data/laws/eval/rf8_4/preflight/decision/report.json")
    assert report["decision"] == "adapter_preflight_pass"
    assert report["checks"]["live_canary_not_used_as_rf8_4_evidence"] is True
