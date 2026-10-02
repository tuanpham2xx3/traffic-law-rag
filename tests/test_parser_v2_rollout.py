from traffic_rag.query_understanding.parser_v2.rollout import select_parser_for_request
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan
from traffic_rag.query_understanding.rf15_planner import extract_situation
from traffic_rag.query_understanding.situation_parser import parse_situation


def _select(query: str, **kwargs):
    return select_parser_for_request(
        query,
        request_id=kwargs.pop("request_id", "request-1"),
        mode=kwargs.pop("mode", "serve"),
        canary_percent=kwargs.pop("canary_percent", 0),
        legacy_parse=parse_situation(query),
        legacy_situation=extract_situation(query),
        **kwargs,
    )


def test_serve_selects_v2_for_lossless_simple_scenario() -> None:
    selected = _select("toi lai xe may vuot den do")

    assert selected.selected_parser == "v2"
    assert selected.event["decision"] == "parser_v2_selected"
    assert selected.parse_result.retrieval_queries


def test_range_is_preserved_and_can_select_v2() -> None:
    selected = _select("o to vuot toc do tren 20 den 35 km/h")

    assert selected.selected_parser == "v2"
    assert selected.event["decision"] == "parser_v2_selected"
    assert selected.situation.speed_excess_lower_kmh == 20
    assert selected.situation.speed_excess_upper_kmh == 35

    plan = build_legal_answer_plan(
        "o to vuot toc do tren 20 den 35 km/h",
        parse_result=selected.parse_result,
        situation=selected.situation,
    )
    assert plan.decision == "branch_cases"
    assert plan.cases[0].issues[0].evidence_profile_id == "speeding_car_over_20_to_35"
    assert "vuot toc do tren 20 den 35 km/h" in plan.cases[0].issues[0].retrieval_query


def test_denied_issue_stays_on_v2_and_is_not_forwarded_as_violation() -> None:
    selected = _select("toi khong vuot den do")

    assert selected.selected_parser == "v2"
    assert selected.parse_result.issues == ()
    assert selected.situation.violation_type is None


def test_shadow_runs_v2_but_keeps_v1() -> None:
    selected = _select("xe may vuot den do", mode="shadow")

    assert selected.selected_parser == "v1"
    assert selected.v2_result is not None
    assert selected.event["decision"] == "shadow_not_applied"


def test_parser_failure_never_escapes_or_leaks_query() -> None:
    query = "private query"

    def broken(_: str):
        raise RuntimeError("boom")

    selected = _select(query, parse_fn=broken)

    assert selected.selected_parser == "v1"
    assert selected.event["decision"] == "fallback_v1_parser_error"
    assert query not in repr(selected.event)


def test_canary_assignment_is_stable() -> None:
    first = _select("xe may vuot den do", mode="canary", canary_percent=50, request_id="stable")
    second = _select("xe may vuot den do", mode="canary", canary_percent=50, request_id="stable")

    assert first.selected_parser == second.selected_parser
    assert first.event["output"]["canary_assigned"] == second.event["output"]["canary_assigned"]
