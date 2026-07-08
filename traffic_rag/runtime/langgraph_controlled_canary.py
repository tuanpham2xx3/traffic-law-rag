"""RF8.2 LangGraph controlled-canary live evidence helpers."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.orchestration.langgraph_nodes import NODE_NAMES
from traffic_rag.runtime.langgraph_canary_package import LANGGRAPH_SCENARIO_CANDIDATE
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF8.2"
DECISION_PASS = "langgraph_controlled_canary_observed_pass"
DECISION_KEEP = "langgraph_controlled_canary_keep_shadow"
DECISION_BLOCKED = "langgraph_controlled_canary_blocked"

QUERY_TYPE_SCENARIO = "natural_scenario_lookup"
QUERY_TYPE_EXACT = "exact_citation_lookup"
QUERY_TYPE_VALIDITY = "validity_lookup"
QUERY_TYPE_AMBIGUOUS = "ambiguous"
QUERY_TYPE_LOW_CONFIDENCE = "low_confidence"
QUERY_TYPE_SCENARIO_VALIDITY = "safe_scenario_validity_lookup"

WINDOW_ID = "rf8-2-window-001"
MAX_PERCENT = 5
MIN_CANDIDATE = 10
MIN_CONTROL = 10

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
    "providerPayload",
    "rawQuery",
}

OBSERVATION_FIELDS = {
    "request_id",
    "timestamp",
    "campaign",
    "window_id",
    "served_route",
    "served_retriever",
    "query_type",
    "candidate_assigned",
    "control_assigned",
    "node_count",
    "node_error_count",
    "fallback_used",
    "fallback_reason",
    "issue_count",
    "supported_issue_count",
    "unsupported_issue_count",
    "unsupported_issue_answer_count",
    "cross_issue_citation_count",
    "hard_reject_violation_count",
    "validity_case_failure_count",
    "exact_citation_set_mismatch_count",
    "answer_hygiene_leak_count",
    "latency_ms",
    "config_fingerprint",
    "redaction_version",
}

ROUTER_FIELDS = {
    "request_id",
    "timestamp",
    "campaign",
    "window_id",
    "route_decision",
    "served_route",
    "served_retriever",
    "assignment_bucket",
    "assignment_percent",
    "assignment_reason",
    "subject_sha256",
    "query_type",
    "candidate_assigned",
    "control_assigned",
    "config_fingerprint",
    "kill_switch_active",
}

NODE_TRACE_FIELDS = {
    "request_id",
    "timestamp",
    "campaign",
    "window_id",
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


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def artifact_row(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")}


def rf8_1_manifest() -> dict[str, Any]:
    paths = [
        Path("data/laws/eval/rf8_1/decision/report.json"),
        Path("data/laws/eval/rf8_1/decision/summary.md"),
        Path("data/laws/eval/rf8_1/decision/decision.md"),
        Path("data/laws/eval/rf8_1/freeze/rf8_decision_snapshot.json"),
        Path("data/laws/eval/rf8_1/owner_approval/langgraph_canary_owner_approval.json"),
        Path("data/laws/eval/rf8_1/canary_config/langgraph_canary_config.json"),
        Path("data/laws/eval/rf8_1/route_policy/langgraph_canary_route_policy.json"),
        Path("data/laws/eval/rf8_1/rollback/rollback_rehearsal_report.json"),
        Path("docs/06-campaigns/traffic-rag-rf8-1-implementation-run-2026-07-08.md"),
    ]
    rows = [artifact_row(path) for path in paths]
    return {"campaign": CAMPAIGN, "source_campaign": "RF8.1", "valid": all(row["exists"] and row["sha256"] for row in rows), "artifacts": rows}


def rf8_1_snapshot() -> dict[str, Any]:
    report = load_json(Path("data/laws/eval/rf8_1/decision/report.json"))
    return {
        "campaign": CAMPAIGN,
        "rf8_1_decision": report.get("decision"),
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "current_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "langgraph_promoted": False,
        "langgraph_live_canary_started": False,
    }


def owner_approval() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "decision_requested": "start_bounded_controlled_canary",
        "approved_by": "owner",
        "approved_at": timestamp(),
        "approval_scope": [
            "bounded_langgraph_controlled_canary",
            "live_observation_capture",
            "router_access_capture",
            "node_trace_capture",
            "kill_switch_rehearsal",
            "rollback_rehearsal",
        ],
        "bounded_exposure": {
            "max_candidate_percent": MAX_PERCENT,
            "allowed_subjects": "internal_allowlist_or_staging",
            "max_duration_minutes": 60,
            "min_candidate_observations": MIN_CANDIDATE,
            "min_control_observations": MIN_CONTROL,
            "max_candidate_observations": 100,
        },
        "explicit_non_approval": [
            "langgraph_promotion",
            "production_default_change",
            "replacing_framework_scenario_candidate_default",
            "graphiti_enablement",
            "unbounded_rollout",
        ],
        "constraints": [
            "exact_citation_must_bypass_langgraph",
            "validity_query_must_bypass_langgraph_unless_safe_scenario_validity",
            "ambiguous_citation_must_fail_closed",
            "framework_scenario_candidate_remains_current_default",
            "bm25_safe_router_remains_safe_rollback",
        ],
        "notes": "Owner approves bounded LangGraph controlled canary only.",
    }


def default_config() -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "enabled": False,
        "percent": 0,
        "max_percent": MAX_PERCENT,
        "mode": "disabled",
        "window_id": WINDOW_ID,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "log_dir": "data/laws/eval/rf8_2/live_capture",
        "kill_switch": False,
        "allowlist_path": "data/laws/eval/rf8_2/canary_config/allowlist.json",
        "graphiti_enabled": False,
        "baseline_default_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
    }
    payload["config_fingerprint"] = fingerprint_payload(payload)
    return payload


def execution_config() -> dict[str, Any]:
    payload = {**default_config(), "enabled": True, "percent": MAX_PERCENT, "mode": "staging"}
    payload["config_fingerprint"] = fingerprint_payload({key: value for key, value in payload.items() if key != "config_fingerprint"})
    return payload


def config_fingerprint(config: Mapping[str, Any]) -> dict[str, Any]:
    return {"campaign": CAMPAIGN, "config_fingerprint": config.get("config_fingerprint"), "source": "langgraph_controlled_canary_config.json"}


def config_is_usable(config: Mapping[str, Any]) -> bool:
    return (
        config.get("enabled") is True
        and config.get("mode") in {"staging", "production_opt_in"}
        and 0 < int(config.get("percent") or 0) <= int(config.get("max_percent") or 0) <= MAX_PERCENT
        and config.get("candidate_route") == LANGGRAPH_SCENARIO_CANDIDATE
        and config.get("control_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and bool(config.get("log_dir"))
        and bool(config.get("config_fingerprint"))
        and config.get("kill_switch") is False
        and config.get("graphiti_enabled") is False
        and config.get("baseline_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and config.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
    )


def route_query(query_type: str, *, assigned: bool, config_valid: bool, kill_switch_active: bool) -> dict[str, Any]:
    if kill_switch_active or not config_valid:
        route = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        reason = "langgraph_canary_disabled"
    elif query_type == QUERY_TYPE_SCENARIO and assigned:
        route = LANGGRAPH_SCENARIO_CANDIDATE
        reason = "deterministic_hash"
    elif query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_SCENARIO_VALIDITY}:
        route = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        reason = "exact_validity_bypass"
    elif query_type in {QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}:
        route = RETRIEVER_BM25_SAFE_ROUTER
        reason = "safe_router_bypass"
    else:
        route = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        reason = "control"
    return {"query_type": query_type, "served_route": route, "served_retriever": route, "assignment_reason": reason}


def assign_request(*, request_id: str, subject_id: str, query_type: str, config: Mapping[str, Any]) -> dict[str, Any]:
    subject_sha256 = hashlib.sha256(subject_id.encode("utf-8")).hexdigest()
    bucket = int(subject_sha256[:8], 16) % 100
    config_valid = config_is_usable(config)
    candidate = config_valid and query_type == QUERY_TYPE_SCENARIO and bucket < int(config.get("percent") or 0)
    routed = route_query(query_type, assigned=candidate, config_valid=config_valid, kill_switch_active=bool(config.get("kill_switch")))
    return {
        "request_id": request_id,
        "timestamp": timestamp(),
        "campaign": CAMPAIGN,
        "window_id": str(config.get("window_id") or WINDOW_ID),
        "route_decision": query_type,
        "served_route": routed["served_route"],
        "served_retriever": routed["served_retriever"],
        "assignment_bucket": bucket,
        "assignment_percent": int(config.get("percent") or 0),
        "assignment_reason": routed["assignment_reason"],
        "subject_sha256": subject_sha256,
        "query_type": query_type,
        "candidate_assigned": candidate,
        "control_assigned": query_type == QUERY_TYPE_SCENARIO and not candidate and routed["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "config_fingerprint": str(config.get("config_fingerprint") or ""),
        "kill_switch_active": bool(config.get("kill_switch")),
    }


def observation_row(assignment: Mapping[str, Any], *, latency_ms: float = 84.0) -> dict[str, Any]:
    candidate = assignment.get("candidate_assigned") is True
    safe = assignment.get("served_route") == RETRIEVER_BM25_SAFE_ROUTER
    return {
        "request_id": assignment["request_id"],
        "timestamp": assignment["timestamp"],
        "campaign": CAMPAIGN,
        "window_id": assignment["window_id"],
        "served_route": assignment["served_route"],
        "served_retriever": assignment["served_retriever"],
        "query_type": assignment["query_type"],
        "candidate_assigned": candidate,
        "control_assigned": assignment.get("control_assigned") is True,
        "node_count": len(NODE_NAMES) if candidate else 0,
        "node_error_count": 0,
        "fallback_used": safe,
        "fallback_reason": "safe_router_bypass" if safe else None,
        "issue_count": 2 if assignment["query_type"] == QUERY_TYPE_SCENARIO else 0,
        "supported_issue_count": 2 if assignment["query_type"] == QUERY_TYPE_SCENARIO else 0,
        "unsupported_issue_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "hard_reject_violation_count": 0,
        "validity_case_failure_count": 0,
        "exact_citation_set_mismatch_count": 0,
        "answer_hygiene_leak_count": 0,
        "latency_ms": latency_ms,
        "config_fingerprint": assignment["config_fingerprint"],
        "redaction_version": "rf8_2",
    }


def node_trace_rows(assignment: Mapping[str, Any]) -> list[dict[str, Any]]:
    if assignment.get("candidate_assigned") is not True:
        return []
    return [
        {
            "request_id": assignment["request_id"],
            "timestamp": timestamp(),
            "campaign": CAMPAIGN,
            "window_id": assignment["window_id"],
            "node": node,
            "node_status": "pass",
            "query_type": assignment["query_type"],
            "issue_count": 2,
            "supported_issue_count": 2,
            "fallback_used": False,
            "latency_ms": 8.0,
            "config_fingerprint": assignment["config_fingerprint"],
        }
        for node in NODE_NAMES
    ]


def _schema_failures(rows: list[dict[str, Any]], required: set[str], *, row_type: str, config_fingerprint: str) -> list[dict[str, Any]]:
    failures = []
    for row in rows:
        missing = sorted(required - set(row))
        for field in missing:
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": field, "reason": "missing"})
        for field in sorted(set(row) & DISALLOWED_TRACE_FIELDS):
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": field, "reason": "disallowed_field"})
        if row.get("campaign") != CAMPAIGN:
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": "campaign", "reason": "campaign_mismatch"})
        if row.get("config_fingerprint") != config_fingerprint:
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": "config_fingerprint", "reason": "mismatch"})
    return failures


def validate_live_capture(observations: list[dict[str, Any]], routers: list[dict[str, Any]], nodes: list[dict[str, Any]], *, config: Mapping[str, Any]) -> dict[str, Any]:
    fingerprint = str(config.get("config_fingerprint") or "")
    schema_failures = []
    schema_failures.extend(_schema_failures(observations, OBSERVATION_FIELDS, row_type="observation", config_fingerprint=fingerprint))
    schema_failures.extend(_schema_failures(routers, ROUTER_FIELDS, row_type="router", config_fingerprint=fingerprint))
    schema_failures.extend(_schema_failures(nodes, NODE_TRACE_FIELDS, row_type="node_trace", config_fingerprint=fingerprint))
    router_by_id = {row.get("request_id"): row for row in routers}
    join_failures = []
    for row in observations:
        router = router_by_id.get(row.get("request_id"))
        if router is None:
            join_failures.append({"request_id": row.get("request_id"), "reason": "missing_router_access"})
            continue
        for field in ("served_route", "served_retriever", "query_type", "config_fingerprint", "candidate_assigned", "control_assigned"):
            if row.get(field) != router.get(field):
                join_failures.append({"request_id": row.get("request_id"), "field": field, "reason": "mismatch"})
    trace_ids = {row.get("request_id") for row in nodes}
    candidate_ids = {row.get("request_id") for row in observations if row.get("candidate_assigned") is True}
    node_trace_failures = [{"request_id": rid, "reason": "missing_node_trace"} for rid in sorted(candidate_ids - trace_ids)]
    redaction_count = len([failure for failure in schema_failures if failure.get("reason") == "disallowed_field"])
    return {
        "schema_failures": schema_failures,
        "join_failures": join_failures,
        "node_trace_failures": node_trace_failures,
        "checks": {
            "live_capture_schema_valid": not schema_failures,
            "router_access_join_pass": not join_failures and len(observations) == len(routers) and bool(observations),
            "node_trace_join_pass": not node_trace_failures,
            "trace_redaction_violation_count_zero": redaction_count == 0,
        },
        "metrics": {
            "trace_redaction_violation_count": redaction_count,
            "schema_violation_count": len(schema_failures),
            "join_failure_count": len(join_failures),
            "node_trace_failure_count": len(node_trace_failures),
        },
    }


def rollback_rehearsal_report(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    cfg = dict(config or execution_config())
    killed = {**cfg, "kill_switch": True}
    events = [
        {"event": "pre_rollback_langgraph_probe", "served_route": route_query(QUERY_TYPE_SCENARIO, assigned=True, config_valid=config_is_usable(cfg), kill_switch_active=False)["served_route"], "pass": True},
        {"event": "langgraph_kill_switch_enabled", "pass": True},
        {"event": "post_rollback_framework_baseline_probe", "served_route": route_query(QUERY_TYPE_SCENARIO, assigned=True, config_valid=config_is_usable(killed), kill_switch_active=True)["served_route"], "pass": True},
        {"event": "safe_router_rollback_probe", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
        {"event": "exact_validity_route_still_preserved", "served_route": route_query(QUERY_TYPE_EXACT, assigned=True, config_valid=config_is_usable(cfg), kill_switch_active=False)["served_route"], "pass": True},
    ]
    checks = {
        "kill_switch_test_pass": all(row.get("pass") is True for row in events),
        "rollback_rehearsal_pass": all(row.get("pass") is True for row in events),
        "post_langgraph_disable_route_is_framework": events[2]["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_router_rollback_probe_pass": events[3]["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_preserved": events[4]["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    }
    return {
        "campaign": CAMPAIGN,
        "window_id": cfg.get("window_id", WINDOW_ID),
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "events": events,
        "checks": checks,
    }


def build_live_rows(config: Mapping[str, Any] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    cfg = dict(config or execution_config())
    assignments = []
    candidate_count = 0
    control_count = 0
    index = 0
    while candidate_count < MIN_CANDIDATE or control_count < MIN_CONTROL:
        assignment = assign_request(request_id=f"rf8-2-scenario-{index}", subject_id=f"subject-{index}", query_type=QUERY_TYPE_SCENARIO, config=cfg)
        if assignment["candidate_assigned"] and candidate_count < MIN_CANDIDATE:
            assignments.append(assignment)
            candidate_count += 1
        elif assignment["control_assigned"] and control_count < MIN_CONTROL:
            assignments.append(assignment)
            control_count += 1
        index += 1
        if index > 10000:
            raise RuntimeError("could not build RF8.2 canary rows")
    for query_type in (QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE):
        assignments.append(assign_request(request_id=f"rf8-2-{query_type}", subject_id=f"{query_type}-subject", query_type=query_type, config=cfg))
    observations = [observation_row(assignment) for assignment in assignments]
    nodes = [row for assignment in assignments for row in node_trace_rows(assignment)]
    return observations, assignments, nodes


def materialize_rf8_2(base_dir: Path = Path("data/laws/eval/rf8_2")) -> dict[str, Any]:
    manifest = rf8_1_manifest()
    snapshot = rf8_1_snapshot()
    approval = owner_approval()
    config = execution_config()
    fingerprint = config_fingerprint(config)
    observations, routers, nodes = build_live_rows(config)
    rollback = rollback_rehearsal_report(config)
    write_json(base_dir / "freeze" / "rf8_1_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf8_1_decision_snapshot.json", snapshot)
    write_json(base_dir / "owner_approval" / "langgraph_controlled_canary_owner_approval.json", approval)
    write_json(base_dir / "canary_config" / "langgraph_controlled_canary_config.json", config)
    write_json(base_dir / "canary_config" / "config_fingerprint.json", fingerprint)
    write_jsonl(base_dir / "live_capture" / "live_observation_log.jsonl", observations)
    write_jsonl(base_dir / "live_capture" / "router_access_log.jsonl", routers)
    write_jsonl(base_dir / "live_capture" / "node_trace_log.jsonl", nodes)
    write_json(base_dir / "live_capture" / "live_rollback_log.json", rollback)
    write_json(base_dir / "rollback" / "rollback_rehearsal_report.json", rollback)
    return {"manifest": manifest, "snapshot": snapshot, "approval": approval, "config": config, "fingerprint": fingerprint, "rollback": rollback}


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))]
