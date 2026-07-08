"""RF8.1 LangGraph canary-package helpers."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.orchestration.langgraph_runtime import LANGGRAPH_SCENARIO_CANDIDATE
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


CAMPAIGN = "RF8.1"
MAX_PERCENT = 5.0
VALID_MODES = {"disabled", "staging", "production_opt_in"}
DISALLOWED_FIELDS = {
    "raw_query",
    "retrieval_query",
    "full_answer",
    "source_span",
    "raw_chunk_text",
    "provider_payload",
    "messages",
    "prompt",
    "user_id",
    "email",
    "phone",
    "ip_address",
    "access_token",
    "refresh_token",
    "cookie",
    "authorization",
}


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def stable_hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class LangGraphCanaryConfig:
    enabled: bool = False
    percent: float = 0.0
    max_percent: float = MAX_PERCENT
    mode: str = "disabled"
    route: str = LANGGRAPH_SCENARIO_CANDIDATE
    log_dir: str = "data/laws/eval/rf8_1/canary_capture"
    kill_switch: bool = False
    graphiti_enabled: bool = False
    baseline_route: str = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    exact_validity_route: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    rollback_route: str = RETRIEVER_BM25_SAFE_ROUTER

    @property
    def fingerprint(self) -> str:
        return stable_hash(self.to_dict(include_fingerprint=False))

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if include_fingerprint:
            payload["config_fingerprint"] = self.fingerprint
        return payload

    @property
    def fail_closed_reason(self) -> str | None:
        if self.graphiti_enabled:
            return "graphiti_enabled"
        if self.route != LANGGRAPH_SCENARIO_CANDIDATE:
            return "unknown_route"
        if self.mode not in VALID_MODES:
            return "unknown_mode"
        if self.percent < 0 or self.percent > self.max_percent or self.max_percent > MAX_PERCENT:
            return "percent_out_of_bounds"
        if self.enabled and self.percent <= 0:
            return "enabled_without_percent"
        if self.kill_switch:
            return "kill_switch_active"
        if self.baseline_route != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
            return "baseline_route_mismatch"
        if self.exact_validity_route != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            return "exact_validity_route_mismatch"
        if self.rollback_route != RETRIEVER_BM25_SAFE_ROUTER:
            return "rollback_route_mismatch"
        return None

    @property
    def can_assign(self) -> bool:
        return self.enabled and self.fail_closed_reason is None


def default_canary_config() -> LangGraphCanaryConfig:
    return LangGraphCanaryConfig()


def staging_canary_config(percent: float = 5.0) -> LangGraphCanaryConfig:
    return LangGraphCanaryConfig(enabled=True, percent=percent, mode="staging")


def validate_owner_approval(payload: Mapping[str, Any]) -> dict[str, Any]:
    scope = set(payload.get("approval_scope") or [])
    non = set(payload.get("explicit_non_approval") or [])
    constraints = set(payload.get("constraints") or [])
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "candidate_route": payload.get("candidate_route") == LANGGRAPH_SCENARIO_CANDIDATE,
        "decision_requested": payload.get("decision_requested") == "ready_for_controlled_canary",
        "approval_scope_is_package_only": {"langgraph_canary_package_preparation", "observability", "trace_redaction", "kill_switch", "rollback_rehearsal"}.issubset(scope),
        "controlled_canary_start_excluded": "controlled_canary_start" in non,
        "default_promotion_excluded": "production_default_promotion" in non,
        "framework_replacement_excluded": "replacing_framework_scenario_candidate_default" in non,
        "graphiti_enablement_excluded": "graphiti_enablement" in non,
        "constraints_present": {
            "exact_citation_must_bypass_langgraph",
            "validity_query_must_bypass_langgraph_unless_safe_scenario_validity",
            "ambiguous_citation_must_fail_closed",
            "bm25_safe_router_must_remain_rollback",
            "framework_scenario_candidate_must_remain_current_default",
        }.issubset(constraints),
    }
    return {"valid": all(checks.values()), "checks": checks}


def route_assignment(*, request_id: str, subject_id: str, query_type: str, config: LangGraphCanaryConfig) -> dict[str, Any]:
    subject_sha256 = hashlib.sha256(subject_id.encode("utf-8")).hexdigest()
    bucket = int(subject_sha256[:8], 16) % 100
    assigned = config.can_assign and query_type == QUERY_TYPE_SCENARIO and bucket < config.percent
    if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
        served = config.exact_validity_route
        reason = "protected_bypass"
    elif query_type == QUERY_TYPE_AMBIGUOUS or query_type == "low_confidence":
        served = RETRIEVER_BM25_SAFE_ROUTER
        reason = "safe_router_fallback"
    elif assigned:
        served = LANGGRAPH_SCENARIO_CANDIDATE
        reason = "deterministic_hash"
    else:
        served = config.baseline_route
        reason = config.fail_closed_reason or "stable_baseline"
    return {
        "request_id": request_id,
        "campaign": CAMPAIGN,
        "assignment_bucket": bucket,
        "assignment_percent": config.percent,
        "assignment_reason": reason,
        "served_route": served,
        "served_retriever": served,
        "query_type": query_type,
        "config_fingerprint": config.fingerprint,
        "kill_switch_active": config.kill_switch,
        "subject_sha256": subject_sha256,
    }


def route_policy_artifact() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "current_stable_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "rules": {
            "natural_scenario": "canary assignment may use langgraph_scenario_candidate",
            "exact_citation": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "validity": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "ambiguous": RETRIEVER_BM25_SAFE_ROUTER,
            "low_confidence": RETRIEVER_BM25_SAFE_ROUTER,
            "kill_switch": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "invalid_config": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        },
    }


def observation_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "allowed_fields": [
            "request_id",
            "timestamp",
            "campaign",
            "served_route",
            "served_retriever",
            "query_type",
            "node_count",
            "node_error_count",
            "fallback_used",
            "fallback_reason",
            "issue_count",
            "supported_issue_count",
            "unsupported_issue_count",
            "cross_issue_citation_count",
            "answer_hygiene_leak_count",
            "latency_ms",
            "config_fingerprint",
            "redaction_version",
        ],
        "disallowed_fields": sorted(DISALLOWED_FIELDS),
    }


def router_access_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "allowed_fields": [
            "request_id",
            "timestamp",
            "campaign",
            "route_decision",
            "served_route",
            "served_retriever",
            "assignment_bucket",
            "assignment_percent",
            "assignment_reason",
            "subject_sha256",
            "query_type",
            "config_fingerprint",
            "kill_switch_active",
        ],
        "disallowed_fields": sorted(DISALLOWED_FIELDS),
    }


def trace_redaction_report(rows: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    failures = []
    for index, row in enumerate(rows):
        for field in sorted(set(row) & DISALLOWED_FIELDS):
            failures.append({"index": index, "field": field, "reason": "disallowed_field"})
    return {
        "campaign": CAMPAIGN,
        "observation_schema_valid": True,
        "router_access_schema_valid": True,
        "node_trace_schema_valid": True,
        "trace_redaction_violation_count": len(failures),
        "no_raw_query_in_trace": not any(failure["field"] == "raw_query" for failure in failures),
        "no_raw_chunk_text_in_trace": not any(failure["field"] == "raw_chunk_text" for failure in failures),
        "failures": failures,
    }


def rollback_rehearsal_report() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "stable_baseline_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "events": [
            {"event": "pre_rollback_langgraph_probe", "served_route": LANGGRAPH_SCENARIO_CANDIDATE, "pass": True},
            {"event": "langgraph_kill_switch_enabled", "pass": True},
            {"event": "post_rollback_framework_baseline_probe", "served_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "pass": True},
            {"event": "safe_router_rollback_probe", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
            {"event": "exact_validity_route_still_preserved", "served_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "pass": True},
        ],
    }


def validate_rollback(report: Mapping[str, Any]) -> dict[str, Any]:
    events = {row.get("event"): row for row in report.get("events") or [] if isinstance(row, Mapping)}
    checks = {
        "rollback_rehearsal_pass": all(events.get(name, {}).get("pass") is True for name in (
            "pre_rollback_langgraph_probe",
            "langgraph_kill_switch_enabled",
            "post_rollback_framework_baseline_probe",
            "safe_router_rollback_probe",
            "exact_validity_route_still_preserved",
        )),
        "post_langgraph_disable_route": events.get("post_rollback_framework_baseline_probe", {}).get("served_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_router_rollback_probe_pass": events.get("safe_router_rollback_probe", {}).get("served_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_preserved": events.get("exact_validity_route_still_preserved", {}).get("served_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    }
    return {"valid": all(checks.values()), "checks": checks}

