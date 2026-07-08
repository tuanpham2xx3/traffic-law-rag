from traffic_eval.gates import rf9_1_graphiti_baseline_freeze_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_baseline_freeze_gate_materializes_complete(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-complete"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/baseline_freeze/decision/report.json")
    architecture = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/baseline_freeze/architecture/current_architecture_state.json")
    full_suite = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/baseline_freeze/regression/full_suite_status.json")

    assert report["decision"] == bundle.STAGE_F_COMPLETE
    assert architecture["natural_scenario_route"] == "langgraph_scenario_candidate"
    assert architecture["graphiti_source_of_truth"] is False
    assert architecture["online_writes_enabled"] is False
    assert full_suite["full_suite_clean_claimed"] is False
