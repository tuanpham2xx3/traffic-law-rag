from traffic_eval.gates import rf9_1_graphiti_canary_package_gate as gate
from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE
from traffic_rag.runtime import graphiti_sidecar_bundle as bundle
from traffic_rag.runtime.retriever import ALLOWED_RETRIEVER_VARIANTS, config_from_env
from tests.rf9_1_test_support import seed_rf9


def test_rf9_1_canary_package_gate_materializes_ready(tmp_path, monkeypatch):
    seed_rf9(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert gate.main(["--materialize-bundle", "--ci", "--require-pass"]) == 0
    report = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/canary_package/decision/report.json")
    config = bundle.load_json(tmp_path / "data/laws/eval/rf9_1/canary_package/canary_config.json")

    assert report["decision"] == bundle.STAGE_A_READY
    assert config["graphiti_canary_enabled"] is False
    assert config["production_default_unchanged"] == "langgraph_scenario_candidate"
    assert config["exact_validity_route"] == "bm25_validity_location_locked_candidate"
    assert config["safe_rollback_route"] == "bm25_safe_router"


def test_rf9_1_graphiti_sidecar_route_is_not_production_retriever():
    assert GRAPHITI_SIDECAR_ROUTE not in ALLOWED_RETRIEVER_VARIANTS
    try:
        ProductionConfig(default_retriever=GRAPHITI_SIDECAR_ROUTE).validate()
    except ConfigError:
        pass
    else:
        raise AssertionError("Graphiti sidecar route must not be a production default retriever")
    try:
        config_from_env({"RETRIEVER_VARIANT": GRAPHITI_SIDECAR_ROUTE})
    except ValueError:
        pass
    else:
        raise AssertionError("Graphiti sidecar route must not be accepted from RETRIEVER_VARIANT")
