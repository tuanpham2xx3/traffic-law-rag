from traffic_eval.gates import rf9_1_graphiti_post_attach_monitoring_gate as gate
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_post_attach_monitoring_gate_materializes_stable(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-stable"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/post_attach/decision/report.json")

    assert report["decision"] == bundle.STAGE_E_STABLE
    assert report["metrics"]["observation_rows"] == 100
    assert report["metrics"]["exact_validity_route_checks"] == 10
    assert report["metrics"]["graphiti_unavailable_fallback_checks"] == 5
    assert report["metrics"]["raw_query_persisted_count"] == 0
    assert report["metrics"]["raw_chunk_persisted_count"] == 0
