"""Production dispatcher adapter for langgraph_scenario_candidate."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


QUERY_TYPE_SCENARIO = "natural_scenario_lookup"
QUERY_TYPE_EXACT_VALIDITY = "exact_or_validity_lookup"
QUERY_TYPE_FALLBACK = "safe_fallback"


@dataclass(frozen=True)
class LangGraphDispatchDecision:
    selected_retriever_variant: str
    query_type: str
    route: str
    rationale_code: str
    graphiti_enabled: bool = False
    rollback_retriever_variant: str = RETRIEVER_BM25_SAFE_ROUTER
    previous_default: str = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    exact_validity_route: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def dispatch_langgraph_default(query: str, *, adapter_failure: bool = False, emergency_rollback: bool = False) -> LangGraphDispatchDecision:
    if emergency_rollback:
        return LangGraphDispatchDecision(
            selected_retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
            query_type=QUERY_TYPE_FALLBACK,
            route="emergency_rollback",
            rationale_code="emergency_safe_router",
        )
    if adapter_failure:
        return LangGraphDispatchDecision(
            selected_retriever_variant=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            query_type=QUERY_TYPE_SCENARIO,
            route="adapter_failure_primary_rollback",
            rationale_code="primary_rollback_to_framework",
        )
    plan = build_scenario_route(query)
    if plan.decision == "scenario_decomposed":
        return LangGraphDispatchDecision(
            selected_retriever_variant=RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            query_type=QUERY_TYPE_SCENARIO,
            route="eligible_natural_scenario_langgraph",
            rationale_code="scenario_decomposed",
        )
    if plan.decision == "bypass_legal_location":
        return LangGraphDispatchDecision(
            selected_retriever_variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            query_type=QUERY_TYPE_EXACT_VALIDITY,
            route="exact_validity_bypass",
            rationale_code="protected_location_lock",
        )
    return LangGraphDispatchDecision(
        selected_retriever_variant=RETRIEVER_BM25_SAFE_ROUTER,
        query_type=QUERY_TYPE_FALLBACK,
        route="safe_router_fallback",
        rationale_code="low_confidence_or_ambiguous",
    )
