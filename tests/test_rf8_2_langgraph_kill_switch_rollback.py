from traffic_rag.runtime import langgraph_controlled_canary as canary


def test_rf8_2_rollback_rehearsal_event_chain_passes():
    report = canary.rollback_rehearsal_report(canary.execution_config())
    checks = report["checks"]

    assert checks["kill_switch_test_pass"] is True
    assert checks["rollback_rehearsal_pass"] is True
    assert checks["post_langgraph_disable_route_is_framework"] is True
    assert checks["safe_router_rollback_probe_pass"] is True
    assert checks["exact_validity_route_preserved"] is True
