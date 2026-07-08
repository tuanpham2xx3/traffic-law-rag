from traffic_rag.runtime import langgraph_controlled_canary as canary


def test_rf8_2_live_capture_schema_join_and_redaction_pass():
    config = canary.execution_config()
    observations, routers, nodes = canary.build_live_rows(config)
    report = canary.validate_live_capture(observations, routers, nodes, config=config)

    assert report["checks"]["live_capture_schema_valid"] is True
    assert report["checks"]["router_access_join_pass"] is True
    assert report["checks"]["node_trace_join_pass"] is True
    assert report["metrics"]["trace_redaction_violation_count"] == 0


def test_rf8_2_live_capture_rejects_raw_query():
    config = canary.execution_config()
    observations, routers, nodes = canary.build_live_rows(config)
    observations[0]["raw_query"] = "secret"
    report = canary.validate_live_capture(observations, routers, nodes, config=config)

    assert report["checks"]["live_capture_schema_valid"] is False
    assert report["metrics"]["trace_redaction_violation_count"] == 1
