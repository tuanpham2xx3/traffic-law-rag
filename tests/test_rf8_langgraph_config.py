from pathlib import Path

from traffic_rag.orchestration.langgraph_runtime import RF8LangGraphConfig, default_config, experimental_config


def test_rf8_langgraph_default_off():
    config = default_config()
    assert config.enabled is False
    assert config.active is False
    assert config.disabled_reason == "flag_disabled"


def test_rf8_langgraph_config_fail_closed(tmp_path):
    missing_trace = RF8LangGraphConfig(enabled=True, config_fingerprint="abc", trace_dir=tmp_path / "missing")
    assert missing_trace.active is False
    assert missing_trace.disabled_reason == "missing_trace_dir"
    wrong_route = RF8LangGraphConfig(enabled=True, route="unknown", config_fingerprint="abc", trace_dir=Path("."))
    assert wrong_route.active is False
    assert wrong_route.disabled_reason == "unknown_route"


def test_rf8_langgraph_kill_switch(tmp_path):
    config = experimental_config(tmp_path)
    killed = RF8LangGraphConfig(enabled=config.enabled, trace_dir=config.trace_dir, config_fingerprint=config.config_fingerprint, kill_switch=True)
    assert killed.active is False
    assert killed.disabled_reason == "kill_switch_active"
