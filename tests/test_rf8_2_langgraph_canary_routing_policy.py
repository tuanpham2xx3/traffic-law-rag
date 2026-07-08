from traffic_rag.runtime import langgraph_controlled_canary as canary


def test_rf8_2_routing_allows_only_assigned_scenario_to_langgraph():
    assert canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == canary.LANGGRAPH_SCENARIO_CANDIDATE
    assert canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=False, config_valid=True, kill_switch_active=False)["served_route"] == "framework_scenario_candidate"


def test_rf8_2_routing_protects_exact_validity_and_fallbacks():
    assert canary.route_query(canary.QUERY_TYPE_EXACT, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_validity_location_locked_candidate"
    assert canary.route_query(canary.QUERY_TYPE_VALIDITY, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_validity_location_locked_candidate"
    assert canary.route_query(canary.QUERY_TYPE_AMBIGUOUS, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_safe_router"
    assert canary.route_query(canary.QUERY_TYPE_LOW_CONFIDENCE, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_safe_router"


def test_rf8_2_routing_kill_switch_and_invalid_config_return_framework():
    assert canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=True)["served_route"] == "framework_scenario_candidate"
    assert canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=True, config_valid=False, kill_switch_active=False)["served_route"] == "framework_scenario_candidate"
