"""Experimental RF9 Graphiti sidecar runtime policy."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

from traffic_rag.graphiti_sidecar.expander import expansion_hints
from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE, GraphitiSidecarConfig
from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


@dataclass(frozen=True)
class GraphitiSidecarDecision:
    selected_route: str
    query_type: str
    graphiti_enabled: bool
    graphiti_read_only: bool
    fallback_used: bool
    fallback_reason: str | None
    graph_node_hits: int = 0
    graph_edge_hits: int = 0
    expansion_count: int = 0
    expansion_rejected_count: int = 0
    source_of_truth: str = "legal_corpus_chunks_and_validity_metadata"
    graphiti_source_of_truth: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def route_graphiti_sidecar(
    query: str,
    *,
    config: GraphitiSidecarConfig,
    graph: Mapping[str, Any] | None = None,
    graphiti_unavailable: bool = False,
    unsafe_expansion: bool = False,
    severe_failure: bool = False,
) -> GraphitiSidecarDecision:
    if severe_failure:
        return GraphitiSidecarDecision(RETRIEVER_BM25_SAFE_ROUTER, "safe_fallback", False, True, True, "severe_failure")
    plan = build_scenario_route(query)
    if plan.decision == "bypass_legal_location":
        return GraphitiSidecarDecision(RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "exact_or_validity_lookup", False, True, True, "exact_validity_bypass")
    if plan.decision != "scenario_decomposed":
        return GraphitiSidecarDecision(RETRIEVER_BM25_SAFE_ROUTER, "safe_fallback", False, True, True, "low_confidence_or_ambiguous")
    if graphiti_unavailable or unsafe_expansion or not config.enabled or config.mode != "experimental_sidecar" or config.kill_switch:
        reason = "graphiti_unavailable" if graphiti_unavailable else "unsafe_expansion" if unsafe_expansion else "graphiti_disabled_or_invalid"
        return GraphitiSidecarDecision(RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "natural_scenario_lookup", False, True, True, reason)
    hints = expansion_hints(query, graph or {})
    return GraphitiSidecarDecision(
        GRAPHITI_SIDECAR_ROUTE,
        "natural_scenario_lookup",
        True,
        True,
        False,
        None,
        graph_node_hits=int(hints.get("graph_node_hits") or 0),
        graph_edge_hits=int(hints.get("graph_edge_hits") or 0),
        expansion_count=len(hints.get("accepted_expansions") or []),
        expansion_rejected_count=len(hints.get("rejected_expansions") or []),
    )


def redacted_trace_row(request_id: str, decision: GraphitiSidecarDecision, *, config_fingerprint: str) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "campaign": "RF9",
        "route": decision.selected_route,
        "query_type": decision.query_type,
        "graphiti_enabled": decision.graphiti_enabled,
        "graphiti_read_only": decision.graphiti_read_only,
        "graph_node_hits": decision.graph_node_hits,
        "graph_edge_hits": decision.graph_edge_hits,
        "expansion_count": decision.expansion_count,
        "expansion_rejected_count": decision.expansion_rejected_count,
        "fallback_used": decision.fallback_used,
        "fallback_reason": decision.fallback_reason,
        "latency_ms": 100,
        "config_fingerprint": config_fingerprint,
    }
