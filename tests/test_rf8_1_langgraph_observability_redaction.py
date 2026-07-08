from traffic_rag.runtime import langgraph_canary_package as package


def test_rf8_1_observability_redaction_schemas_pass():
    observation = package.observation_schema()
    router = package.router_access_schema()
    node = package.node_trace_schema()

    report = package.trace_redaction_report(observation, router, node, {"passed": True, "failures": []})

    assert report["decision"] == "trace_redaction_pass"
    assert report["metrics"]["trace_redaction_violation_count"] == 0
    assert report["checks"]["observation_schema_valid"] is True
    assert report["checks"]["router_access_schema_valid"] is True
    assert report["checks"]["node_trace_schema_valid"] is True


def test_rf8_1_observability_blocks_disallowed_schema_fields():
    observation = package.observation_schema()
    router = package.router_access_schema()
    node = package.node_trace_schema()
    observation["allowed_fields"].append("raw_query")

    report = package.trace_redaction_report(observation, router, node, {"passed": True, "failures": []})

    assert report["decision"] == "trace_redaction_blocked"
    assert report["metrics"]["trace_redaction_violation_count"] >= 1
    assert report["checks"]["no_raw_query_in_trace"] is False
