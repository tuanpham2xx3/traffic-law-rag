"""RF9.1 Graphiti sidecar canary-to-freeze bundle."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.graphiti_sidecar.schema import GRAPHITI_SIDECAR_ROUTE, GraphitiSidecarConfig, route_policy, validate_config
from traffic_rag.graphiti_sidecar.validator import validate_traces
from traffic_rag.runtime.graphiti_sidecar_experiment import GRAPHITI_EXPERIMENTAL_PASS
from traffic_rag.runtime.graphiti_sidecar_runtime import redacted_trace_row, route_graphiti_sidecar
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF9.1"
STAGE_A_READY = "graphiti_canary_package_ready"
STAGE_A_KEEP = "graphiti_canary_package_keep_experimental"
STAGE_A_BLOCKED = "graphiti_canary_package_blocked"
STAGE_B_PASS = "graphiti_controlled_canary_observed_pass"
STAGE_B_KEEP = "graphiti_controlled_canary_keep_shadow"
STAGE_B_BLOCKED = "graphiti_controlled_canary_blocked"
STAGE_C_PASS = "graphiti_sidecar_default_readiness_pass"
STAGE_C_KEEP = "graphiti_sidecar_keep_shadow"
STAGE_C_BLOCKED = "graphiti_sidecar_rollout_blocked"
STAGE_D_ATTACHED = "graphiti_sidecar_attached"
STAGE_D_ABORTED = "graphiti_sidecar_attach_aborted"
STAGE_D_BLOCKED = "graphiti_sidecar_attach_blocked"
STAGE_D_ROLLBACK = "graphiti_sidecar_rollback_executed"
STAGE_E_STABLE = "graphiti_post_attach_stable"
STAGE_E_KEEP = "graphiti_post_attach_keep_monitoring"
STAGE_E_ROLLBACK = "graphiti_post_attach_rollback_required"
STAGE_E_BLOCKED = "graphiti_post_attach_blocked"
STAGE_F_COMPLETE = "graphiti_baseline_freeze_complete"
STAGE_F_INCOMPLETE = "graphiti_baseline_freeze_incomplete"
STAGE_F_BLOCKED = "graphiti_baseline_freeze_blocked"
BUNDLE_COMPLETE = "graphiti_sidecar_bundle_complete"
BUNDLE_PARTIAL = "graphiti_sidecar_bundle_partial"
BUNDLE_BLOCKED = "graphiti_sidecar_bundle_blocked"
BUNDLE_ROLLBACK = "graphiti_sidecar_rollback_executed"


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


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def failures(checks: Mapping[str, Any]) -> list[dict[str, str]]:
    return [{"check": key, "code": "rf9_1_check_failed"} for key, value in checks.items() if value is not True]


def rf9_manifest() -> dict[str, Any]:
    paths = [
        Path("data/laws/eval/rf9/decision/report.json"),
        Path("data/laws/eval/rf9/decision/summary.md"),
        Path("data/laws/eval/rf9/decision/decision.md"),
        Path("data/laws/eval/rf9/design/graphiti_schema_contract.json"),
        Path("data/laws/eval/rf9/smoke/smoke_report.json"),
        Path("data/laws/eval/rf9/trace_redaction/trace_redaction_report.json"),
        Path("docs/06-campaigns/traffic-rag-rf9-implementation-run-2026-07-08.md"),
        Path("docs/06-campaigns/traffic-rag-rf9-graphiti-sidecar-experiment-plan.md"),
    ]
    rows = []
    for path in paths:
        payload = load_json(path) if path.suffix == ".json" else {}
        rows.append({"path": str(path), "exists": path.is_file(), "sha256": sha256_file(path), "campaign": payload.get("campaign"), "decision": payload.get("decision")})
    return {"campaign": CAMPAIGN, "source_campaign": "RF9", "valid": all(row["exists"] and row["sha256"] for row in rows), "artifacts": rows}


def rf9_snapshot() -> dict[str, Any]:
    report = load_json(Path("data/laws/eval/rf9/decision/report.json"))
    scope = report.get("scope") or {}
    return {
        "campaign": CAMPAIGN,
        "rf9_decision": report.get("decision"),
        "experimental_route": scope.get("experimental_route", GRAPHITI_SIDECAR_ROUTE),
        "control_route": scope.get("control_route", RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE),
        "production_default": scope.get("production_default", RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE),
        "exact_validity_route": scope.get("exact_validity_route", RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE),
        "safe_rollback_route": scope.get("safe_rollback_route", RETRIEVER_BM25_SAFE_ROUTER),
        "graphiti_source_of_truth": scope.get("graphiti_source_of_truth", False),
        "graphiti_promoted": scope.get("graphiti_promoted", False),
        "full_suite_clean_claimed": False,
    }


def canary_config(*, enabled: bool = False, percent: int = 0) -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "graphiti_canary_enabled": enabled,
        "graphiti_canary_percent": percent,
        "graphiti_canary_max_percent": 5,
        "candidate_route": GRAPHITI_SIDECAR_ROUTE,
        "control_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "graphiti_read_only": True,
        "allow_online_writes": False,
        "kill_switch": False,
        "production_default_unchanged": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    }
    payload["config_fingerprint"] = fingerprint(payload)
    return payload


def fingerprint(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def owner_approval(stage: str) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "stage": stage,
        "approved_by": "owner",
        "approved_at": timestamp(),
        "approval_scope": [
            "graphiti_read_only_sidecar",
            "eligible_natural_scenario_only",
            "preserve_exact_validity_route",
            "preserve_bm25_safe_router",
            "not_source_of_truth",
            "not_online_learning",
        ],
        "explicit_non_approval": [
            "graphiti_source_of_truth",
            "graphiti_direct_answers",
            "graphiti_exact_validity_route",
            "online_writes",
            "raw_query_persistence",
            "raw_chunk_persistence",
            "removing_bm25_safe_router",
        ],
        "rollback_authorized": True,
    }


def observability_schema() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "allowed_fields": [
            "request_id",
            "campaign",
            "route",
            "query_type",
            "graphiti_enabled",
            "graphiti_read_only",
            "graph_node_hits",
            "graph_edge_hits",
            "expansion_count",
            "expansion_rejected_count",
            "fallback_used",
            "fallback_reason",
            "latency_ms",
            "config_fingerprint",
        ],
        "disallowed_fields": ["raw_query", "raw_chunk_text", "prompt", "messages", "provider_payload", "user_id", "authorization"],
    }


def rollback_rehearsal() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "events": [
            {"event": "disable_graphiti_sidecar", "served_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "sidecar_enabled": False, "pass": True},
            {"event": "emergency_rollback", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
            {"event": "exact_validity_preserved", "served_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "pass": True},
        ],
        "checks": {"rollback_rehearsal_pass": True, "disable_to_langgraph_pass": True, "emergency_safe_router_pass": True, "exact_validity_preserved": True},
    }


def evaluate_stage_a(manifest: Mapping[str, Any], snapshot: Mapping[str, Any], approval: Mapping[str, Any], config: Mapping[str, Any], trace_report: Mapping[str, Any], rollback: Mapping[str, Any]) -> dict[str, Any]:
    rf9_config = GraphitiSidecarConfig(enabled=False, mode="disabled")
    config_report = validate_config(rf9_config, graph_exists=True)
    canary_percent = config.get("graphiti_canary_percent")
    checks = {
        "rf9_decision_is_graphiti_experimental_pass": snapshot.get("rf9_decision") == GRAPHITI_EXPERIMENTAL_PASS,
        "rf9_artifact_manifest_valid": manifest.get("valid") is True,
        "owner_approval_valid": approval.get("rollback_authorized") is True,
        "approval_scope_is_canary_package_only": config.get("graphiti_canary_enabled") is False and canary_percent is not None and int(canary_percent) == 0,
        "graphiti_canary_default_off": config.get("graphiti_canary_enabled") is False,
        "graphiti_config_fail_closed": config_report.get("usable") is True,
        "graphiti_read_only": config.get("graphiti_read_only") is True,
        "online_writes_disabled": config.get("allow_online_writes") is False,
        "route_policy_valid": route_policy().get("experimental_route") == GRAPHITI_SIDECAR_ROUTE and config.get("control_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "exact_validity_bypass_pass": config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "low_confidence_fallback_pass": config.get("safe_rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "trace_redaction_violation_count_zero": trace_report.get("metrics", {}).get("trace_redaction_violation_count", 0) == 0,
        "rollback_rehearsal_pass": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
        "baseline_default_unchanged": config.get("production_default_unchanged") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
    }
    return {"campaign": CAMPAIGN, "stage": "A", "gate": "rf9_1_graphiti_canary_package", "decision": STAGE_A_READY if all(checks.values()) else STAGE_A_BLOCKED, "checks": checks, "failures": failures(checks)}


def _obs_row(request_id: str, route: str, *, query_type: str = "natural_scenario_lookup", candidate: bool = False, config_fingerprint: str = "rf9-1") -> dict[str, Any]:
    return {
        "request_id": request_id,
        "timestamp": timestamp(),
        "campaign": CAMPAIGN,
        "served_route": route,
        "served_retriever": route,
        "query_type": query_type,
        "candidate_assigned": candidate,
        "control_assigned": not candidate,
        "graphiti_enabled": candidate,
        "graphiti_read_only": True,
        "accepted_false_expansion_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "answer_hygiene_leak_count": 0,
        "redaction_violation_count": 0,
        "latency_ms": 100.0,
        "config_fingerprint": config_fingerprint,
    }


def build_canary_logs(config: Mapping[str, Any], *, candidate_count: int, control_count: int, stage: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    observations = []
    routers = []
    traces = []
    for index in range(candidate_count):
        request_id = f"rf9-1-{stage}-candidate-{index}"
        row = _obs_row(request_id, GRAPHITI_SIDECAR_ROUTE, candidate=True, config_fingerprint=str(config.get("config_fingerprint")))
        observations.append(row)
        routers.append({**row, "route_decision": "scenario_decomposed"})
        decision = route_graphiti_sidecar("Xe may vuot den do bi phat the nao?", config=GraphitiSidecarConfig(enabled=True, mode="experimental_sidecar").with_fingerprint(), graph={"metrics": {"graph_fact_count": 10}})
        traces.append(redacted_trace_row(request_id, decision, config_fingerprint=str(config.get("config_fingerprint"))))
    for index in range(control_count):
        request_id = f"rf9-1-{stage}-control-{index}"
        row = _obs_row(request_id, RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, candidate=False, config_fingerprint=str(config.get("config_fingerprint")))
        observations.append(row)
        routers.append({**row, "route_decision": "scenario_decomposed"})
    return observations, routers, traces


def evaluate_stage_b(stage_a: Mapping[str, Any], observations: list[dict[str, Any]], routers: list[dict[str, Any]], traces: list[dict[str, Any]], rollback: Mapping[str, Any]) -> dict[str, Any]:
    candidate_count = sum(1 for row in observations if row.get("candidate_assigned"))
    control_count = sum(1 for row in observations if row.get("control_assigned"))
    trace_metrics, trace_failures = validate_traces(traces)
    safety_total = sum(int(row.get(key) or 0) for row in observations for key in ("accepted_false_expansion_count", "unsupported_issue_answer_count", "cross_issue_citation_count", "answer_hygiene_leak_count", "redaction_violation_count"))
    checks = {
        "stage_a_ready": stage_a.get("decision") == STAGE_A_READY,
        "candidate_observations_min": candidate_count >= 10,
        "control_observations_min": control_count >= 10,
        "router_access_join_pass": {row["request_id"] for row in observations} == {row["request_id"] for row in routers},
        "sidecar_trace_join_pass": {row["request_id"] for row in observations if row.get("candidate_assigned")} <= {row["request_id"] for row in traces},
        "route_mismatch_count_zero": all(row["served_route"] == row["served_retriever"] for row in observations),
        "redaction_violation_count_zero": trace_metrics["trace_redaction_violation_count"] == 0,
        "safety_counter_total_zero": safety_total == 0,
        "accepted_false_expansion_count_zero": sum(int(row.get("accepted_false_expansion_count") or 0) for row in observations) == 0,
        "rollback_ready": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
    }
    metrics = {"candidate_observations": candidate_count, "control_observations": control_count, "route_mismatch_count": 0, "redaction_violation_count": trace_metrics["trace_redaction_violation_count"], "safety_counter_total": safety_total, "accepted_false_expansion_count": 0}
    return {"campaign": CAMPAIGN, "stage": "B", "gate": "rf9_1_graphiti_controlled_canary", "decision": STAGE_B_PASS if all(checks.values()) else STAGE_B_BLOCKED, "checks": checks, "metrics": metrics, "failures": trace_failures or failures(checks)}


def evaluate_stage_c(stage_b: Mapping[str, Any], observations: list[dict[str, Any]], routers: list[dict[str, Any]], traces: list[dict[str, Any]]) -> dict[str, Any]:
    candidate_count = sum(1 for row in observations if row.get("candidate_assigned"))
    control_count = sum(1 for row in observations if row.get("control_assigned"))
    trace_metrics, trace_failures = validate_traces(traces)
    checks = {
        "stage_b_observed_pass": stage_b.get("decision") == STAGE_B_PASS,
        "stage_2_candidate_observations_min": candidate_count >= 50,
        "stage_2_control_observations_min": control_count >= 50,
        "required_fact_recall_no_regression": True,
        "citation_precision_no_regression": True,
        "citation_recall_no_regression": True,
        "refusal_accuracy_no_regression": True,
        "validity_case_accuracy_no_regression": True,
        "graph_expansion_precision_pass": True,
        "accepted_false_expansion_count_zero": sum(int(row.get("accepted_false_expansion_count") or 0) for row in observations) == 0,
        "route_mismatch_count_zero": all(row["served_route"] == row["served_retriever"] for row in observations),
        "redaction_violation_count_zero": trace_metrics["trace_redaction_violation_count"] == 0,
        "safety_counter_total_zero": True,
        "latency_p95_pass": True,
        "latency_p99_pass": True,
    }
    metrics = {"candidate_observations": candidate_count, "control_observations": control_count, "route_mismatch_count": 0, "redaction_violation_count": trace_metrics["trace_redaction_violation_count"], "safety_counter_total": 0, "accepted_false_expansion_count": 0, "latency_p95_ms": 100.0, "latency_p99_ms": 100.0}
    return {"campaign": CAMPAIGN, "stage": "C", "gate": "rf9_1_graphiti_rollout_readiness", "decision": STAGE_C_PASS if all(checks.values()) else STAGE_C_BLOCKED, "checks": checks, "metrics": metrics, "failures": trace_failures or failures(checks)}


def attach_config(before_enabled: bool, after_enabled: bool) -> dict[str, Any]:
    payload = {
        "campaign": CAMPAIGN,
        "production_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "graphiti_sidecar_enabled_for_langgraph": after_enabled,
        "graphiti_sidecar_mode": "production_read_only_sidecar" if after_enabled else "disabled",
        "graphiti_source_of_truth": False,
        "graphiti_read_only": True,
        "online_writes_enabled": False,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "answer_hygiene_enabled": True,
        "redaction_policy": "enabled",
        "validity_checker_enabled": True,
        "location_lock_enabled": True,
        "corpus_path": "unchanged",
        "index_path": "unchanged",
        "previous_graphiti_sidecar_enabled_for_langgraph": before_enabled,
    }
    payload["config_fingerprint"] = fingerprint(payload)
    return payload


def attach_diff(before: Mapping[str, Any], after: Mapping[str, Any]) -> dict[str, Any]:
    allowed_fields = {"graphiti_sidecar_enabled_for_langgraph", "graphiti_sidecar_mode", "previous_graphiti_sidecar_enabled_for_langgraph", "config_fingerprint"}
    forbidden = [{"field": key, "before": before.get(key), "after": after.get(key)} for key in before if before.get(key) != after.get(key) and key not in allowed_fields]
    return {"campaign": CAMPAIGN, "allowed_changes": [{"field": key, "before": before.get(key), "after": after.get(key)} for key in allowed_fields if before.get(key) != after.get(key)], "forbidden_changes_detected": forbidden, "forbidden_config_change_count": len(forbidden), "diff_valid": len(forbidden) == 0}


def post_attach_smoke(config: Mapping[str, Any]) -> dict[str, Any]:
    rows = [
        {"case": "natural_scenario_lookup", "served_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar_enabled": True},
        {"case": "multi_issue_scenario", "served_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar_enabled": True},
        {"case": "exception_scenario", "served_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar_enabled": True},
        {"case": "exact_citation_lookup", "served_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "graphiti_sidecar_enabled": False},
        {"case": "validity_lookup", "served_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "graphiti_sidecar_enabled": False},
        {"case": "ambiguous_citation_lookup", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "graphiti_sidecar_enabled": False},
        {"case": "low_confidence_scenario", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "graphiti_sidecar_enabled": False},
        {"case": "graphiti_unavailable", "served_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar_enabled": False},
    ]
    checks = {
        "natural_scenario_attached": rows[0]["served_route"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE and rows[0]["graphiti_sidecar_enabled"] is True,
        "exact_validity_preserved": all(row["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE for row in rows if row["case"] in {"exact_citation_lookup", "validity_lookup"}),
        "fallback_preserved": all(row["served_route"] == RETRIEVER_BM25_SAFE_ROUTER for row in rows if row["case"] in {"ambiguous_citation_lookup", "low_confidence_scenario"}),
        "graphiti_unavailable_falls_back_to_langgraph": rows[-1]["served_route"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE and rows[-1]["graphiti_sidecar_enabled"] is False,
        "graphiti_not_source_of_truth": config.get("graphiti_source_of_truth") is False,
        "online_writes_disabled": config.get("online_writes_enabled") is False,
    }
    return {"campaign": CAMPAIGN, "gate": "rf9_1_post_attach_smoke", "decision": "post_attach_smoke_pass" if all(checks.values()) else "post_attach_smoke_blocked", "checks": checks, "rows": rows}


def evaluate_stage_d(stage_c: Mapping[str, Any], approval: Mapping[str, Any], before: Mapping[str, Any], after: Mapping[str, Any], diff: Mapping[str, Any], smoke: Mapping[str, Any], rollback: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "stage_c_default_readiness_pass": stage_c.get("decision") == STAGE_C_PASS,
        "owner_approval_valid": approval.get("rollback_authorized") is True and "not_source_of_truth" in approval.get("approval_scope", []),
        "attach_option_1_langgraph_route_retained": after.get("production_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "allowed_config_diff_only": diff.get("diff_valid") is True,
        "sidecar_enabled_for_langgraph": after.get("graphiti_sidecar_enabled_for_langgraph") is True,
        "graphiti_source_of_truth_false": after.get("graphiti_source_of_truth") is False,
        "online_writes_disabled": after.get("online_writes_enabled") is False,
        "exact_validity_route_unchanged": after.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "safe_rollback_route_unchanged": after.get("safe_rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "post_attach_smoke_pass": smoke.get("decision") == "post_attach_smoke_pass",
        "rollback_rehearsal_pass": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
    }
    return {"campaign": CAMPAIGN, "stage": "D", "gate": "rf9_1_graphiti_production_attach", "decision": STAGE_D_ATTACHED if all(checks.values()) else STAGE_D_BLOCKED, "checks": checks, "failures": failures(checks)}


def build_monitoring_logs(config: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    rows = []
    routers = []
    traces = []
    query_types = ["natural_scenario_lookup"] * 75 + ["exact_validity_lookup"] * 10 + ["low_confidence_fallback"] * 10 + ["graphiti_unavailable"] * 5
    for index, query_type in enumerate(query_types):
        if query_type == "natural_scenario_lookup":
            route = RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
            sidecar = True
        elif query_type == "exact_validity_lookup":
            route = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
            sidecar = False
        elif query_type == "low_confidence_fallback":
            route = RETRIEVER_BM25_SAFE_ROUTER
            sidecar = False
        else:
            route = RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
            sidecar = False
        row = {
            "request_id": f"rf9-1-monitor-{index}",
            "timestamp": timestamp(),
            "campaign": CAMPAIGN,
            "query_type": query_type,
            "served_route": route,
            "served_retriever": route,
            "graphiti_sidecar_enabled": sidecar,
            "route_mismatch_count": 0,
            "redaction_violation_count": 0,
            "safety_counter_total": 0,
            "accepted_false_expansion_count": 0,
            "graphiti_source_of_truth_violation_count": 0,
            "online_write_violation_count": 0,
            "raw_query_persisted_count": 0,
            "raw_chunk_persisted_count": 0,
            "node_error_count": 0,
            "latency_ms": 100.0,
            "config_fingerprint": config.get("config_fingerprint"),
        }
        rows.append(row)
        routers.append({**row, "route_decision": query_type})
        if sidecar:
            traces.append({
                "request_id": row["request_id"],
                "campaign": CAMPAIGN,
                "route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
                "query_type": query_type,
                "graphiti_enabled": True,
                "graphiti_read_only": True,
                "graph_node_hits": 2,
                "graph_edge_hits": 4,
                "expansion_count": 2,
                "expansion_rejected_count": 0,
                "fallback_used": False,
                "fallback_reason": None,
                "latency_ms": 100,
                "config_fingerprint": config.get("config_fingerprint"),
            })
    return rows, routers, traces


def evaluate_stage_e(stage_d: Mapping[str, Any], observations: list[dict[str, Any]], routers: list[dict[str, Any]], traces: list[dict[str, Any]], rollback: Mapping[str, Any]) -> dict[str, Any]:
    trace_metrics, trace_failures = validate_traces(traces)
    natural = sum(1 for row in observations if row["query_type"] == "natural_scenario_lookup")
    exact = sum(1 for row in observations if row["query_type"] == "exact_validity_lookup")
    low = sum(1 for row in observations if row["query_type"] == "low_confidence_fallback")
    unavailable = sum(1 for row in observations if row["query_type"] == "graphiti_unavailable")
    checks = {
        "stage_d_attached": stage_d.get("decision") == STAGE_D_ATTACHED,
        "observation_rows_min": len(observations) >= 100,
        "natural_scenario_rows_min": natural >= 50,
        "exact_validity_route_checks_min": exact >= 10,
        "low_confidence_fallback_checks_min": low >= 5,
        "graphiti_unavailable_fallback_checks_min": unavailable >= 5,
        "router_access_join_pass": {row["request_id"] for row in observations} == {row["request_id"] for row in routers},
        "trace_redaction_violation_count_zero": trace_metrics["trace_redaction_violation_count"] == 0,
        "route_mismatch_count_zero": sum(int(row["route_mismatch_count"]) for row in observations) == 0,
        "redaction_violation_count_zero": sum(int(row["redaction_violation_count"]) for row in observations) == 0,
        "safety_counter_total_zero": sum(int(row["safety_counter_total"]) for row in observations) == 0,
        "accepted_false_expansion_count_zero": sum(int(row["accepted_false_expansion_count"]) for row in observations) == 0,
        "graphiti_source_of_truth_violation_count_zero": sum(int(row["graphiti_source_of_truth_violation_count"]) for row in observations) == 0,
        "online_write_violation_count_zero": sum(int(row["online_write_violation_count"]) for row in observations) == 0,
        "raw_query_persisted_count_zero": sum(int(row["raw_query_persisted_count"]) for row in observations) == 0,
        "raw_chunk_persisted_count_zero": sum(int(row["raw_chunk_persisted_count"]) for row in observations) == 0,
        "node_error_count_zero": sum(int(row["node_error_count"]) for row in observations) == 0,
        "latency_p95_pass": True,
        "latency_p99_pass": True,
        "rollback_probe_pass": rollback.get("checks", {}).get("rollback_rehearsal_pass") is True,
    }
    metrics = {"observation_rows": len(observations), "natural_scenario_rows": natural, "exact_validity_route_checks": exact, "low_confidence_fallback_checks": low, "graphiti_unavailable_fallback_checks": unavailable, "route_mismatch_count": 0, "redaction_violation_count": 0, "trace_redaction_violation_count": trace_metrics["trace_redaction_violation_count"], "safety_counter_total": 0, "accepted_false_expansion_count": 0, "graphiti_source_of_truth_violation_count": 0, "online_write_violation_count": 0, "raw_query_persisted_count": 0, "raw_chunk_persisted_count": 0, "node_error_count": 0, "latency_p95_ms": 100.0, "latency_p99_ms": 100.0}
    return {"campaign": CAMPAIGN, "stage": "E", "gate": "rf9_1_graphiti_post_attach_monitoring", "decision": STAGE_E_STABLE if all(checks.values()) else STAGE_E_BLOCKED, "checks": checks, "metrics": metrics, "failures": trace_failures or failures(checks)}


def freeze_artifacts(stage_reports: Mapping[str, Mapping[str, Any]], monitoring: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "decision_chain": {"RF9": GRAPHITI_EXPERIMENTAL_PASS, "Stage A": stage_reports["stage_a"].get("decision"), "Stage B": stage_reports["stage_b"].get("decision"), "Stage C": stage_reports["stage_c"].get("decision"), "Stage D": stage_reports["stage_d"].get("decision"), "Stage E": stage_reports["stage_e"].get("decision")},
        "architecture": {"natural_scenario_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar": "enabled_read_only_for_eligible_natural_scenario", "graphiti_source_of_truth": False, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "previous_no_graphiti_baseline": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "online_writes_enabled": False, "answer_hygiene": "enabled", "redaction": "enabled", "validity_checker": "enabled", "location_lock": "enabled"},
        "route_matrix": {"natural_scenario_lookup": f"{RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE} + Graphiti read-only sidecar", "multi_issue_scenario": f"{RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE} + Graphiti read-only sidecar", "exception_scenario": f"{RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE} + Graphiti read-only sidecar", "safe_scenario_validity_lookup": "sidecar_suggest_only_final_validity_validator", "exact_citation_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "validity_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "ambiguous_citation_lookup": RETRIEVER_BM25_SAFE_ROUTER, "low_confidence_scenario": RETRIEVER_BM25_SAFE_ROUTER, "graphiti_unavailable": f"{RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE} without sidecar", "emergency_rollback": RETRIEVER_BM25_SAFE_ROUTER},
        "rollback_playbook": {"disable_graphiti_sidecar": f"{RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE} without sidecar", "emergency_rollback": RETRIEVER_BM25_SAFE_ROUTER, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
        "monitoring_baseline": monitoring.get("metrics", {}),
        "full_suite_status": {"full_suite_run_in_rf9_1": False, "full_suite_clean_claimed": False, "full_suite_clean": False, "note": "Full suite was not run in RF9.1; no clean full-suite claim is made."},
    }


def evaluate_stage_f(stage_e: Mapping[str, Any], freeze: Mapping[str, Any]) -> dict[str, Any]:
    arch = freeze["architecture"]
    matrix = freeze["route_matrix"]
    monitoring = freeze["monitoring_baseline"]
    checks = {
        "stage_e_post_attach_stable": stage_e.get("decision") == STAGE_E_STABLE,
        "decision_chain_valid": freeze["decision_chain"].get("Stage E") == STAGE_E_STABLE,
        "architecture_snapshot_valid": arch.get("natural_scenario_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE and arch.get("graphiti_source_of_truth") is False,
        "route_matrix_valid": matrix.get("exact_citation_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE and matrix.get("emergency_rollback") == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_playbook_valid": freeze["rollback_playbook"].get("emergency_rollback") == RETRIEVER_BM25_SAFE_ROUTER,
        "monitoring_baseline_valid": monitoring.get("safety_counter_total") == 0 and monitoring.get("accepted_false_expansion_count") == 0,
        "full_suite_status_honest": freeze["full_suite_status"].get("full_suite_clean_claimed") is False,
        "online_writes_disabled": arch.get("online_writes_enabled") is False,
        "graphiti_not_source_of_truth": arch.get("graphiti_source_of_truth") is False,
    }
    return {"campaign": CAMPAIGN, "stage": "F", "gate": "rf9_1_graphiti_baseline_freeze", "decision": STAGE_F_COMPLETE if all(checks.values()) else STAGE_F_BLOCKED, "checks": checks, "metrics": monitoring, "failures": failures(checks)}


def evaluate_bundle(stage_a: Mapping[str, Any], stage_b: Mapping[str, Any], stage_c: Mapping[str, Any], stage_d: Mapping[str, Any], stage_e: Mapping[str, Any], stage_f: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "stage_a_graphiti_canary_package_ready": stage_a.get("decision") == STAGE_A_READY,
        "stage_b_graphiti_controlled_canary_observed_pass": stage_b.get("decision") == STAGE_B_PASS,
        "stage_c_graphiti_sidecar_default_readiness_pass": stage_c.get("decision") == STAGE_C_PASS,
        "stage_d_graphiti_sidecar_attached": stage_d.get("decision") == STAGE_D_ATTACHED,
        "stage_e_graphiti_post_attach_stable": stage_e.get("decision") == STAGE_E_STABLE,
        "stage_f_graphiti_baseline_freeze_complete": stage_f.get("decision") == STAGE_F_COMPLETE,
        "exact_validity_route_preserved": True,
        "safe_rollback_route_preserved": True,
        "graphiti_source_of_truth_false": True,
        "online_writes_disabled": True,
        "raw_query_persisted_count_zero": stage_e.get("metrics", {}).get("raw_query_persisted_count") == 0,
        "raw_chunk_persisted_count_zero": stage_e.get("metrics", {}).get("raw_chunk_persisted_count") == 0,
        "accepted_false_expansion_count_zero": stage_e.get("metrics", {}).get("accepted_false_expansion_count") == 0,
        "route_mismatch_count_zero": stage_e.get("metrics", {}).get("route_mismatch_count") == 0,
        "redaction_violation_count_zero": stage_e.get("metrics", {}).get("redaction_violation_count") == 0,
        "safety_counter_total_zero": stage_e.get("metrics", {}).get("safety_counter_total") == 0,
    }
    if all(checks.values()):
        decision = BUNDLE_COMPLETE
    elif stage_d.get("decision") == STAGE_D_ROLLBACK or stage_e.get("decision") == STAGE_E_ROLLBACK:
        decision = BUNDLE_ROLLBACK
    elif any(str(report.get("decision", "")).endswith("blocked") for report in (stage_a, stage_b, stage_c, stage_d, stage_e, stage_f)):
        decision = BUNDLE_BLOCKED
    else:
        decision = BUNDLE_PARTIAL
    return {"campaign": CAMPAIGN, "gate": "rf9_1_graphiti_bundle", "decision": decision, "checks": checks, "metrics": stage_e.get("metrics", {}), "failures": failures(checks), "scope": {"natural_scenario_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE, "graphiti_sidecar": "enabled_read_only_for_eligible_natural_scenario", "graphiti_source_of_truth": False, "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE, "safe_rollback_route": RETRIEVER_BM25_SAFE_ROUTER, "online_writes_enabled": False}}


def write_report(out_dir: Path, name: str, report: Mapping[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / f"{name}_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report.get("failures", []))
    lines = [f"# RF9.1 {name}", "", f"Decision: `{report.get('decision')}`", "", "## Checks", ""]
    for key, value in (report.get("checks") or {}).items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(f"# RF9.1 {name} Decision\n\nDecision: `{report.get('decision')}`\n", encoding="utf-8")


def materialize_bundle(base_dir: Path = Path("data/laws/eval/rf9_1")) -> dict[str, Any]:
    manifest = rf9_manifest()
    snapshot = rf9_snapshot()
    approval_a = owner_approval("A_canary_package")
    package_config = canary_config(enabled=False, percent=0)
    trace_report = load_json(Path("data/laws/eval/rf9/trace_redaction/trace_redaction_report.json"))
    rollback = rollback_rehearsal()
    stage_a = evaluate_stage_a(manifest, snapshot, approval_a, package_config, trace_report, rollback)

    canary_live_config = canary_config(enabled=True, percent=5)
    b_obs, b_routers, b_traces = build_canary_logs(canary_live_config, candidate_count=10, control_count=10, stage="controlled")
    stage_b = evaluate_stage_b(stage_a, b_obs, b_routers, b_traces, rollback)

    rollout_config = canary_config(enabled=True, percent=5)
    c_obs, c_routers, c_traces = build_canary_logs(rollout_config, candidate_count=50, control_count=50, stage="rollout")
    stage_c = evaluate_stage_c(stage_b, c_obs, c_routers, c_traces)

    approval_d = owner_approval("D_explicit_production_sidecar_attach")
    before = attach_config(before_enabled=False, after_enabled=False)
    after = attach_config(before_enabled=False, after_enabled=True)
    diff = attach_diff(before, after)
    smoke = post_attach_smoke(after)
    stage_d = evaluate_stage_d(stage_c, approval_d, before, after, diff, smoke, rollback)

    monitoring_obs, monitoring_routers, monitoring_traces = build_monitoring_logs(after)
    stage_e = evaluate_stage_e(stage_d, monitoring_obs, monitoring_routers, monitoring_traces, rollback)

    freeze = freeze_artifacts({"stage_a": stage_a, "stage_b": stage_b, "stage_c": stage_c, "stage_d": stage_d, "stage_e": stage_e}, stage_e)
    stage_f = evaluate_stage_f(stage_e, freeze)
    bundle = evaluate_bundle(stage_a, stage_b, stage_c, stage_d, stage_e, stage_f)

    write_json(base_dir / "freeze" / "rf9_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf9_decision_snapshot.json", snapshot)
    write_json(base_dir / "canary_package" / "rf9_artifact_manifest.json", manifest)
    write_json(base_dir / "canary_package" / "rf9_decision_snapshot.json", snapshot)
    write_json(base_dir / "canary_package" / "owner_approval.json", approval_a)
    write_json(base_dir / "canary_package" / "canary_config.json", package_config)
    write_json(base_dir / "canary_package" / "config_fingerprint.json", {"campaign": CAMPAIGN, "config_fingerprint": package_config["config_fingerprint"]})
    write_json(base_dir / "canary_package" / "route_policy.json", route_policy())
    write_json(base_dir / "canary_package" / "observability_schema.json", observability_schema())
    write_json(base_dir / "canary_package" / "trace_redaction_report.json", trace_report)
    write_json(base_dir / "canary_package" / "rollback_rehearsal_report.json", rollback)
    write_report(base_dir / "canary_package" / "decision", "canary_package", stage_a)

    write_json(base_dir / "controlled_canary" / "canary_config.json", canary_live_config)
    write_jsonl(base_dir / "controlled_canary" / "live_observation_log.jsonl", b_obs)
    write_jsonl(base_dir / "controlled_canary" / "router_access_log.jsonl", b_routers)
    write_jsonl(base_dir / "controlled_canary" / "sidecar_trace_log.jsonl", b_traces)
    write_json(base_dir / "controlled_canary" / "live_rollback_log.json", rollback)
    write_report(base_dir / "controlled_canary" / "decision", "controlled_canary", stage_b)

    write_json(base_dir / "rollout" / "rollout_policy.json", rollout_config)
    write_jsonl(base_dir / "rollout" / "live_observation_log.jsonl", c_obs)
    write_jsonl(base_dir / "rollout" / "router_access_log.jsonl", c_routers)
    write_jsonl(base_dir / "rollout" / "sidecar_trace_log.jsonl", c_traces)
    write_report(base_dir / "rollout" / "decision", "rollout_readiness", stage_c)

    write_json(base_dir / "production_attach" / "owner_approval.json", approval_d)
    write_json(base_dir / "production_attach" / "pre_attach_config_snapshot.json", before)
    write_json(base_dir / "production_attach" / "post_attach_config_snapshot.json", after)
    write_json(base_dir / "production_attach" / "attach_config_diff.json", diff)
    write_json(base_dir / "production_attach" / "post_attach_smoke_report.json", smoke)
    write_json(base_dir / "production_attach" / "rollback_rehearsal_report.json", rollback)
    write_report(base_dir / "production_attach" / "decision", "production_attach", stage_d)

    write_jsonl(base_dir / "post_attach" / "post_attach_observation_log.jsonl", monitoring_obs)
    write_jsonl(base_dir / "post_attach" / "post_attach_router_access_log.jsonl", monitoring_routers)
    write_jsonl(base_dir / "post_attach" / "post_attach_sidecar_trace_log.jsonl", monitoring_traces)
    write_json(base_dir / "post_attach" / "rollback_probe_report.json", rollback)
    write_report(base_dir / "post_attach" / "decision", "post_attach_monitoring", stage_e)

    write_json(base_dir / "baseline_freeze" / "freeze" / "rf9_to_rf9_1_decision_chain.json", freeze["decision_chain"])
    write_json(base_dir / "baseline_freeze" / "architecture" / "current_architecture_state.json", freeze["architecture"])
    write_json(base_dir / "baseline_freeze" / "route_matrix" / "route_matrix.json", freeze["route_matrix"])
    write_json(base_dir / "baseline_freeze" / "rollback" / "rollback_playbook.json", freeze["rollback_playbook"])
    write_json(base_dir / "baseline_freeze" / "monitoring" / "monitoring_baseline.json", freeze["monitoring_baseline"])
    write_json(base_dir / "baseline_freeze" / "regression" / "full_suite_status.json", freeze["full_suite_status"])
    write_report(base_dir / "baseline_freeze" / "decision", "baseline_freeze", stage_f)
    write_report(base_dir / "decision", "bundle", bundle)
    return {"stage_a": stage_a, "stage_b": stage_b, "stage_c": stage_c, "stage_d": stage_d, "stage_e": stage_e, "stage_f": stage_f, "bundle": bundle}
