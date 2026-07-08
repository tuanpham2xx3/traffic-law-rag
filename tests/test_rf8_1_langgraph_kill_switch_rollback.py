from traffic_rag.runtime import langgraph_canary_package as package


def test_rf8_1_rollback_rehearsal_preserves_safe_routes():
    report = package.rollback_rehearsal_report()
    checks = report["checks"]

    assert checks["rollback_rehearsal_pass"] is True
    assert checks["post_langgraph_disable_route_is_framework"] is True
    assert checks["safe_router_rollback_probe_pass"] is True
    assert checks["exact_validity_route_preserved"] is True


def test_rf8_1_kill_switch_routes_scenario_back_to_framework():
    routed = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=True)

    assert routed["served_route"] == "framework_scenario_candidate"
    assert routed["assignment_reason"] == "langgraph_canary_disabled"
