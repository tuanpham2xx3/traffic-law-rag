from traffic_rag.runtime import langgraph_canary_package as package


def test_rf8_1_langgraph_canary_default_off():
    config = package.canary_config()

    assert config["enabled"] is False
    assert config["percent"] == 0
    assert package.config_is_usable(config) is False
    assert config["baseline_default_route"] == "framework_scenario_candidate"


def test_rf8_1_langgraph_canary_config_fail_closed():
    base = package.canary_config()
    enabled = {**base, "enabled": True, "percent": 5, "mode": "staging"}
    enabled["config_fingerprint"] = package.fingerprint_payload(enabled)

    assert package.config_is_usable(enabled) is True
    assert package.config_is_usable({**enabled, "percent": 6}) is False
    assert package.config_is_usable({**enabled, "route": "unknown"}) is False
    assert package.config_is_usable({**enabled, "graphiti_enabled": True}) is False


def test_rf8_1_langgraph_canary_kill_switch_disables_assignment():
    base = package.canary_config()
    killed = {**base, "enabled": True, "percent": 5, "mode": "staging", "kill_switch": True}

    assert package.config_is_usable(killed) is False
