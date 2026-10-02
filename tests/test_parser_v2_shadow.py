from traffic_rag.query_understanding.parser_v2.diff import build_shadow_event
from traffic_rag.query_understanding.rf15_schema import TrafficSituation


def test_shadow_event_is_redacted_and_never_claims_to_serve_v2() -> None:
    query = "Tôi lái xe máy vượt đèn đỏ"
    event = build_shadow_event(
        query,
        TrafficSituation(violation_type="red_light", vehicle_type="motorcycle"),
        requested_mode="shadow",
    )

    assert event["stage"] == "parser_v2_shadow"
    assert event["status"] == "passed"
    assert event["decision"] == "shadow_not_applied"
    assert event["output"]["query_sha256"]
    assert event["output"]["v2"]["intents"] == ["red_light"]
    assert query not in repr(event)


def test_unmigrated_canary_and_serve_fail_closed_to_v1() -> None:
    legacy = TrafficSituation(violation_type="red_light", vehicle_type="car")

    for mode in ("canary", "serve"):
        event = build_shadow_event("ô tô vượt đèn đỏ", legacy, requested_mode=mode)
        assert event["decision"] == "fallback_v1_unmigrated"
        assert "parser_v2_consumers_not_migrated" in event["reason_codes"]


def test_parser_v2_shadow_exception_is_caught_without_raw_query() -> None:
    query = "nội dung riêng tư"

    def broken_parser(_: str):
        raise RuntimeError("boom")

    event = build_shadow_event(
        query,
        TrafficSituation(),
        requested_mode="shadow",
        parse_fn=broken_parser,
    )

    assert event["status"] == "failed"
    assert event["decision"] == "fallback_v1_parser_error"
    assert event["output"]["error_type"] == "RuntimeError"
    assert query not in repr(event)
