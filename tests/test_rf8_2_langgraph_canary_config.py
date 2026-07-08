from traffic_rag.runtime import langgraph_controlled_canary as canary


def test_rf8_2_config_default_off_and_execution_bounded():
    default = canary.default_config()
    execution = canary.execution_config()

    assert default["enabled"] is False
    assert canary.config_is_usable(default) is False
    assert execution["enabled"] is True
    assert execution["percent"] == 5
    assert canary.config_is_usable(execution) is True


def test_rf8_2_config_fail_closed_cases():
    config = canary.execution_config()

    assert canary.config_is_usable({**config, "percent": 6}) is False
    assert canary.config_is_usable({**config, "config_fingerprint": ""}) is False
    assert canary.config_is_usable({**config, "candidate_route": "unknown"}) is False
    assert canary.config_is_usable({**config, "control_route": "bm25_safe_router"}) is False
    assert canary.config_is_usable({**config, "graphiti_enabled": True}) is False
    assert canary.config_is_usable({**config, "kill_switch": True}) is False
