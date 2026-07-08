from traffic_eval.gates import rf9_graphiti_parity_gate as gate
from traffic_rag.runtime import graphiti_sidecar_experiment as rf9
from tests.rf9_test_support import seed_rf8_4_and_corpus


def test_rf9_parity_gate_materializes_pass(tmp_path, monkeypatch):
    seed_rf8_4_and_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--out-dir", "data/laws/eval/rf9/parity_eval", "--control-route", "langgraph_scenario_candidate", "--candidate-route", "langgraph_graphiti_sidecar_candidate", "--ci"]) == 0
    report = rf9.load_json(tmp_path / "data/laws/eval/rf9/parity_eval/parity_report.json")
    assert report["decision"] == "graphiti_parity_pass"
    assert report["metrics"]["accepted_false_expansion_count"] == 0
