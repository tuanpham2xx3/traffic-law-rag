"""Scenario candidate routing contract."""

from __future__ import annotations

from traffic_corpus.chunking.bm25 import parse_legal_location

from traffic_rag.query_understanding.scenario_schema import (
    CONFIDENCE_LOW,
    ScenarioParseResult,
    ScenarioRoutePlan,
)
from traffic_rag.query_understanding.situation_parser import parse_situation
from traffic_rag.query_understanding.rf15_flags import RF15Flags
from traffic_rag.query_understanding.rf15_planner import plan_situation
from traffic_rag.query_understanding.rf15_schema import TrafficSituation


VARIANT_SAFE_ROUTER = "bm25_safe_router"
VARIANT_LOCATION_LOCKED = "bm25_validity_location_locked_candidate"


def _sanitized_issues(parse_result) -> tuple[dict, ...]:
    issues = []
    for issue in parse_result.issues:
        issues.append(
            {
                "issue_id": issue.issue_id,
                "actor": list(issue.actor),
                "action": issue.action,
                "vehicle_type": list(issue.vehicle_type),
                "condition_count": len(issue.conditions),
                "exception_count": len(issue.exceptions),
            }
        )
    return tuple(issues)


def build_scenario_route(
    query: str,
    *,
    query_date: str | None = None,
    rf15_flags: RF15Flags | None = None,
    parse_result: ScenarioParseResult | None = None,
    situation: TrafficSituation | None = None,
) -> ScenarioRoutePlan:
    location = parse_legal_location(query)
    if location.get("detected") and (
        bool(location.get("ambiguous")) or bool(location.get("validity_query")) or int(location.get("level") or 0) >= 2
    ):
        return ScenarioRoutePlan(
            decision="bypass_legal_location",
            reason=str(location.get("reason") or "legal_location_detected"),
            retrieval_queries=(query,),
            delegated_variant=VARIANT_LOCATION_LOCKED,
        )

    flags = rf15_flags or RF15Flags.from_env()
    if flags.enabled and not flags.kill_switch:
        # A supplied parse is already the completed parse-only/full-parse
        # contract for this request.  Do not invoke the parser again here.
        if parse_result is None:
            parse_situation(query, query_date=query_date, decompose=False)
        rf15 = plan_situation(
            query,
            max_scenarios=flags.max_scenarios,
            situation_override=situation,
        )
        if rf15.action == "ask_clarification":
            return ScenarioRoutePlan("rf15_ask_clarification", ",".join(rf15.reason_codes), retrieval_queries=(), delegated_variant=VARIANT_SAFE_ROUTER)
        if rf15.action == "branch_scenarios":
            return ScenarioRoutePlan("rf15_branch_scenarios", ",".join(rf15.reason_codes), retrieval_queries=tuple(s.retrieval_query for s in rf15.scenarios), delegated_variant=VARIANT_SAFE_ROUTER)

    parse_result = parse_result or parse_situation(query, query_date=query_date)
    if parse_result.confidence == CONFIDENCE_LOW or parse_result.needs_clarification:
        return ScenarioRoutePlan(
            decision="fallback_safe_router",
            reason="low_confidence_or_needs_clarification",
            parse=parse_result,
            retrieval_queries=(query,),
            delegated_variant=VARIANT_SAFE_ROUTER,
            sanitized_issues=_sanitized_issues(parse_result),
        )

    return ScenarioRoutePlan(
        decision="scenario_decomposed",
        reason="parser_confident",
        parse=parse_result,
        retrieval_queries=parse_result.retrieval_queries or (query,),
        delegated_variant=VARIANT_SAFE_ROUTER,
        sanitized_issues=_sanitized_issues(parse_result),
    )
