"""Node contracts for the RF8 LangGraph-style experiment."""

from __future__ import annotations

from typing import Any

from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.framework_rollout import (
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
)


NODE_NAMES = (
    "classify_query",
    "route_query",
    "parse_situation",
    "decompose_issues",
    "retrieve_per_issue",
    "filter_issue_evidence",
    "validate_citations",
    "validate_validity",
    "answer_hygiene",
    "fallback",
    "finalize_answer",
)


def node_contracts() -> dict[str, Any]:
    return {
        "campaign": "RF8",
        "route": "langgraph_scenario_candidate",
        "nodes": [
            {"name": name, "input_schema": "redacted_graph_state", "output_schema": "redacted_graph_state"}
            for name in NODE_NAMES
        ],
        "raw_query_allowed_in_trace": False,
        "raw_source_text_allowed_in_trace": False,
    }


def route_policy() -> dict[str, Any]:
    return {
        "campaign": "RF8",
        "candidate_route": "langgraph_scenario_candidate",
        "experimental_only": True,
        "exact_citation_lookup": "bm25_validity_location_locked_candidate",
        "validity_lookup": "bm25_validity_location_locked_candidate",
        "ambiguous_citation_lookup": "bm25_safe_router",
        "low_confidence_scenario": "bm25_safe_router",
        "natural_scenario_lookup": "langgraph_scenario_candidate when experimental flag enabled",
        "default_route_unchanged": "framework_scenario_candidate",
        "rollback_route": "bm25_safe_router",
        "graphiti_enabled": False,
    }


def classify_query_type(query: str) -> tuple[str, str]:
    plan = build_scenario_route(query)
    if plan.decision == "scenario_decomposed":
        return QUERY_TYPE_SCENARIO, str(plan.decision)
    if plan.decision == "bypass_legal_location":
        normalized = query.casefold()
        if "hieu luc" in normalized or "validity" in normalized or "con hieu" in normalized:
            return QUERY_TYPE_VALIDITY, str(plan.decision)
        return QUERY_TYPE_EXACT, str(plan.decision)
    return QUERY_TYPE_AMBIGUOUS, str(plan.decision)
