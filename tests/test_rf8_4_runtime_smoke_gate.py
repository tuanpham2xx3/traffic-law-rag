from traffic_rag.runtime import langgraph_production_adapter as adapter


def test_rf8_4_runtime_smoke_requires_real_route_matrix():
    config = adapter.config_snapshot(wired=True)
    observations, routers, nodes = adapter.smoke_rows(config)
    report = adapter.evaluate_smoke(observations, routers, nodes)

    assert report["decision"] == "runtime_smoke_pass"
    assert report["checks"]["natural_scenario_serves_langgraph"] is True
    assert report["checks"]["exact_citation_bypasses_langgraph"] is True
    assert report["checks"]["validity_bypasses_langgraph"] is True
    assert report["checks"]["emergency_rollback_safe_router"] is True
    assert report["checks"]["graphiti_not_enabled"] is True
