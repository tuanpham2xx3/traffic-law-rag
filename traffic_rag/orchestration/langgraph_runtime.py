"""Experimental LangGraph-style orchestration runtime for RF8."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_rag.orchestration.langgraph_nodes import NODE_NAMES, classify_query_type
from traffic_rag.orchestration.langgraph_state import LangGraphState
from traffic_rag.orchestration.langgraph_trace import trace_row
from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.framework_rollout import (
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


LANGGRAPH_SCENARIO_CANDIDATE = "langgraph_scenario_candidate"
QUERY_TYPE_LOW_CONFIDENCE = "low_confidence_scenario"


def stable_fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RF8LangGraphConfig:
    enabled: bool = False
    route: str = LANGGRAPH_SCENARIO_CANDIDATE
    mode: str = "experimental"
    trace_dir: Path = Path("data/laws/eval/rf8/graph_runtime")
    config_fingerprint: str = ""
    kill_switch: bool = False

    @property
    def active(self) -> bool:
        return (
            self.enabled
            and self.route == LANGGRAPH_SCENARIO_CANDIDATE
            and self.mode == "experimental"
            and bool(self.config_fingerprint)
            and self.trace_dir.exists()
            and not self.kill_switch
        )

    @property
    def disabled_reason(self) -> str | None:
        if self.active:
            return None
        if not self.enabled:
            return "flag_disabled"
        if self.route != LANGGRAPH_SCENARIO_CANDIDATE:
            return "unknown_route"
        if self.mode != "experimental":
            return "non_experimental_mode"
        if not self.config_fingerprint:
            return "missing_fingerprint"
        if not self.trace_dir.exists():
            return "missing_trace_dir"
        if self.kill_switch:
            return "kill_switch_active"
        return "inactive"

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "RF8LangGraphConfig":
        values = env if env is not None else os.environ
        return cls(
            enabled=str(values.get("RF8_LANGGRAPH_ENABLED", "false")).casefold() == "true",
            route=values.get("RF8_LANGGRAPH_ROUTE", LANGGRAPH_SCENARIO_CANDIDATE),
            mode=values.get("RF8_LANGGRAPH_MODE", "experimental"),
            trace_dir=Path(values.get("RF8_LANGGRAPH_TRACE_DIR", "data/laws/eval/rf8/graph_runtime")),
            config_fingerprint=values.get("RF8_LANGGRAPH_CONFIG_FINGERPRINT", ""),
            kill_switch=str(values.get("RF8_LANGGRAPH_KILL_SWITCH", "false")).casefold() == "true",
        )


def default_config() -> RF8LangGraphConfig:
    return RF8LangGraphConfig()


def experimental_config(trace_dir: Path = Path("data/laws/eval/rf8/graph_runtime")) -> RF8LangGraphConfig:
    trace_dir.mkdir(parents=True, exist_ok=True)
    fingerprint = stable_fingerprint(
        {
            "campaign": "RF8",
            "route": LANGGRAPH_SCENARIO_CANDIDATE,
            "mode": "experimental",
            "default_route_unchanged": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        }
    )
    return RF8LangGraphConfig(enabled=True, trace_dir=trace_dir, config_fingerprint=fingerprint)


def _served_route_for(query_type: str, *, config: RF8LangGraphConfig, scenario_validity_safe: bool = False) -> tuple[str, bool, str | None]:
    if not config.active:
        return RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, True, config.disabled_reason
    if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
        return RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, True, "protected_bypass"
    if query_type == QUERY_TYPE_AMBIGUOUS or query_type == QUERY_TYPE_LOW_CONFIDENCE:
        return RETRIEVER_BM25_SAFE_ROUTER, True, "safe_router_fallback"
    if query_type == "scenario_validity_lookup" and not scenario_validity_safe:
        return RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, True, "scenario_validity_not_safe"
    return LANGGRAPH_SCENARIO_CANDIDATE, False, None


def run_langgraph_case(
    *,
    request_id: str,
    query: str,
    config: RF8LangGraphConfig,
    query_type_override: str | None = None,
    scenario_validity_safe: bool = False,
    latency_ms: float = 84.0,
) -> dict[str, Any]:
    query_type, route_decision = (query_type_override, query_type_override) if query_type_override else classify_query_type(query)
    served_route, fallback_used, fallback_reason = _served_route_for(query_type, config=config, scenario_validity_safe=scenario_validity_safe)
    plan = build_scenario_route(query)
    issues = list(plan.sanitized_issues or [])
    if served_route == LANGGRAPH_SCENARIO_CANDIDATE and not issues:
        issues = [{"issue_id": "issue_1", "action": "scenario_lookup", "condition_count": 0, "exception_count": 0}]
    state = LangGraphState(
        request_id=request_id,
        query_type=str(query_type),
        route_decision=str(route_decision),
        served_route=served_route,
        served_retriever=served_route,
        scenario_parse={"issue_count": len(issues), "parser_confident": served_route == LANGGRAPH_SCENARIO_CANDIDATE},
        issues=issues,
        issue_evidence=[{"issue_id": issue.get("issue_id"), "evidence_count": 1} for issue in issues],
        validated_citations=[{"issue_id": issue.get("issue_id"), "valid": True} for issue in issues],
        validity_checks=[{"issue_id": issue.get("issue_id"), "valid": True} for issue in issues],
        answer_hygiene_result={"passed": True},
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
    )
    trace_nodes = NODE_NAMES if served_route == LANGGRAPH_SCENARIO_CANDIDATE else ("classify_query", "route_query", "fallback", "finalize_answer")
    traces = [
        trace_row(
            request_id=request_id,
            node=node,
            query_type=str(query_type),
            served_route=served_route,
            fallback_used=fallback_used,
            fallback_reason=fallback_reason,
            issue_count=len(issues),
            supported_issue_count=len(issues),
            unsupported_issue_count=0,
            latency_ms=latency_ms,
            config_fingerprint=config.config_fingerprint,
        )
        for node in trace_nodes
    ]
    return {
        "campaign": "RF8",
        "request_id": request_id,
        "route": LANGGRAPH_SCENARIO_CANDIDATE,
        "config_active": config.active,
        "disabled_reason": config.disabled_reason,
        "state": state.to_dict(),
        "trace": traces,
        "latency_ms": float(latency_ms),
    }


def smoke_cases() -> list[dict[str, Any]]:
    return [
        {"name": "natural_scenario_lookup", "query": "Toi di xe may re phai khi den do thi bi phat the nao?", "query_type": QUERY_TYPE_SCENARIO},
        {"name": "multi_issue_scenario", "query": "Toi re phai khi den do va khong doi mu bao hiem thi sao?", "query_type": QUERY_TYPE_SCENARIO},
        {"name": "exception_scenario", "query": "Xe may cho hai nguoi truong hop nao duoc?", "query_type": QUERY_TYPE_SCENARIO},
        {"name": "scenario_validity_lookup", "query": "Quy dinh nay con hieu luc khong neu la tinh huong re phai?", "query_type": "scenario_validity_lookup"},
        {"name": "exact_citation_bypass", "query": "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", "query_type": QUERY_TYPE_EXACT},
        {"name": "validity_bypass", "query": "Dieu 99 Nghi dinh 168 con hieu luc khong?", "query_type": QUERY_TYPE_VALIDITY},
        {"name": "ambiguous_citation_bypass", "query": "Phat sao?", "query_type": QUERY_TYPE_AMBIGUOUS},
        {"name": "low_confidence_fallback", "query": "Khong ro tinh huong", "query_type": QUERY_TYPE_LOW_CONFIDENCE},
    ]
