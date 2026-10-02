from traffic_rag.query_understanding.parser_v2 import parse_query
from traffic_rag.query_understanding.parser_v2.adapters import (
    to_scenario_parse_result,
    to_traffic_situation,
)


def test_traffic_situation_adapter_maps_all_representable_numeric_fields() -> None:
    adapted = to_traffic_situation(parse_query("Tôi lái ô tô chạy 70 km/h ở đường giới hạn 50 km/h"))

    assert adapted.situation.violation_type == "speeding"
    assert adapted.situation.vehicle_type == "car"
    assert adapted.situation.actual_speed_kmh == 70.0
    assert adapted.situation.speed_limit_kmh == 50.0
    assert adapted.situation.speed_excess_kmh == 20.0
    assert adapted.warnings == ()


def test_adapter_never_flattens_interval_or_multiple_issue_data_silently() -> None:
    interval = to_traffic_situation(parse_query("Ô tô vượt tốc độ trên 20 đến 35 km/h"))
    multiple = to_traffic_situation(parse_query("Xe máy vượt đèn đỏ và không đội mũ"))

    assert interval.situation.speed_excess_kmh is None
    assert interval.situation.speed_excess_lower_kmh == 20
    assert interval.situation.speed_excess_upper_kmh == 35
    assert interval.situation.speed_excess_lower_inclusive is False
    assert interval.situation.speed_excess_upper_inclusive is True
    assert "range_not_representable:speed_excess" not in interval.warnings
    assert "multiple_issues_not_representable" in multiple.warnings


def test_denied_assertion_is_not_adapted_as_a_committed_legacy_violation() -> None:
    adapted = to_traffic_situation(parse_query("Tôi không vượt đèn đỏ"))

    assert adapted.situation.violation_type is None
    assert "non_committed_assertion:denied" in adapted.warnings


def test_scenario_adapter_maps_query_type_context_and_declares_loss() -> None:
    result = parse_query("Theo Điều 6, xe máy vượt đèn đỏ trước năm 2025")
    adapted = to_scenario_parse_result(result)

    assert adapted.parse.query_type == "mixed"
    assert adapted.parse.vehicle_type == ("xe mô tô, xe gắn máy",)
    assert adapted.parse.actions == ("không chấp hành hiệu lệnh đèn tín hiệu giao thông",)
    assert adapted.parse.time_context == ("truoc nam 2025",)
    assert adapted.parse.needs_clarification is False
    assert adapted.parse.retrieval_queries
    assert not any(warning.startswith("retrieval_query_not_constructed") for warning in adapted.warnings)
    assert "legal_location_detail_not_representable" in adapted.warnings


def test_scenario_adapter_does_not_forward_non_committed_issue() -> None:
    adapted = to_scenario_parse_result(parse_query("Tôi không vượt đèn đỏ"))

    assert adapted.parse.issues == ()
    assert adapted.parse.retrieval_queries == ()
    assert "non_committed_assertion:denied" in adapted.warnings
