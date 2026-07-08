from traffic_eval.gates import rf9_graphiti_sidecar_smoke_gate as gate
from traffic_rag.runtime import graphiti_sidecar_experiment as rf9
from tests.rf9_test_support import seed_rf8_4_and_corpus


def test_rf9_smoke_gate_materializes_pass(tmp_path, monkeypatch):
    seed_rf8_4_and_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--out-dir", "data/laws/eval/rf9/smoke", "--ci"]) == 0
    report = rf9.load_json(tmp_path / "data/laws/eval/rf9/smoke/smoke_report.json")
    assert report["decision"] == "sidecar_smoke_pass"
    assert report["checks"]["exact_validity_bypass_pass"] is True
    assert report["checks"]["graphiti_unavailable_fallback_pass"] is True
