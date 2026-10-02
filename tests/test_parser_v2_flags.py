from traffic_rag.query_understanding.rf15_flags import RF15Flags


def test_parser_v2_is_off_by_default(monkeypatch) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_PARSER_V2_MODE", raising=False)
    monkeypatch.delenv("TRAFFIC_RAG_PARSER_V2_KILL_SWITCH", raising=False)

    flags = RF15Flags.from_env()

    assert flags.parser_v2_mode == "off"
    assert flags.parser_v2_enabled is False


def test_parser_v2_invalid_mode_fails_closed(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "unexpected")

    flags = RF15Flags.from_env()

    assert flags.parser_v2_mode == "off"
    assert flags.parser_v2_enabled is False


def test_parser_v2_shadow_is_enabled_without_serving_configuration(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "shadow")

    flags = RF15Flags.from_env()

    assert flags.parser_v2_mode == "shadow"
    assert flags.parser_v2_enabled is True


def test_parser_v2_kill_switch_overrides_serve(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "serve")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_KILL_SWITCH", "true")

    flags = RF15Flags.from_env()

    assert flags.parser_v2_mode == "serve"
    assert flags.parser_v2_enabled is False


def test_parser_v2_canary_percent_accepts_rollout_stages(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_MODE", "canary")
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "25")

    assert RF15Flags.from_env().parser_v2_canary_percent == 25.0


def test_parser_v2_invalid_canary_percent_fails_closed(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "101")
    assert RF15Flags.from_env().parser_v2_canary_percent == 0.0

    monkeypatch.setenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "not-a-number")
    assert RF15Flags.from_env().parser_v2_canary_percent == 0.0
