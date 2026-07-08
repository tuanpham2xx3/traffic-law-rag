from traffic_eval.gates import rf9_graphiti_decision_gate as gate
from traffic_rag.runtime import graphiti_sidecar_experiment as rf9
from tests.rf9_test_support import seed_rf8_4_and_corpus


def test_rf9_decision_gate_materializes_experimental_pass(tmp_path, monkeypatch):
    seed_rf8_4_and_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--out-dir", "data/laws/eval/rf9/decision", "--ci"]) == 0
    report = rf9.load_json(tmp_path / "data/laws/eval/rf9/decision/report.json")
    assert report["decision"] == rf9.GRAPHITI_EXPERIMENTAL_PASS
    assert report["scope"]["production_default"] == "langgraph_scenario_candidate"
    assert report["scope"]["graphiti_promoted"] is False
    assert report["scope"]["graphiti_source_of_truth"] is False
