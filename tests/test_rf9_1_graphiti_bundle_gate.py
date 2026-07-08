from traffic_eval.gates import rf9_1_graphiti_bundle_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_bundle_gate_materializes_complete(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-complete"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/decision/report.json")

    assert report["decision"] == bundle.BUNDLE_COMPLETE
    assert report["scope"]["natural_scenario_route"] == "langgraph_scenario_candidate"
    assert report["scope"]["exact_validity_route"] == "bm25_validity_location_locked_candidate"
    assert report["scope"]["safe_rollback_route"] == "bm25_safe_router"
    assert report["scope"]["graphiti_source_of_truth"] is False
    assert report["scope"]["online_writes_enabled"] is False
