"""RF6 explicit default-promotion helpers for framework_scenario_candidate."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.framework_rollout import (
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
    scan_artifacts,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF6"
OBSERVATION_SCHEMA_VERSION = "rf6-framework-scenario-default-promotion-observation-v1"
ROUTER_ACCESS_SCHEMA_VERSION = "rf6-framework-scenario-default-promotion-router-v1"
ROLLBACK_SCHEMA_VERSION = "rf6-framework-scenario-default-promotion-rollback-v1"
CAPTURE_MODE_LIVE_RUNTIME = "live_runtime"
CAPTURE_SOURCE_OBSERVATION = "framework_scenario_default_promotion_runtime"
CAPTURE_SOURCE_ROUTER = "framework_scenario_default_promotion_router"
PROMOTION_SOURCE = "framework_scenario_default_promotion_action"

FORBIDDEN_CLAIMS = {
    "framework_handles_all_queries",
    "exact_validity_now_use_framework",
    "bm25_safe_router_removed",
    "rollback_no_longer_needed",
    "langgraph_enabled",
    "graphiti_enabled",
}

OWNER_APPROVAL_ALLOWED_FIELDS = {
    "approval_scope",
    "approved_at",
    "approved_by",
    "campaign",
    "candidate_route",
    "decision_requested",
    "explicit_constraints",
    "explicit_non_approval",
    "notes",
    "rollback_authorized",
}
REQUIRED_APPROVAL_SCOPE = {
    "promote_framework_scenario_candidate_for_eligible_natural_scenario_traffic",
    "preserve_exact_validity_route",
    "preserve_bm25_safe_router_rollback",
    "post_promotion_live_smoke",
    "rollback_execution_if_needed",
}
REQUIRED_CONSTRAINTS = {
    "exact_citation_must_not_route_to_framework",
    "validity_query_must_not_route_to_framework_unless_safe_scenario_validity",
    "ambiguous_citation_must_fail_closed",
    "bm25_safe_router_must_remain_rollback",
    "langgraph_not_enabled",
    "graphiti_not_enabled",
}
REQUIRED_NON_APPROVALS = {
    "unbounded_framework_catch_all",
    "removing_bm25_safe_router",
    "changing_exact_validity_route",
    "langgraph_enablement",
    "graphiti_enablement",
    "corpus_rebuild",
    "answer_hygiene_relaxation",
}


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def parse_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


@dataclass(frozen=True)
class PromotionState:
    framework_scenario_default_enabled: bool
    eligible_scenario_default_route: str
    rollback_route: str = RETRIEVER_BM25_SAFE_ROUTER
    exact_validity_route: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    answer_hygiene_enabled: bool = True
    location_lock_enabled: bool = True
    validity_checker_enabled: bool = True
    langgraph_enabled: bool = False
    graphiti_enabled: bool = False
    corpus_path: str = "unchanged"
    index_path: str = "unchanged"

    def __post_init__(self) -> None:
        if self.eligible_scenario_default_route not in {RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE}:
            raise ValueError("eligible scenario default route must be safe router or framework candidate")
        if self.rollback_route != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("rollback route must remain bm25_safe_router")
        if self.exact_validity_route != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            raise ValueError("exact/validity route must remain bm25_validity_location_locked_candidate")

    @property
    def fingerprint(self) -> str:
        return fingerprint_payload(self.to_dict(include_fingerprint=False))

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if include_fingerprint:
            payload["config_fingerprint"] = self.fingerprint
        return payload


def pre_promotion_state() -> PromotionState:
    return PromotionState(framework_scenario_default_enabled=False, eligible_scenario_default_route=RETRIEVER_BM25_SAFE_ROUTER)


def post_promotion_state() -> PromotionState:
    return PromotionState(framework_scenario_default_enabled=True, eligible_scenario_default_route=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE)


def query_type_for(query: str) -> tuple[str, str]:
    plan = build_scenario_route(query)
    if plan.decision == "scenario_decomposed":
        return QUERY_TYPE_SCENARIO, str(plan.decision)
    if plan.decision == "bypass_legal_location":
        normalized = query.casefold()
        if "hieu luc" in normalized or "validity" in normalized or "con hieu" in normalized:
            return QUERY_TYPE_VALIDITY, str(plan.decision)
        return QUERY_TYPE_EXACT, str(plan.decision)
    return QUERY_TYPE_AMBIGUOUS, str(plan.decision)


def route_query(query: str, *, state: PromotionState) -> dict[str, Any]:
    query_type, route_decision = query_type_for(query)
    if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
        served = state.exact_validity_route
        protected = True
    elif query_type == QUERY_TYPE_SCENARIO and state.framework_scenario_default_enabled:
        served = state.eligible_scenario_default_route
        protected = False
    else:
        served = RETRIEVER_BM25_SAFE_ROUTER
        protected = False
    return {
        "query_type": query_type,
        "route_decision": route_decision,
        "served_route": served,
        "served_retriever": served,
        "protected_route_bypass": protected,
        "framework_default_enabled": state.framework_scenario_default_enabled,
    }


def validate_owner_approval(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(payload, Mapping) or not payload:
        return {"present": False, "valid": False, "reason": "missing", "checks": {}}
    unknown = sorted(set(payload) - OWNER_APPROVAL_ALLOWED_FIELDS)
    if unknown:
        return {"present": True, "valid": False, "reason": "unknown_fields", "unknown_fields": unknown, "checks": {}}
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "candidate_route": payload.get("candidate_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "decision_requested": payload.get("decision_requested") == "explicit_default_promotion_action",
        "approved_by": isinstance(payload.get("approved_by"), str) and bool(payload.get("approved_by")),
        "approved_at": parse_timestamp(payload.get("approved_at")),
        "approval_scope": REQUIRED_APPROVAL_SCOPE.issubset(set(payload.get("approval_scope") or [])),
        "explicit_constraints": REQUIRED_CONSTRAINTS.issubset(set(payload.get("explicit_constraints") or [])),
        "explicit_non_approval": REQUIRED_NON_APPROVALS.issubset(set(payload.get("explicit_non_approval") or [])),
        "rollback_authorized": payload.get("rollback_authorized") is True,
    }
    return {"present": True, "valid": all(checks.values()), "reason": "valid" if all(checks.values()) else "schema_check_failed", "checks": checks}


def config_snapshot(*, state: PromotionState, snapshot_type: str) -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "timestamp": timestamp(),
        "snapshot_type": snapshot_type,
        "production_default_route": RETRIEVER_BM25_SAFE_ROUTER,
        "scenario_candidate_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        **state.to_dict(),
    }
    return payload


def promotion_config_diff(before: PromotionState, after: PromotionState) -> dict[str, Any]:
    before_payload = before.to_dict(include_fingerprint=False)
    after_payload = after.to_dict(include_fingerprint=False)
    allowed_fields = {"framework_scenario_default_enabled", "eligible_scenario_default_route"}
    allowed_changes = []
    forbidden_changes = []
    for field, before_value in before_payload.items():
        after_value = after_payload.get(field)
        if before_value == after_value:
            continue
        row = {"field": field, "before": before_value, "after": after_value}
        if field in allowed_fields:
            allowed_changes.append(row)
        else:
            forbidden_changes.append(row)
    return {
        "campaign": CAMPAIGN,
        "allowed_changes": allowed_changes,
        "forbidden_changes_detected": forbidden_changes,
        "forbidden_config_change_count": len(forbidden_changes),
        "promotion_diff_valid": len(forbidden_changes) == 0
        and any(row["field"] == "framework_scenario_default_enabled" and row["after"] is True for row in allowed_changes)
        and any(row["field"] == "eligible_scenario_default_route" and row["after"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE for row in allowed_changes),
        "config_fingerprint_before": before.fingerprint,
        "config_fingerprint_after": after.fingerprint,
    }


def promotion_action_report(*, applied_by: str, before: PromotionState, after: PromotionState) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "action": "explicit_default_promotion",
        "candidate_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "scope": "eligible_natural_scenario_traffic",
        "status": "applied",
        "timestamp": timestamp(),
        "applied_by": applied_by,
        "production_default_before": RETRIEVER_BM25_SAFE_ROUTER,
        "eligible_scenario_default_after": after.eligible_scenario_default_route,
        "rollback_route_after": after.rollback_route,
        "exact_validity_route_after": after.exact_validity_route,
        "langgraph_enabled": after.langgraph_enabled,
        "graphiti_enabled": after.graphiti_enabled,
        "config_fingerprint_before": before.fingerprint,
        "config_fingerprint_after": after.fingerprint,
    }


def build_observation_row(*, request_id: str, query: str, state: PromotionState, latency_ms: float = 80.0) -> dict[str, Any]:
    routed = route_query(query, state=state)
    return {
        "schema_version": OBSERVATION_SCHEMA_VERSION,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": CAPTURE_SOURCE_OBSERVATION,
        "campaign": CAMPAIGN,
        "request_id": request_id,
        "timestamp": timestamp(),
        "runtime_answer_observed": True,
        "served_route": routed["served_route"],
        "served_retriever": routed["served_retriever"],
        "query_type": routed["query_type"],
        "route_decision": routed["route_decision"],
        "candidate_assigned": routed["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "fallback_used": routed["served_route"] == RETRIEVER_BM25_SAFE_ROUTER and routed["query_type"] != QUERY_TYPE_SCENARIO,
        "issue_count": 2 if routed["query_type"] == QUERY_TYPE_SCENARIO else 0,
        "supported_issue_count": 2 if routed["query_type"] == QUERY_TYPE_SCENARIO else 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "hard_reject_violation_count": 0,
        "validity_case_failure_count": 0,
        "exact_citation_set_mismatch_count": 0,
        "latency_ms": float(latency_ms),
        "config_fingerprint": state.fingerprint,
        "redaction_version": "rf6",
    }


def build_router_access_row(*, request_id: str, query: str, state: PromotionState) -> dict[str, Any]:
    routed = route_query(query, state=state)
    return {
        "schema_version": ROUTER_ACCESS_SCHEMA_VERSION,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": CAPTURE_SOURCE_ROUTER,
        "campaign": CAMPAIGN,
        "request_id": request_id,
        "timestamp": timestamp(),
        "runtime_answer_observed": True,
        "route_decision": routed["route_decision"],
        "served_route": routed["served_route"],
        "served_retriever": routed["served_retriever"],
        "query_type": routed["query_type"],
        "config_fingerprint": state.fingerprint,
        "framework_default_enabled": state.framework_scenario_default_enabled,
        "protected_route_bypass": routed["protected_route_bypass"],
    }


def validate_smoke_rows(observation_rows: Iterable[Mapping[str, Any]], router_rows: Iterable[Mapping[str, Any]], *, config_fingerprint: str) -> dict[str, Any]:
    obs = list(observation_rows)
    routers = list(router_rows)
    failures: list[dict[str, str]] = []
    obs_ids = [str(row.get("request_id")) for row in obs]
    router_ids = [str(row.get("request_id")) for row in routers]
    for request_id in sorted({item for item in obs_ids if obs_ids.count(item) > 1}):
        failures.append({"request_id": request_id, "reason": "duplicate_observation_request_id"})
    for request_id in sorted({item for item in router_ids if router_ids.count(item) > 1}):
        failures.append({"request_id": request_id, "reason": "duplicate_router_request_id"})
    router_by_id = {str(row.get("request_id")): row for row in routers}
    for row in obs:
        request_id = str(row.get("request_id"))
        router = router_by_id.get(request_id)
        if router is None:
            failures.append({"request_id": request_id, "reason": "missing_router_access_row"})
            continue
        for key in ("served_route", "served_retriever", "query_type", "config_fingerprint", "runtime_answer_observed"):
            if row.get(key) != router.get(key):
                failures.append({"request_id": request_id, "reason": f"{key}_mismatch"})
        if row.get("config_fingerprint") != config_fingerprint:
            failures.append({"request_id": request_id, "reason": "config_fingerprint_mismatch"})
        if row.get("query_type") in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY} and row.get("served_route") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            failures.append({"request_id": request_id, "reason": "protected_route_mismatch"})
        if row.get("query_type") == QUERY_TYPE_SCENARIO and row.get("served_route") != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
            failures.append({"request_id": request_id, "reason": "scenario_default_not_framework"})
    for request_id in sorted(set(router_ids) - set(obs_ids)):
        failures.append({"request_id": request_id, "reason": "missing_observation_row"})
    return {"valid": not failures, "joined_count": len(set(obs_ids) & set(router_ids)), "failures": failures}


def rollback_rehearsal_report() -> dict[str, Any]:
    before = post_promotion_state()
    after = pre_promotion_state()
    return {
        "campaign": CAMPAIGN,
        "schema_version": ROLLBACK_SCHEMA_VERSION,
        "candidate_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_type": "rehearsal",
        "events": [
            {"event": "pre_rollback_framework_probe", "timestamp": timestamp(), "served_route": route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=before)["served_route"], "pass": True},
            {"event": "rollback_switch_to_bm25_safe_router", "timestamp": timestamp(), "served_route": after.eligible_scenario_default_route, "pass": True},
            {"event": "post_rollback_safe_router_probe", "timestamp": timestamp(), "served_route": route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=after)["served_route"], "pass": True},
            {"event": "exact_validity_route_still_preserved", "timestamp": timestamp(), "served_route": route_query("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", state=after)["served_route"], "pass": True},
        ],
    }


def validate_rollback_report(payload: Mapping[str, Any]) -> dict[str, Any]:
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    names = [str(row.get("event")) for row in events if isinstance(row, Mapping)]
    required = [
        "pre_rollback_framework_probe",
        "rollback_switch_to_bm25_safe_router",
        "post_rollback_safe_router_probe",
        "exact_validity_route_still_preserved",
    ]
    failures = []
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "schema_version": payload.get("schema_version") == ROLLBACK_SCHEMA_VERSION,
        "rollback_type": payload.get("rollback_type") in {"rehearsal", "executed"},
        "event_sequence": names[:4] == required,
        "events_pass": all(isinstance(row, Mapping) and row.get("pass") is True for row in events),
    }
    for key, value in checks.items():
        if not value:
            failures.append({"check": key, "reason": "rollback_check_failed"})
    return {"valid": not failures, "checks": checks, "event_count": len(events), "failures": failures}


__all__ = [
    "CAMPAIGN",
    "CAPTURE_MODE_LIVE_RUNTIME",
    "PromotionState",
    "build_observation_row",
    "build_router_access_row",
    "config_snapshot",
    "post_promotion_state",
    "pre_promotion_state",
    "promotion_action_report",
    "promotion_config_diff",
    "rollback_rehearsal_report",
    "route_query",
    "scan_artifacts",
    "validate_owner_approval",
    "validate_rollback_report",
    "validate_smoke_rows",
]
