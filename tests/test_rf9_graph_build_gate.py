from traffic_eval.gates import rf9_graph_build_gate as gate
from traffic_rag.runtime import graphiti_sidecar_experiment as rf9
from tests.rf9_test_support import seed_rf8_4_and_corpus


def test_rf9_graph_build_gate_materializes_pass(tmp_path, monkeypatch):
    seed_rf8_4_and_corpus(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--out-dir", "data/laws/eval/rf9/graph_build", "--ci"]) == 0
    report = rf9.load_json(tmp_path / "data/laws/eval/rf9/graph_build/graph_build_report.json")
    assert report["decision"] == "graph_build_pass"
    assert report["checks"]["raw_text_stored_count_zero"] is True
