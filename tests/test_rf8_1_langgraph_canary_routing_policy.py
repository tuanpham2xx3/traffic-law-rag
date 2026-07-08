from traffic_rag.runtime import langgraph_canary_package as package


def test_rf8_1_route_policy_keeps_exact_validity_out_of_langgraph():
    assert package.route_query(package.QUERY_TYPE_EXACT, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_validity_location_locked_candidate"
    assert package.route_query(package.QUERY_TYPE_VALIDITY, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_validity_location_locked_candidate"


def test_rf8_1_route_policy_fails_ambiguous_and_low_confidence_closed():
    assert package.route_query(package.QUERY_TYPE_AMBIGUOUS, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_safe_router"
    assert package.route_query(package.QUERY_TYPE_LOW_CONFIDENCE, assigned=True, config_valid=True, kill_switch_active=False)["served_route"] == "bm25_safe_router"


def test_rf8_1_route_policy_allows_scenario_only_when_assigned_and_valid():
    assigned = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=False)
    unassigned = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=False, config_valid=True, kill_switch_active=False)
    invalid = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=True, config_valid=False, kill_switch_active=False)

    assert assigned["served_route"] == package.LANGGRAPH_SCENARIO_CANDIDATE
    assert unassigned["served_route"] == "framework_scenario_candidate"
    assert invalid["served_route"] == "framework_scenario_candidate"
