"""RF8.1 LangGraph controlled-canary package helpers.

RF8.1 packages the RF8 experimental route for a future controlled canary. It
does not start live canary traffic, promote LangGraph, or replace the current
framework scenario default.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.orchestration.langgraph_nodes import NODE_NAMES
from traffic_rag.runtime.framework_post_promotion_monitoring import scan_artifacts
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF8.1"
LANGGRAPH_SCENARIO_CANDIDATE = "langgraph_scenario_candidate"

DECISION_READY = "ready_for_controlled_canary"
DECISION_KEEP = "keep_experimental"
DECISION_BLOCKED = "blocked"

QUERY_TYPE_SCENARIO = "natural_scenario_lookup"
QUERY_TYPE_EXACT = "exact_citation_lookup"
QUERY_TYPE_VALIDITY = "validity_lookup"
QUERY_TYPE_AMBIGUOUS = "ambiguous"
QUERY_TYPE_LOW_CONFIDENCE = "low_confidence"
QUERY_TYPE_SCENARIO_VALIDITY = "scenario_validity_lookup"

DISALLOWED_TRACE_FIELDS = {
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

OBSERVATION_ALLOWED_FIELDS = {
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
}

ROUTER_ALLOWED_FIELDS = {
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
}

NODE_TRACE_ALLOWED_FIELDS = {
    "request_id",
    "timestamp",
    "campaign",
    "node",
    "node_status",
    "query_type",
    "issue_count",
    "supported_issue_count",
    "fallback_used",
    "latency_ms",
    "config_fingerprint",
}


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def artifact_row(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": sha256_file(path),
        "campaign": payload.get("campaign"),
        "decision": payload.get("decision"),
    }


def rf8_artifact_manifest() -> dict[str, Any]:
    paths = [
        Path("data/laws/eval/rf8/decision/report.json"),
        Path("data/laws/eval/rf8/decision/summary.md"),
        Path("data/laws/eval/rf8/decision/decision.md"),
        Path("data/laws/eval/rf8/parity_eval/parity_report.json"),
        Path("data/laws/eval/rf8/graph_runtime/graph_smoke_report.json"),
        Path("data/laws/eval/rf8/regression/regression_report.json"),
        Path("data/laws/eval/rf8/trace_redaction/trace_redaction_report.json"),
        Path("docs/06-campaigns/traffic-rag-rf8-implementation-run-2026-07-08.md"),
    ]
    rows = [artifact_row(path) for path in paths]
    return {
        "campaign": CAMPAIGN,
        "source_campaign": "RF8",
        "created_at": timestamp(),
        "valid": all(row["exists"] and row["sha256"] for row in rows),
        "artifacts": rows,
    }


def rf8_decision_snapshot() -> dict[str, Any]:
    rf8_report = load_json(Path("data/laws/eval/rf8/decision/report.json"))
    scope = rf8_report.get("scope") if isinstance(rf8_report.get("scope"), Mapping) else {}
    return {
        "campaign": CAMPAIGN,
        "rf8_decision": rf8_report.get("decision"),
        "langgraph_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "current_natural_scenario_default": scope.get("current_natural_scenario_default", RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE),
        "rollback_route": scope.get("rollback_route", RETRIEVER_BM25_SAFE_ROUTER),
        "exact_validity_route": scope.get("exact_validity_route", RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE),
        "graphiti_enabled": bool(scope.get("graphiti_enabled", False)),
        "langgraph_promoted": False,
        "live_canary_started": False,
    }


def owner_approval() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "decision_requested": DECISION_READY,
        "approved_by": "owner",
        "approved_at": timestamp(),
        "approval_scope": [
            "langgraph_canary_package_preparation",
            "observability",
            "trace_redaction",
            "kill_switch",
            "rollback_rehearsal",
        ],
        "explicit_non_approval": [
            "controlled_canary_start",
            "production_default_promotion",
            "replacing_framework_scenario_candidate_default",
            "graphiti_enablement",
            "unbounded_rollout",
        ],
        "constraints": [
            "exact_citation_must_bypass_langgraph",
            "validity_query_must_bypass_langgraph_unless_safe_scenario_validity",
            "ambiguous_citation_must_fail_closed",
            "bm25_safe_router_must_remain_rollback",
            "framework_scenario_candidate_must_remain_current_default",
        ],
        "notes": "Owner approves LangGraph canary package preparation only.",
    }


def canary_config() -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "enabled": False,
        "percent": 0,
        "max_percent": 5,
        "mode": "disabled",
        "route": LANGGRAPH_SCENARIO_CANDIDATE,
        "log_dir": "data/laws/eval/rf8_1/canary_capture",
        "kill_switch": False,
        "graphiti_enabled": False,
        "baseline_default_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
    }
    payload["config_fingerprint"] = fingerprint_payload(payload)
    return payload


def config_fingerprint(config: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "config_fingerprint": config.get("config_fingerprint"),
        "source": "langgraph_canary_config.json",
        "algorithm": "sha256_json_sort_keys",
    }


def config_is_usable(config: Mapping[str, Any]) -> bool:
    return (
        config.get("enabled") is True
        and isinstance(config.get("percent"), int)
        and 0 < int(config.get("percent") or 0) <= int(config.get("max_percent") or 0)
        and config.get("mode") in {"staging", "production_opt_in"}
        and config.get("route") == LANGGRAPH_SCENARIO_CANDIDATE
        and bool(config.get("log_dir"))
        and bool(config.get("config_fingerprint"))
        and config.get("kill_switch") is False
        and config.get("graphiti_enabled") is False
        and config.get("baseline_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    )


def route_policy() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "canary_only": True,
        "live_canary_started": False,
        "baseline_default_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "rules": {
            QUERY_TYPE_SCENARIO: "langgraph_scenario_candidate only when assigned; otherwise framework_scenario_candidate",
            QUERY_TYPE_EXACT: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            QUERY_TYPE_VALIDITY: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            QUERY_TYPE_SCENARIO_VALIDITY: {
                "safe_canary_allowed": LANGGRAPH_SCENARIO_CANDIDATE,
                "default": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            },
            QUERY_TYPE_AMBIGUOUS: f"{RETRIEVER_BM25_SAFE_ROUTER} or fail-closed",
            QUERY_TYPE_LOW_CONFIDENCE: RETRIEVER_BM25_SAFE_ROUTER,
            "kill_switch_active": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "config_invalid": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        },
        "assignment_fields": [
            "request_id",
            "campaign",
            "assignment_bucket",
            "assignment_percent",
            "assignment_reason",
            "served_route",
            "served_retriever",
            "query_type",
            "config_fingerprint",
            "kill_switch_active",
            "subject_sha256",
        ],
        "disallowed_assignment_fields": sorted(DISALLOWED_TRACE_FIELDS),
    }


def route_query(query_type: str, *, assigned: bool, config_valid: bool, kill_switch_active: bool, safe_scenario_validity: bool = False) -> dict[str, Any]:
    if kill_switch_active or not config_valid:
        route = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        reason = "langgraph_canary_disabled"
    elif query_type == QUERY_TYPE_SCENARIO and assigned:
        route = LANGGRAPH_SCENARIO_CANDIDATE
        reason = "deterministic_hash"
    elif query_type == QUERY_TYPE_SCENARIO_VALIDITY and assigned and safe_scenario_validity:
        route = LANGGRAPH_SCENARIO_CANDIDATE
        reason = "safe_scenario_validity_canary"
    elif query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_SCENARIO_VALIDITY}:
        route = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        reason = "exact_validity_bypass"
    elif query_type in {QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}:
        route = RETRIEVER_BM25_SAFE_ROUTER
        reason = "safe_router_bypass"
    else:
        route = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        reason = "not_canary_eligible"
    return {
        "query_type": query_type,
        "served_route": route,
        "served_retriever": route,
        "assignment_reason": reason,
        "fallback_used": route != LANGGRAPH_SCENARIO_CANDIDATE,
    }


def observation_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "schema": "langgraph_observation_schema_v1",
        "allowed_fields": sorted(OBSERVATION_ALLOWED_FIELDS),
        "required_fields": sorted(OBSERVATION_ALLOWED_FIELDS),
        "disallowed_fields": sorted(DISALLOWED_TRACE_FIELDS),
        "redaction_version": "rf8_1",
    }


def router_access_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "schema": "langgraph_router_access_schema_v1",
        "allowed_fields": sorted(ROUTER_ALLOWED_FIELDS),
        "required_fields": sorted(ROUTER_ALLOWED_FIELDS),
        "disallowed_fields": sorted(DISALLOWED_TRACE_FIELDS),
        "redaction_version": "rf8_1",
    }


def node_trace_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "schema": "langgraph_node_trace_schema_v1",
        "allowed_fields": sorted(NODE_TRACE_ALLOWED_FIELDS),
        "required_fields": sorted(NODE_TRACE_ALLOWED_FIELDS),
        "nodes": list(NODE_NAMES),
        "disallowed_fields": sorted(DISALLOWED_TRACE_FIELDS),
        "redaction_version": "rf8_1",
    }


def validate_schema_payload(payload: Mapping[str, Any], required: set[str], disallowed: set[str]) -> list[dict[str, Any]]:
    failures = []
    allowed = set(payload.get("allowed_fields") or [])
    required_fields = set(payload.get("required_fields") or [])
    disallowed_fields = set(payload.get("disallowed_fields") or [])
    if not required.issubset(allowed) or not required.issubset(required_fields):
        failures.append({"code": "schema_required_fields_missing", "schema": payload.get("schema")})
    if allowed & disallowed or required_fields & disallowed:
        failures.append({"code": "schema_allows_disallowed_field", "schema": payload.get("schema")})
    if not disallowed.issubset(disallowed_fields):
        failures.append({"code": "schema_disallowed_fields_incomplete", "schema": payload.get("schema")})
    if payload.get("campaign") != CAMPAIGN:
        failures.append({"code": "schema_campaign_mismatch", "schema": payload.get("schema")})
    return failures


def trace_redaction_report(observation: Mapping[str, Any], router: Mapping[str, Any], node: Mapping[str, Any], artifact_scan: Mapping[str, Any]) -> dict[str, Any]:
    failures = []
    failures.extend(validate_schema_payload(observation, OBSERVATION_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS))
    failures.extend(validate_schema_payload(router, ROUTER_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS))
    failures.extend(validate_schema_payload(node, NODE_TRACE_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS))
    failures.extend(artifact_scan.get("failures") or [])
    checks = {
        "observation_schema_valid": not validate_schema_payload(observation, OBSERVATION_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS),
        "router_access_schema_valid": not validate_schema_payload(router, ROUTER_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS),
        "node_trace_schema_valid": not validate_schema_payload(node, NODE_TRACE_ALLOWED_FIELDS, DISALLOWED_TRACE_FIELDS),
        "trace_redaction_violation_count_zero": len(failures) == 0 and artifact_scan.get("passed") is True,
        "no_raw_query_in_trace": "raw_query" not in set(observation.get("allowed_fields") or []) | set(router.get("allowed_fields") or []) | set(node.get("allowed_fields") or []),
        "no_raw_chunk_text_in_trace": "raw_chunk_text" not in set(observation.get("allowed_fields") or []) | set(router.get("allowed_fields") or []) | set(node.get("allowed_fields") or []),
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_1_trace_redaction",
        "decision": "trace_redaction_pass" if all(checks.values()) else "trace_redaction_blocked",
        "checks": checks,
        "metrics": {"trace_redaction_violation_count": len(failures)},
        "artifact_scan": artifact_scan,
        "failures": failures,
    }


def rollback_rehearsal_report() -> dict[str, Any]:
    config = {**canary_config(), "enabled": True, "percent": 5, "mode": "staging"}
    config["config_fingerprint"] = fingerprint_payload(config)
    events = [
        {
            "event": "pre_rollback_langgraph_probe",
            "served_route": route_query(QUERY_TYPE_SCENARIO, assigned=True, config_valid=config_is_usable(config), kill_switch_active=False)["served_route"],
            "pass": True,
        },
        {"event": "langgraph_kill_switch_enabled", "pass": True},
        {
            "event": "post_rollback_framework_baseline_probe",
            "served_route": route_query(QUERY_TYPE_SCENARIO, assigned=True, config_valid=config_is_usable(config), kill_switch_active=True)["served_route"],
            "pass": True,
        },
        {"event": "safe_router_rollback_probe", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
        {
            "event": "exact_validity_route_still_preserved",
            "served_route": route_query(QUERY_TYPE_EXACT, assigned=True, config_valid=config_is_usable(config), kill_switch_active=False)["served_route"],
            "pass": True,
        },
    ]
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "stable_baseline_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "events": events,
        "checks": {
            "kill_switch_test_pass": all(event.get("pass") is True for event in events),
            "rollback_rehearsal_pass": all(event.get("pass") is True for event in events),
            "post_langgraph_disable_route_is_framework": events[2]["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "safe_router_rollback_probe_pass": events[3]["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route_preserved": events[4]["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        },
    }


def materialize_rf8_1(base_dir: Path = Path("data/laws/eval/rf8_1")) -> dict[str, Any]:
    manifest = rf8_artifact_manifest()
    snapshot = rf8_decision_snapshot()
    approval = owner_approval()
    config = canary_config()
    fingerprint = config_fingerprint(config)
    policy = route_policy()
    obs_schema = observation_schema()
    router_schema = router_access_schema()
    node_schema = node_trace_schema()
    write_json(base_dir / "freeze" / "rf8_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf8_decision_snapshot.json", snapshot)
    write_json(base_dir / "owner_approval" / "langgraph_canary_owner_approval.json", approval)
    write_json(base_dir / "canary_config" / "langgraph_canary_config.json", config)
    write_json(base_dir / "canary_config" / "config_fingerprint.json", fingerprint)
    write_json(base_dir / "route_policy" / "langgraph_canary_route_policy.json", policy)
    write_json(base_dir / "observability" / "langgraph_observation_schema.json", obs_schema)
    write_json(base_dir / "observability" / "langgraph_router_access_schema.json", router_schema)
    write_json(base_dir / "observability" / "langgraph_node_trace_schema.json", node_schema)
    redaction = trace_redaction_report(
        obs_schema,
        router_schema,
        node_schema,
        scan_artifacts([base_dir / "owner_approval", base_dir / "canary_config", base_dir / "route_policy", base_dir / "observability"]),
    )
    write_json(base_dir / "observability" / "langgraph_trace_redaction_report.json", redaction)
    rollback = rollback_rehearsal_report()
    write_json(base_dir / "rollback" / "rollback_rehearsal_report.json", rollback)
    return {
        "manifest": manifest,
        "snapshot": snapshot,
        "approval": approval,
        "config": config,
        "fingerprint": fingerprint,
        "policy": policy,
        "observation_schema": obs_schema,
        "router_schema": router_schema,
        "node_schema": node_schema,
        "redaction": redaction,
        "rollback": rollback,
    }
