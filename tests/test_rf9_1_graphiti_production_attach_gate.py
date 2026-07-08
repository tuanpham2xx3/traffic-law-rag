from traffic_eval.gates import rf9_1_graphiti_production_attach_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_production_attach_gate_materializes_attached(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-attached"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/production_attach/decision/report.json")
    after = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/production_attach/post_attach_config_snapshot.json")
    diff = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/production_attach/attach_config_diff.json")

    assert report["decision"] == bundle.STAGE_D_ATTACHED
    assert after["production_route"] == "langgraph_scenario_candidate"
    assert after["graphiti_sidecar_enabled_for_langgraph"] is True
    assert after["graphiti_sidecar_mode"] == "production_read_only_sidecar"
    assert after["graphiti_source_of_truth"] is False
    assert after["online_writes_enabled"] is False
    assert after["exact_validity_route"] == "bm25_validity_location_locked_candidate"
    assert after["safe_rollback_route"] == "bm25_safe_router"
    assert diff["forbidden_config_change_count"] == 0
