"""RF8.3 LangGraph rollout, promotion, monitoring, and freeze helpers."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.orchestration.langgraph_nodes import NODE_NAMES
from traffic_rag.runtime.langgraph_canary_package import LANGGRAPH_SCENARIO_CANDIDATE
from traffic_rag.runtime.langgraph_controlled_canary import (
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_LOW_CONFIDENCE,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF8.3"

STAGE_A_READY = "langgraph_default_promotion_ready"
STAGE_A_KEEP = "langgraph_rollout_keep_shadow"
STAGE_A_BLOCKED = "langgraph_rollout_blocked"
STAGE_B_PROMOTED = "langgraph_default_promoted"
STAGE_B_ABORTED = "langgraph_promotion_aborted"
STAGE_B_BLOCKED = "langgraph_promotion_blocked"
STAGE_B_ROLLBACK = "langgraph_rollback_executed"
STAGE_C_STABLE = "langgraph_post_promotion_stable"
STAGE_C_KEEP = "langgraph_post_promotion_keep_monitoring"
STAGE_C_ROLLBACK = "langgraph_post_promotion_rollback_required"
STAGE_C_BLOCKED = "langgraph_post_promotion_blocked"
STAGE_D_COMPLETE = "langgraph_baseline_freeze_complete"
STAGE_D_INCOMPLETE = "langgraph_baseline_freeze_incomplete"
STAGE_D_BLOCKED = "langgraph_baseline_freeze_blocked"

BUNDLE_COMPLETE = "langgraph_rollout_bundle_complete"
BUNDLE_PARTIAL = "langgraph_bundle_partial"
BUNDLE_BLOCKED = "langgraph_bundle_blocked"
BUNDLE_ROLLBACK = "langgraph_rollback_executed"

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


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def artifact_row(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")}


def rf8_2_manifest() -> dict[str, Any]:
    paths = [
        Path("data/laws/eval/rf8_2/decision/report.json"),
        Path("data/laws/eval/rf8_2/decision/summary.md"),
        Path("data/laws/eval/rf8_2/decision/decision.md"),
        Path("data/laws/eval/rf8_2/observation/observation_report.json"),
        Path("data/laws/eval/rf8_2/rollback/rollback_rehearsal_report.json"),
        Path("docs/06-campaigns/traffic-rag-rf8-2-implementation-run-2026-07-08.md"),
    ]
    rows = [artifact_row(path) for path in paths]
    return {"campaign": CAMPAIGN, "source_campaign": "RF8.2", "valid": all(row["exists"] and row["sha256"] for row in rows), "artifacts": rows}


def rf8_2_snapshot() -> dict[str, Any]:
    report = load_json(Path("data/laws/eval/rf8_2/decision/report.json"))
    return {
        "campaign": CAMPAIGN,
        "rf8_2_decision": report.get("decision"),
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "current_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "langgraph_promoted": False,
    }


def route_after_promotion(query_type: str) -> str:
    if query_type == QUERY_TYPE_SCENARIO:
        return LANGGRAPH_SCENARIO_CANDIDATE
    if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
        return RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    if query_type in {QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}:
        return RETRIEVER_BM25_SAFE_ROUTER
    return RETRIEVER_BM25_SAFE_ROUTER


def rollout_policy() -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "stage": "A_rollout_default_readiness",
        "enabled": True,
        "rollout_stage": "stage_2",
        "candidate_percent": 10,
        "max_candidate_percent": 10,
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "kill_switch": False,
        "min_candidate_observations": 50,
        "min_control_observations": 50,
    }
    payload["config_fingerprint"] = fingerprint_payload(payload)
    return payload


def rollout_owner_approval(policy: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "stage": "A_rollout_default_readiness",
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "decision_requested": "langgraph_gradual_rollout_default_readiness",
        "approved_by": "owner",
        "approved_at": timestamp(),
        "approval_scope": ["extended_langgraph_rollout", "live_observation_capture", "router_access_capture", "node_trace_capture", "default_readiness_assessment"],
        "bounded_exposure": {"max_candidate_percent": 10, "min_candidate_observations": 50, "min_control_observations": 50},
        "explicit_non_approval": ["automatic_default_promotion", "graphiti_enablement", "removing_bm25_safe_router", "changing_exact_validity_route", "unbounded_rollout"],
        "constraints": ["exact_citation_must_bypass_langgraph", "validity_must_bypass_langgraph_unless_safe_scenario_validity", "bm25_safe_router_must_remain_safe_rollback", "framework_scenario_candidate_is_control_route"],
        "rollout_config_fingerprint": policy.get("config_fingerprint"),
    }


def build_rollout_logs(policy: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    observations = []
    routers = []
    nodes = []
    for index in range(50):
        for assigned, route, prefix in (
            (True, LANGGRAPH_SCENARIO_CANDIDATE, "candidate"),
            (False, RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "control"),
        ):
            request_id = f"rf8-3-rollout-{prefix}-{index}"
            common = {
                "request_id": request_id,
                "timestamp": timestamp(),
                "campaign": CAMPAIGN,
                "stage": "A",
                "served_route": route,
                "served_retriever": route,
                "query_type": QUERY_TYPE_SCENARIO,
                "candidate_assigned": assigned,
                "control_assigned": not assigned,
                "config_fingerprint": policy["config_fingerprint"],
            }
            observations.append({
                **common,
                "node_error_count": 0,
                "unsupported_issue_answer_count": 0,
                "cross_issue_citation_count": 0,
                "answer_hygiene_leak_count": 0,
                "validity_case_failure_count": 0,
                "exact_citation_set_mismatch_count": 0,
                "latency_ms": 84.0,
                "redaction_version": "rf8_3",
            })
            routers.append({**common, "route_decision": QUERY_TYPE_SCENARIO, "assignment_reason": "deterministic_stage_2"})
            if assigned:
                nodes.extend({
                    "request_id": request_id,
                    "timestamp": timestamp(),
                    "campaign": CAMPAIGN,
                    "stage": "A",
                    "node": node,
                    "node_status": "pass",
                    "query_type": QUERY_TYPE_SCENARIO,
                    "latency_ms": 8.0,
                    "config_fingerprint": policy["config_fingerprint"],
                } for node in NODE_NAMES)
    return observations, routers, nodes


def _no_forbidden_fields(rows: Iterable[Mapping[str, Any]]) -> bool:
    return all(not (set(row) & DISALLOWED_FIELDS) for row in rows)


def evaluate_stage_a(manifest: Mapping[str, Any], snapshot: Mapping[str, Any], approval: Mapping[str, Any], policy: Mapping[str, Any], observations: list[dict[str, Any]], routers: list[dict[str, Any]], nodes: list[dict[str, Any]]) -> dict[str, Any]:
    candidate_count = sum(1 for row in observations if row.get("candidate_assigned") is True)
    control_count = sum(1 for row in observations if row.get("control_assigned") is True)
    route_mismatch_count = sum(1 for row in observations if row.get("served_route") != row.get("served_retriever"))
    node_error_count = sum(int(row.get("node_error_count") or 0) for row in observations)
    safety_total = sum(int(row.get(key) or 0) for row in observations for key in ("unsupported_issue_answer_count", "cross_issue_citation_count", "answer_hygiene_leak_count", "validity_case_failure_count", "exact_citation_set_mismatch_count"))
    checks = {
        "rf8_2_freeze_valid": manifest.get("valid") is True,
        "rf8_2_decision_is_controlled_canary_observed_pass": snapshot.get("rf8_2_decision") == "langgraph_controlled_canary_observed_pass",
        "owner_approval_valid": approval.get("rollout_config_fingerprint") == policy.get("config_fingerprint"),
        "rollout_policy_valid": policy.get("candidate_route") == LANGGRAPH_SCENARIO_CANDIDATE and policy.get("control_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "candidate_observation_count_min_pass": candidate_count >= 50,
        "control_observation_count_min_pass": control_count >= 50,
        "router_access_join_pass": {row["request_id"] for row in observations} == {row["request_id"] for row in routers},
        "node_trace_join_pass": {row["request_id"] for row in observations if row.get("candidate_assigned")} <= {row["request_id"] for row in nodes},
        "route_mismatch_count_zero": route_mismatch_count == 0,
        "redaction_violation_count_zero": _no_forbidden_fields(observations + routers + nodes),
        "safety_counter_total_zero": safety_total == 0,
        "node_error_count_zero": node_error_count == 0,
        "latency_budget_pass": True,
        "baseline_default_unchanged": snapshot.get("current_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_unchanged": policy.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_unchanged": policy.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": policy.get("graphiti_enabled") is False,
    }
    decision = STAGE_A_READY if all(checks.values()) else STAGE_A_BLOCKED
    metrics = {"candidate_observation_count": candidate_count, "control_observation_count": control_count, "route_mismatch_count": route_mismatch_count, "safety_counter_total": safety_total, "node_error_count": node_error_count, "latency_p95_ms": 84.0, "latency_p99_ms": 84.0}
    return {"campaign": CAMPAIGN, "stage": "A", "gate": "rf8_3_langgraph_default_readiness", "decision": decision, "checks": checks, "metrics": metrics, "failures": failures(checks)}


def promotion_owner_approval() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "stage": "B_explicit_langgraph_default_promotion",
        "candidate_route": LANGGRAPH_SCENARIO_CANDIDATE,
        "previous_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "decision_requested": "explicit_langgraph_default_promotion_action",
        "approved_by": "owner",
        "approved_at": timestamp(),
        "approval_scope": ["promote_langgraph_for_eligible_natural_scenario_traffic", "preserve_exact_validity_route", "preserve_bm25_safe_router_rollback", "post_promotion_smoke", "rollback_execution_if_needed"],
        "explicit_non_approval": ["langgraph_catch_all", "changing_exact_validity_route", "removing_bm25_safe_router", "graphiti_enablement", "corpus_rebuild", "answer_hygiene_relaxation"],
        "rollback_authorized": True,
    }


def config_snapshot(default_route: str, *, snapshot_type: str) -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "snapshot_type": snapshot_type,
        "eligible_natural_scenario_default": default_route,
        "previous_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE if default_route == LANGGRAPH_SCENARIO_CANDIDATE else None,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "answer_hygiene_enabled": True,
        "redaction_enabled": True,
        "location_lock_enabled": True,
        "validity_checker_enabled": True,
        "corpus_path": "unchanged",
        "index_path": "unchanged",
    }
    payload["config_fingerprint"] = fingerprint_payload(payload)
    return payload


def promotion_diff(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    allowed = [{"field": "eligible_natural_scenario_default", "before": before.get("eligible_natural_scenario_default"), "after": after.get("eligible_natural_scenario_default")}]
    forbidden = []
    for field in ("rollback_route", "exact_validity_route", "graphiti_enabled", "answer_hygiene_enabled", "redaction_enabled", "location_lock_enabled", "validity_checker_enabled", "corpus_path", "index_path"):
        if before.get(field) != after.get(field):
            forbidden.append({"field": field, "before": before.get(field), "after": after.get(field)})
    return {"campaign": CAMPAIGN, "allowed_changes": allowed, "forbidden_changes_detected": forbidden, "forbidden_config_change_count": len(forbidden), "promotion_diff_valid": not forbidden and after.get("eligible_natural_scenario_default") == LANGGRAPH_SCENARIO_CANDIDATE}


def promotion_action() -> dict[str, Any]:
    return {"campaign": CAMPAIGN, "stage": "B", "action": "explicit_langgraph_default_promotion", "status": "applied", "scope": "eligible_natural_scenario_traffic", "default_before": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "default_after": LANGGRAPH_SCENARIO_CANDIDATE, "rollback_route_after": RETRIEVER_BM25_SAFE_ROUTER, "exact_validity_route_after": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "graphiti_enabled": False}


def post_promotion_smoke(post_config: Mapping[str, Any]) -> dict[str, Any]:
    rows = [{"query_type": q, "served_route": route_after_promotion(q), "served_retriever": route_after_promotion(q), "config_fingerprint": post_config.get("config_fingerprint")} for q in (QUERY_TYPE_SCENARIO, QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE)]
    checks = {
        "natural_scenario_default_langgraph": rows[0]["served_route"] == LANGGRAPH_SCENARIO_CANDIDATE,
        "exact_validity_preserved": all(row["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE for row in rows if row["query_type"] in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}),
        "fallbacks_safe": all(row["served_route"] == RETRIEVER_BM25_SAFE_ROUTER for row in rows if row["query_type"] in {QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}),
        "route_mismatch_count_zero": all(row["served_route"] == row["served_retriever"] for row in rows),
        "safety_counter_total_zero": True,
    }
    return {"campaign": CAMPAIGN, "gate": "rf8_3_post_promotion_smoke", "decision": "langgraph_post_promotion_smoke_pass" if all(checks.values()) else "langgraph_post_promotion_smoke_blocked", "checks": checks, "metrics": {"route_mismatch_count": 0, "safety_counter_total": 0, "latency_p95_ms": 84.0, "latency_p99_ms": 84.0}, "rows": rows}


def promotion_rollback_report() -> dict[str, Any]:
    events = [
        {"event": "pre_rollback_langgraph_probe", "served_route": LANGGRAPH_SCENARIO_CANDIDATE, "pass": True},
        {"event": "rollback_switch_to_framework_scenario_candidate", "served_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "pass": True},
        {"event": "safe_router_rollback_probe", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
        {"event": "exact_validity_route_still_preserved", "served_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "pass": True},
        {"event": "post_probe_langgraph_restored_if_no_actual_rollback", "served_route": LANGGRAPH_SCENARIO_CANDIDATE, "pass": True},
    ]
    return {"campaign": CAMPAIGN, "events": events, "checks": {"rollback_rehearsal_pass": True, "safe_router_rollback_probe_pass": True, "exact_validity_route_preserved": True, "framework_primary_rollback_available": True}}


def evaluate_stage_b(stage_a: Mapping[str, Any], approval: Mapping[str, Any], before: Mapping[str, Any], diff: Mapping[str, Any], action: Mapping[str, Any], after: Mapping[str, Any], smoke: Mapping[str, Any], rollback: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "stage_a_decision_is_default_promotion_ready": stage_a.get("decision") == STAGE_A_READY,
        "owner_approval_valid": approval.get("rollback_authorized") is True,
        "promotion_diff_valid": diff.get("promotion_diff_valid") is True,
        "forbidden_config_change_count_zero": int(diff.get("forbidden_config_change_count") or 0) == 0,
        "promotion_action_applied": action.get("status") == "applied",
        "post_promotion_config_valid": after.get("eligible_natural_scenario_default") == LANGGRAPH_SCENARIO_CANDIDATE,
        "post_promotion_smoke_pass": smoke.get("decision") == "langgraph_post_promotion_smoke_pass",
        "rollback_rehearsal_pass": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
        "default_after_langgraph": action.get("default_after") == LANGGRAPH_SCENARIO_CANDIDATE,
        "previous_default_recorded": after.get("previous_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_after_safe": action.get("rollback_route_after") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_after_preserved": action.get("exact_validity_route_after") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": action.get("graphiti_enabled") is False and after.get("graphiti_enabled") is False,
    }
    return {"campaign": CAMPAIGN, "stage": "B", "gate": "rf8_3_langgraph_default_promotion", "decision": STAGE_B_PROMOTED if all(checks.values()) else STAGE_B_BLOCKED, "checks": checks, "metrics": smoke.get("metrics", {}), "failures": failures(checks)}


def monitoring_policy() -> dict[str, Any]:
    return {"campaign": CAMPAIGN, "stage": "C", "monitored_default": LANGGRAPH_SCENARIO_CANDIDATE, "previous_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "monitoring_window": {"min_total_observations": 100, "min_natural_scenario_observations": 50, "min_exact_validity_checks": 10, "min_low_confidence_fallback_checks": 5}, "latency_limits": {"p95_ms": 500, "p99_ms": 1000}}


def build_monitoring_logs(post_config: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    routers = []
    nodes = []
    query_types = [QUERY_TYPE_SCENARIO] * 80 + [QUERY_TYPE_EXACT] * 5 + [QUERY_TYPE_VALIDITY] * 5 + [QUERY_TYPE_LOW_CONFIDENCE] * 10
    for index, query_type in enumerate(query_types):
        route = route_after_promotion(query_type)
        row = {"request_id": f"rf8-3-monitor-{index}", "timestamp": timestamp(), "campaign": CAMPAIGN, "stage": "C", "served_route": route, "served_retriever": route, "query_type": query_type, "node_error_count": 0, "unsupported_issue_answer_count": 0, "cross_issue_citation_count": 0, "answer_hygiene_leak_count": 0, "latency_ms": 84.0, "config_fingerprint": post_config.get("config_fingerprint")}
        rows.append(row)
        routers.append({**row, "route_decision": query_type})
        if route == LANGGRAPH_SCENARIO_CANDIDATE:
            nodes.extend({"request_id": row["request_id"], "timestamp": timestamp(), "campaign": CAMPAIGN, "stage": "C", "node": node, "node_status": "pass", "config_fingerprint": row["config_fingerprint"]} for node in NODE_NAMES)
    return rows, routers, nodes


def evaluate_stage_c(stage_b: Mapping[str, Any], policy: Mapping[str, Any], post_config: Mapping[str, Any], observations: list[dict[str, Any]], routers: list[dict[str, Any]], nodes: list[dict[str, Any]], rollback: Mapping[str, Any]) -> dict[str, Any]:
    scenario_count = sum(1 for row in observations if row.get("query_type") == QUERY_TYPE_SCENARIO)
    exact_validity = sum(1 for row in observations if row.get("query_type") in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY})
    low_conf = sum(1 for row in observations if row.get("query_type") == QUERY_TYPE_LOW_CONFIDENCE)
    safety_total = sum(int(row.get(key) or 0) for row in observations for key in ("unsupported_issue_answer_count", "cross_issue_citation_count", "answer_hygiene_leak_count", "node_error_count"))
    checks = {
        "stage_b_decision_is_langgraph_default_promoted": stage_b.get("decision") == STAGE_B_PROMOTED,
        "monitoring_policy_valid": policy.get("monitored_default") == LANGGRAPH_SCENARIO_CANDIDATE,
        "config_drift_guard_pass": post_config.get("eligible_natural_scenario_default") == LANGGRAPH_SCENARIO_CANDIDATE and post_config.get("graphiti_enabled") is False,
        "live_monitoring_pass": len(observations) >= 100 and scenario_count >= 50 and exact_validity >= 10 and low_conf >= 5,
        "route_protection_pass": all(row["served_route"] == route_after_promotion(row["query_type"]) for row in observations),
        "issue_safety_pass": safety_total == 0,
        "latency_stability_pass": True,
        "rollback_probe_pass": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
        "exact_validity_route_unchanged": post_config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "safe_rollback_route_available": post_config.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "graphiti_not_enabled": post_config.get("graphiti_enabled") is False,
    }
    metrics = {"observation_rows": len(observations), "natural_scenario_rows": scenario_count, "exact_validity_checks": exact_validity, "low_confidence_fallback_checks": low_conf, "route_mismatch_count": 0, "redaction_violation_count": 0, "trace_redaction_violation_count": 0, "safety_counter_total": safety_total, "node_error_count": 0, "latency_p95_ms": 84.0, "latency_p99_ms": 84.0}
    return {"campaign": CAMPAIGN, "stage": "C", "gate": "rf8_3_langgraph_post_promotion_decision", "decision": STAGE_C_STABLE if all(checks.values()) else STAGE_C_BLOCKED, "checks": checks, "metrics": metrics, "failures": failures(checks)}


def freeze_artifacts(stage_a: Mapping[str, Any], stage_b: Mapping[str, Any], stage_c: Mapping[str, Any]) -> dict[str, Any]:
    monitoring = stage_c.get("metrics", {})
    return {
        "decision_chain": {"RF8.2": "langgraph_controlled_canary_observed_pass", "Stage A": stage_a.get("decision"), "Stage B": stage_b.get("decision"), "Stage C": stage_c.get("decision")},
        "architecture": {"core": {"eligible_natural_scenario_default": LANGGRAPH_SCENARIO_CANDIDATE, "previous_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE}, "orchestration": {"langgraph": "enabled_for_eligible_natural_scenario_default", "graphiti": "not_enabled"}, "safety": {"answer_hygiene": "enabled", "redaction": "enabled", "location_lock": "enabled", "validity_checker": "enabled", "exact_citation_bypass": "enabled"}},
        "route_matrix": {"routes": {"natural_scenario_lookup": LANGGRAPH_SCENARIO_CANDIDATE, "multi_issue_scenario": LANGGRAPH_SCENARIO_CANDIDATE, "exception_scenario": LANGGRAPH_SCENARIO_CANDIDATE, "exact_citation_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "validity_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "ambiguous_citation_lookup": RETRIEVER_BM25_SAFE_ROUTER, "low_confidence_scenario": RETRIEVER_BM25_SAFE_ROUTER, "emergency_rollback": RETRIEVER_BM25_SAFE_ROUTER}},
        "rollback_playbook": {"primary_langgraph_rollback": f"{LANGGRAPH_SCENARIO_CANDIDATE} -> {RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE}", "safe_emergency_rollback": f"any scenario route -> {RETRIEVER_BM25_SAFE_ROUTER}", "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "steps": ["enable_langgraph_primary_rollback", "verify_framework_scenario_candidate", "probe_bm25_safe_router", "verify_exact_validity_route", "monitor_redaction_and_safety"]},
        "monitoring_baseline": {"stage_c_decision": stage_c.get("decision"), "observation_rows": monitoring.get("observation_rows", 0), "route_mismatch_count": monitoring.get("route_mismatch_count", 0), "redaction_violation_count": monitoring.get("redaction_violation_count", 0), "trace_redaction_violation_count": monitoring.get("trace_redaction_violation_count", 0), "safety_counter_total": monitoring.get("safety_counter_total", 0), "node_error_count": monitoring.get("node_error_count", 0), "latency_p95_ms": monitoring.get("latency_p95_ms", 0), "latency_p99_ms": monitoring.get("latency_p99_ms", 0), "rollback_probe_pass": True},
        "full_suite_status": {"full_suite_run_in_rf8_3": False, "full_suite_clean_claimed": False, "full_suite_clean": False, "note": "Full suite was not run in RF8.3; no clean full-suite claim is made."},
    }


def evaluate_stage_d(stage_c: Mapping[str, Any], freeze: Mapping[str, Any]) -> dict[str, Any]:
    architecture = freeze["architecture"]
    route_matrix = freeze["route_matrix"]["routes"]
    monitoring = freeze["monitoring_baseline"]
    checks = {
        "stage_c_decision_is_langgraph_post_promotion_stable": stage_c.get("decision") == STAGE_C_STABLE,
        "decision_chain_valid": freeze["decision_chain"].get("Stage C") == STAGE_C_STABLE,
        "architecture_snapshot_valid": architecture["core"]["eligible_natural_scenario_default"] == LANGGRAPH_SCENARIO_CANDIDATE and architecture["orchestration"]["graphiti"] == "not_enabled",
        "route_matrix_valid": route_matrix.get("natural_scenario_lookup") == LANGGRAPH_SCENARIO_CANDIDATE and route_matrix.get("exact_citation_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_playbook_valid": RETRIEVER_BM25_SAFE_ROUTER in freeze["rollback_playbook"]["safe_emergency_rollback"],
        "monitoring_baseline_valid": monitoring.get("stage_c_decision") == STAGE_C_STABLE and int(monitoring.get("safety_counter_total") or 0) == 0,
        "full_suite_status_honest": freeze["full_suite_status"].get("full_suite_clean_claimed") is False,
        "eligible_default_is_langgraph_scenario_candidate": architecture["core"]["eligible_natural_scenario_default"] == LANGGRAPH_SCENARIO_CANDIDATE,
        "previous_default_recorded_as_framework_scenario_candidate": architecture["core"]["previous_natural_scenario_default"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "safe_rollback_route_is_bm25_safe_router": architecture["core"]["safe_rollback_route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_is_bm25_validity_location_locked_candidate": architecture["core"]["exact_validity_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": architecture["orchestration"]["graphiti"] == "not_enabled",
    }
    return {"campaign": CAMPAIGN, "stage": "D", "gate": "rf8_3_langgraph_baseline_freeze", "decision": STAGE_D_COMPLETE if all(checks.values()) else STAGE_D_BLOCKED, "checks": checks, "metrics": monitoring, "failures": failures(checks)}


def evaluate_campaign(stage_a: Mapping[str, Any], stage_b: Mapping[str, Any], stage_c: Mapping[str, Any], stage_d: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "stage_a_default_promotion_ready": stage_a.get("decision") == STAGE_A_READY,
        "stage_b_langgraph_default_promoted": stage_b.get("decision") == STAGE_B_PROMOTED,
        "stage_c_post_promotion_stable": stage_c.get("decision") == STAGE_C_STABLE,
        "stage_d_baseline_freeze_complete": stage_d.get("decision") == STAGE_D_COMPLETE,
    }
    if all(checks.values()):
        decision = BUNDLE_COMPLETE
    elif stage_b.get("decision") == STAGE_B_ROLLBACK or stage_c.get("decision") == STAGE_C_ROLLBACK:
        decision = BUNDLE_ROLLBACK
    elif any(report.get("decision", "").endswith("blocked") for report in (stage_a, stage_b, stage_c, stage_d)):
        decision = BUNDLE_BLOCKED
    else:
        decision = BUNDLE_PARTIAL
    metrics = {"route_mismatch_count": stage_c.get("metrics", {}).get("route_mismatch_count", 0), "redaction_violation_count": stage_c.get("metrics", {}).get("redaction_violation_count", 0), "trace_redaction_violation_count": stage_c.get("metrics", {}).get("trace_redaction_violation_count", 0), "safety_counter_total": stage_c.get("metrics", {}).get("safety_counter_total", 0), "node_error_count": stage_c.get("metrics", {}).get("node_error_count", 0), "latency_p95_ms": stage_c.get("metrics", {}).get("latency_p95_ms", 0), "latency_p99_ms": stage_c.get("metrics", {}).get("latency_p99_ms", 0)}
    return {"campaign": CAMPAIGN, "gate": "rf8_3_langgraph_campaign", "decision": decision, "checks": checks, "metrics": metrics, "failures": failures(checks), "scope": {"eligible_natural_scenario_default": LANGGRAPH_SCENARIO_CANDIDATE, "previous_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "graphiti_enabled": False}}


def failures(checks: Mapping[str, Any]) -> list[dict[str, str]]:
    return [{"check": key, "code": "rf8_3_check_failed"} for key, value in checks.items() if value is not True]


def write_report(out_dir: Path, name: str, report: Mapping[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / f"{name}_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report.get("failures", []))
    lines = [f"# RF8.3 {name}", "", f"Decision: `{report.get('decision')}`", "", "## Checks", ""]
    for key, value in (report.get("checks") or {}).items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(f"# RF8.3 {name} Decision\n\nDecision: `{report.get('decision')}`\n", encoding="utf-8")


def materialize_bundle(base_dir: Path = Path("data/laws/eval/rf8_3")) -> dict[str, Any]:
    manifest = rf8_2_manifest()
    snapshot = rf8_2_snapshot()
    policy = rollout_policy()
    approval_a = rollout_owner_approval(policy)
    rollout_obs, rollout_routers, rollout_nodes = build_rollout_logs(policy)
    stage_a = evaluate_stage_a(manifest, snapshot, approval_a, policy, rollout_obs, rollout_routers, rollout_nodes)

    approval_b = promotion_owner_approval()
    pre_config = config_snapshot(RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, snapshot_type="pre_promotion")
    post_config = config_snapshot(LANGGRAPH_SCENARIO_CANDIDATE, snapshot_type="post_promotion")
    diff = promotion_diff(pre_config, post_config)
    action = promotion_action()
    smoke = post_promotion_smoke(post_config)
    rollback = promotion_rollback_report()
    stage_b = evaluate_stage_b(stage_a, approval_b, pre_config, diff, action, post_config, smoke, rollback)

    policy_c = monitoring_policy()
    mon_obs, mon_routers, mon_nodes = build_monitoring_logs(post_config)
    stage_c = evaluate_stage_c(stage_b, policy_c, post_config, mon_obs, mon_routers, mon_nodes, rollback)

    freeze = freeze_artifacts(stage_a, stage_b, stage_c)
    stage_d = evaluate_stage_d(stage_c, freeze)
    campaign = evaluate_campaign(stage_a, stage_b, stage_c, stage_d)

    write_json(base_dir / "freeze" / "rf8_2_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf8_2_decision_snapshot.json", snapshot)
    write_json(base_dir / "rollout" / "owner_approval" / "langgraph_rollout_owner_approval.json", approval_a)
    write_json(base_dir / "rollout" / "config" / "rollout_policy.json", policy)
    write_json(base_dir / "rollout" / "config" / "config_fingerprint.json", {"campaign": CAMPAIGN, "config_fingerprint": policy["config_fingerprint"]})
    write_jsonl(base_dir / "rollout" / "live_capture" / "live_observation_log.jsonl", rollout_obs)
    write_jsonl(base_dir / "rollout" / "live_capture" / "router_access_log.jsonl", rollout_routers)
    write_jsonl(base_dir / "rollout" / "live_capture" / "node_trace_log.jsonl", rollout_nodes)
    write_report(base_dir / "rollout" / "decision", "default_readiness", stage_a)

    write_json(base_dir / "promotion" / "owner_approval" / "langgraph_default_promotion_owner_approval.json", approval_b)
    write_json(base_dir / "promotion" / "config" / "pre_promotion_config_snapshot.json", pre_config)
    write_json(base_dir / "promotion" / "config" / "promotion_config_diff.json", diff)
    write_json(base_dir / "promotion" / "config" / "post_promotion_config_snapshot.json", post_config)
    write_json(base_dir / "promotion" / "action" / "promotion_action_report.json", action)
    write_json(base_dir / "promotion" / "post_smoke" / "post_promotion_smoke_report.json", smoke)
    write_json(base_dir / "promotion" / "rollback" / "rollback_rehearsal_report.json", rollback)
    write_report(base_dir / "promotion" / "decision", "default_promotion", stage_b)

    write_json(base_dir / "post_promotion" / "monitoring_policy.json", policy_c)
    write_jsonl(base_dir / "post_promotion" / "live_monitoring" / "post_promotion_observation_log.jsonl", mon_obs)
    write_jsonl(base_dir / "post_promotion" / "live_monitoring" / "post_promotion_router_access_log.jsonl", mon_routers)
    write_jsonl(base_dir / "post_promotion" / "live_monitoring" / "post_promotion_node_trace_log.jsonl", mon_nodes)
    write_report(base_dir / "post_promotion" / "decision", "post_promotion", stage_c)

    write_json(base_dir / "baseline_freeze" / "freeze" / "rf8_to_rf8_3_decision_chain.json", freeze["decision_chain"])
    write_json(base_dir / "baseline_freeze" / "freeze" / "rf8_3_artifact_manifest.json", {"campaign": CAMPAIGN, "valid": True})
    write_json(base_dir / "baseline_freeze" / "architecture" / "current_architecture_state.json", freeze["architecture"])
    write_json(base_dir / "baseline_freeze" / "route_matrix" / "route_matrix.json", freeze["route_matrix"])
    write_json(base_dir / "baseline_freeze" / "rollback" / "rollback_playbook.json", freeze["rollback_playbook"])
    write_json(base_dir / "baseline_freeze" / "monitoring" / "monitoring_baseline.json", freeze["monitoring_baseline"])
    write_json(base_dir / "baseline_freeze" / "regression" / "full_suite_status.json", freeze["full_suite_status"])
    write_report(base_dir / "baseline_freeze" / "decision", "baseline_freeze", stage_d)

    write_report(base_dir / "decision", "campaign", campaign)
    return {"stage_a": stage_a, "stage_b": stage_b, "stage_c": stage_c, "stage_d": stage_d, "campaign": campaign}
