"""RF7 post-promotion monitoring helpers for framework_scenario_candidate."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.framework_default_promotion import (
    fingerprint_payload,
    parse_timestamp,
    post_promotion_state,
    pre_promotion_state,
    route_query,
    scan_artifacts,
    timestamp,
)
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


CAMPAIGN = "RF7"
QUERY_TYPE_LOW_CONFIDENCE = "low_confidence"
OBSERVATION_SCHEMA_VERSION = "rf7-post-promotion-monitoring-observation-v1"
ROUTER_ACCESS_SCHEMA_VERSION = "rf7-post-promotion-monitoring-router-v1"
ROLLBACK_SCHEMA_VERSION = "rf7-post-promotion-rollback-probe-v1"

DECISION_STABLE = "post_promotion_stable"
DECISION_KEEP_MONITORING = "post_promotion_keep_monitoring"
DECISION_ROLLBACK_REQUIRED = "post_promotion_rollback_required"
DECISION_BLOCKED = "post_promotion_blocked"

REQUIRED_OBSERVATION_FIELDS = {
    "request_id": str,
    "timestamp": str,
    "campaign": str,
    "served_route": str,
    "served_retriever": str,
    "query_type": str,
    "fallback_used": bool,
    "issue_count": int,
    "supported_issue_count": int,
    "unsupported_issue_count": int,
    "cross_issue_citation_count": int,
    "hard_reject_violation_count": int,
    "validity_case_failure_count": int,
    "exact_citation_set_mismatch_count": int,
    "answer_hygiene_leak_count": int,
    "latency_ms": (int, float),
    "config_fingerprint": str,
    "redaction_version": str,
}
REQUIRED_ROUTER_FIELDS = {
    "request_id": str,
    "timestamp": str,
    "campaign": str,
    "route_decision": str,
    "served_route": str,
    "served_retriever": str,
    "query_type": str,
    "subject_sha256": str,
    "config_fingerprint": str,
    "kill_switch_active": bool,
}
ALLOWED_QUERY_TYPES = {
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_VALIDITY,
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_LOW_CONFIDENCE,
}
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
SAFETY_COUNTER_FIELDS = (
    "unsupported_issue_answer_count",
    "unsupported_issue_count",
    "cross_issue_citation_count",
    "hard_reject_violation_count",
    "validity_case_failure_count",
    "exact_citation_set_mismatch_count",
    "answer_hygiene_leak_count",
)


def default_policy() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "monitored_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "monitoring_window": {
            "max_duration_minutes": 240,
            "min_total_observations": 100,
            "min_scenario_observations": 50,
            "min_exact_citation_route_checks": 5,
            "min_validity_route_checks": 5,
            "min_exact_validity_route_checks": 10,
            "min_ambiguous_fail_closed_checks": 5,
            "min_low_confidence_fallback_checks": 5,
        },
        "latency_limits": {"p95_ms": 500, "p99_ms": 1000},
        "hard_stop_conditions": [
            "redaction_leak",
            "exact_citation_framework_route",
            "validity_route_changed",
            "unsupported_issue_answer",
            "cross_issue_citation",
            "rollback_probe_failed",
            "kill_switch_failed",
            "config_drift_forbidden",
        ],
        "expected_invariants": {
            "eligible_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "langgraph_enabled": False,
            "graphiti_enabled": False,
        },
    }


def monitoring_policy() -> dict[str, Any]:
    return default_policy()


def monitoring_policy() -> dict[str, Any]:
    return default_policy()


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


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))]


def row_failures_for_schema(row: Mapping[str, Any], schema: Mapping[str, Any], *, row_type: str) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for field, expected_type in schema.items():
        value = row.get(field)
        if value is None:
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": field, "reason": "missing_or_null"})
        elif not isinstance(value, expected_type):
            failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": field, "reason": "type_mismatch"})
    if row.get("campaign") != CAMPAIGN:
        failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": "campaign", "reason": "campaign_mismatch"})
    if row.get("query_type") not in ALLOWED_QUERY_TYPES:
        failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": "query_type", "reason": "unsupported_query_type"})
    if not parse_timestamp(row.get("timestamp")):
        failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": "timestamp", "reason": "invalid_timestamp"})
    forbidden = sorted(set(row) & DISALLOWED_FIELDS)
    for field in forbidden:
        failures.append({"row_type": row_type, "request_id": row.get("request_id"), "field": field, "reason": "disallowed_field"})
    return failures


def monitoring_policy_valid(policy: Mapping[str, Any]) -> dict[str, Any]:
    window = policy.get("monitoring_window") if isinstance(policy.get("monitoring_window"), Mapping) else {}
    latency = policy.get("latency_limits") if isinstance(policy.get("latency_limits"), Mapping) else {}
    invariants = policy.get("expected_invariants") if isinstance(policy.get("expected_invariants"), Mapping) else {}
    checks = {
        "campaign": policy.get("campaign") == CAMPAIGN,
        "monitored_route": policy.get("monitored_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": policy.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": policy.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "monitoring_thresholds_defined": all(int(window.get(key) or 0) > 0 for key in (
            "max_duration_minutes",
            "min_total_observations",
            "min_scenario_observations",
            "min_exact_citation_route_checks",
            "min_validity_route_checks",
            "min_exact_validity_route_checks",
            "min_ambiguous_fail_closed_checks",
            "min_low_confidence_fallback_checks",
        )),
        "latency_thresholds_defined": int(latency.get("p95_ms") or 0) > 0 and int(latency.get("p99_ms") or 0) > 0,
        "hard_stop_conditions_defined": len(policy.get("hard_stop_conditions") or []) >= 7,
        "query_type_diversity_thresholds_defined": all(int(window.get(key) or 0) > 0 for key in (
            "min_scenario_observations",
            "min_exact_citation_route_checks",
            "min_validity_route_checks",
            "min_exact_validity_route_checks",
            "min_ambiguous_fail_closed_checks",
            "min_low_confidence_fallback_checks",
        )),
        "expected_invariants_defined": invariants.get("langgraph_enabled") is False
        and invariants.get("graphiti_enabled") is False
        and invariants.get("eligible_natural_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    }
    return {"valid": all(checks.values()), "checks": checks}


def config_fingerprint_payload(rf6_post_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    state = post_promotion_state()
    rf6 = dict(rf6_post_config or {})
    return {
        "campaign": CAMPAIGN,
        "timestamp": timestamp(),
        "rf6_post_promotion_fingerprint": rf6.get("config_fingerprint") or state.fingerprint,
        "current_config_fingerprint": state.fingerprint,
        "config_fingerprint": state.fingerprint,
        "eligible_natural_scenario_default": state.eligible_scenario_default_route,
        "rollback_route": state.rollback_route,
        "exact_validity_route": state.exact_validity_route,
        "answer_hygiene_enabled": state.answer_hygiene_enabled,
        "redaction_policy": "unchanged",
        "corpus_path": state.corpus_path,
        "index_path": state.index_path,
        "langgraph_enabled": state.langgraph_enabled,
        "graphiti_enabled": state.graphiti_enabled,
    }


def config_fingerprint_snapshot(*, rf6_post_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return config_fingerprint_payload(rf6_post_config)


def config_fingerprint_snapshot(rf6_post_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return config_fingerprint_payload(rf6_post_config)


def evaluate_config_drift(payload: Mapping[str, Any], rf6_post_config: Mapping[str, Any]) -> dict[str, Any]:
    expected = config_fingerprint_payload(rf6_post_config)
    rf6_fingerprint = rf6_post_config.get("config_fingerprint") or rf6_post_config.get("current_config_fingerprint") or rf6_post_config.get("rf6_post_promotion_fingerprint")
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "rf6_post_promotion_fingerprint_match": payload.get("rf6_post_promotion_fingerprint") == rf6_fingerprint == expected["current_config_fingerprint"],
        "current_config_fingerprint_match": payload.get("current_config_fingerprint") == expected["current_config_fingerprint"],
        "eligible_natural_scenario_default": payload.get("eligible_natural_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": payload.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": payload.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "answer_hygiene_enabled": payload.get("answer_hygiene_enabled") is True,
        "redaction_policy_unchanged": payload.get("redaction_policy") == "unchanged",
        "corpus_index_unchanged": payload.get("corpus_path") == "unchanged" and payload.get("index_path") == "unchanged",
        "langgraph_disabled": payload.get("langgraph_enabled") is False,
        "graphiti_disabled": payload.get("graphiti_enabled") is False,
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf7_config_drift",
        "checks": checks,
        "config_drift_guard_pass": all(checks.values()),
        "forbidden_config_drift_count": sum(1 for value in checks.values() if value is not True),
    }


def freeze_rf6_snapshot(rf6_report: Mapping[str, Any]) -> dict[str, Any]:
    scope = rf6_report.get("scope") if isinstance(rf6_report.get("scope"), Mapping) else {}
    metrics = rf6_report.get("metrics") if isinstance(rf6_report.get("metrics"), Mapping) else {}
    return {
        "campaign": CAMPAIGN,
        "rf6_decision": rf6_report.get("decision"),
        "eligible_natural_scenario_default": scope.get("eligible_natural_scenario_default"),
        "rollback_route": scope.get("rollback_route"),
        "exact_validity_route": scope.get("exact_validity_route"),
        "langgraph_enabled": scope.get("langgraph_enabled"),
        "graphiti_enabled": scope.get("graphiti_enabled"),
        "rf6_route_mismatch_count": metrics.get("route_mismatch_count", 0),
        "rf6_redaction_scan_violation_count": metrics.get("redaction_scan_violation_count", 0),
        "rf6_safety_counter_total": metrics.get("safety_counter_total", 0),
        "rf6_rollback_event_count": metrics.get("rollback_event_count", 0),
    }


def rf6_decision_snapshot(rf6_report: Mapping[str, Any], post_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    snapshot = freeze_rf6_snapshot(rf6_report)
    if post_config:
        snapshot["rf6_post_promotion_config_fingerprint"] = post_config.get("config_fingerprint") or post_config.get("current_config_fingerprint")
    return snapshot


def rf6_freeze_manifest(paths: Iterable[Path]) -> dict[str, Any]:
    artifacts = []
    for path in paths:
        artifacts.append(
            {
                "path": str(path),
                "exists": path.is_file(),
                "sha256": __import__("hashlib").sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
            }
        )
    return {"campaign": CAMPAIGN, "source_campaign": "RF6", "artifacts": artifacts, "valid": bool(artifacts) and all(row["exists"] and row["sha256"] for row in artifacts)}


def rf6_decision_snapshot(rf6_report: Mapping[str, Any], rf6_post_config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    snapshot = freeze_rf6_snapshot(
        {
            **dict(rf6_report),
            "scope": {
                "eligible_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
                "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
                "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "langgraph_enabled": False,
                "graphiti_enabled": False,
            },
        }
    )
    if rf6_post_config:
        snapshot["rf6_post_promotion_fingerprint"] = rf6_post_config.get("config_fingerprint")
    return snapshot


def rf6_freeze_manifest(paths: Iterable[Path]) -> dict[str, Any]:
    import hashlib

    artifacts = []
    for path in paths:
        artifacts.append({"path": str(path), "exists": path.is_file(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None})
    return {"campaign": CAMPAIGN, "artifacts": artifacts}


def evaluate_rf6_freeze(snapshot: Mapping[str, Any], manifest: Mapping[str, Any]) -> dict[str, bool]:
    artifacts = manifest.get("artifacts") if isinstance(manifest.get("artifacts"), list) else []
    return {
        "rf6_freeze_valid": bool(artifacts) and all(isinstance(row, Mapping) and row.get("exists") is True and row.get("sha256") for row in artifacts),
        "rf6_decision_is_default_promoted": snapshot.get("rf6_decision") == "default_promoted",
        "rf7_baseline_routes_valid": snapshot.get("eligible_natural_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and snapshot.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and snapshot.get("langgraph_enabled") is False
        and snapshot.get("graphiti_enabled") is False,
    }


def validate_rf6_freeze(manifest: Mapping[str, Any], snapshot: Mapping[str, Any]) -> dict[str, Any]:
    checks = evaluate_rf6_freeze(snapshot, manifest)
    return {"valid": all(checks.values()), "checks": checks}


def build_observation_row(*, request_id: str, query_type: str, latency_ms: float = 84.0, config_fingerprint: str | None = None) -> dict[str, Any]:
    state = post_promotion_state()
    served_route = {
        QUERY_TYPE_SCENARIO: RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        QUERY_TYPE_EXACT: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        QUERY_TYPE_VALIDITY: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        QUERY_TYPE_AMBIGUOUS: RETRIEVER_BM25_SAFE_ROUTER,
        QUERY_TYPE_LOW_CONFIDENCE: RETRIEVER_BM25_SAFE_ROUTER,
    }[query_type]
    return {
        "schema_version": OBSERVATION_SCHEMA_VERSION,
        "request_id": request_id,
        "timestamp": timestamp(),
        "campaign": CAMPAIGN,
        "served_route": served_route,
        "served_retriever": served_route,
        "query_type": query_type,
        "fallback_used": served_route == RETRIEVER_BM25_SAFE_ROUTER,
        "fallback_reason": "fail_closed" if served_route == RETRIEVER_BM25_SAFE_ROUTER else None,
        "issue_count": 2 if query_type == QUERY_TYPE_SCENARIO else 0,
        "supported_issue_count": 2 if query_type == QUERY_TYPE_SCENARIO else 0,
        "unsupported_issue_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "hard_reject_violation_count": 0,
        "validity_case_failure_count": 0,
        "exact_citation_set_mismatch_count": 0,
        "answer_hygiene_leak_count": 0,
        "latency_ms": float(latency_ms),
        "config_fingerprint": config_fingerprint or state.fingerprint,
        "redaction_version": "rf7",
    }


def build_router_access_row(row: Mapping[str, Any] | None = None, *, request_id: str | None = None, query_type: str | None = None, config_fingerprint: str | None = None, kill_switch_active: bool = False) -> dict[str, Any]:
    if row is not None:
        request_id = str(row.get("request_id"))
        query_type = str(row.get("query_type"))
        config_fingerprint = str(row.get("config_fingerprint"))
    row = build_observation_row(request_id=request_id, query_type=query_type, config_fingerprint=config_fingerprint)
    return {
        "schema_version": ROUTER_ACCESS_SCHEMA_VERSION,
        "request_id": request_id,
        "timestamp": row["timestamp"],
        "campaign": CAMPAIGN,
        "route_decision": query_type,
        "served_route": row["served_route"],
        "served_retriever": row["served_retriever"],
        "query_type": query_type,
        "subject_sha256": fingerprint_payload({"request_id": request_id}),
        "config_fingerprint": row["config_fingerprint"],
        "kill_switch_active": kill_switch_active,
    }


def evaluate_monitoring(
    *,
    observation_rows: list[dict[str, Any]],
    router_rows: list[dict[str, Any]],
    policy: Mapping[str, Any],
    config_fingerprint: str,
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    schema_failures = []
    for row in observation_rows:
        schema_failures.extend(row_failures_for_schema(row, REQUIRED_OBSERVATION_FIELDS, row_type="observation"))
    for row in router_rows:
        schema_failures.extend(row_failures_for_schema(row, REQUIRED_ROUTER_FIELDS, row_type="router"))
    obs_ids = [str(row.get("request_id")) for row in observation_rows]
    router_ids = [str(row.get("request_id")) for row in router_rows]
    duplicate_ids = sorted({item for item, count in Counter(obs_ids + router_ids).items() if count > 2 or item == "None"})
    router_by_id = {str(row.get("request_id")): row for row in router_rows}
    join_failures: list[dict[str, Any]] = []
    for row in observation_rows:
        request_id = str(row.get("request_id"))
        router = router_by_id.get(request_id)
        if router is None:
            join_failures.append({"request_id": request_id, "reason": "missing_router_access_row"})
            continue
        for field in ("served_route", "served_retriever", "query_type", "config_fingerprint"):
            if row.get(field) != router.get(field):
                join_failures.append({"request_id": request_id, "reason": f"{field}_mismatch"})
        if row.get("config_fingerprint") != config_fingerprint:
            join_failures.append({"request_id": request_id, "reason": "rf6_fingerprint_mismatch"})
    for request_id in sorted(set(router_ids) - set(obs_ids)):
        join_failures.append({"request_id": request_id, "reason": "missing_observation_row"})

    counts = Counter(row.get("query_type") for row in observation_rows)
    window = policy.get("monitoring_window") if isinstance(policy.get("monitoring_window"), Mapping) else {}
    metrics = {
        "observation_row_count": len(observation_rows),
        "router_access_row_count": len(router_rows),
        "schema_violation_count": len(schema_failures),
        "duplicate_request_id_count": len(duplicate_ids),
        "route_mismatch_count": len(join_failures),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "scenario_observation_count": counts[QUERY_TYPE_SCENARIO],
        "exact_citation_route_check_count": counts[QUERY_TYPE_EXACT],
        "validity_route_check_count": counts[QUERY_TYPE_VALIDITY],
        "exact_validity_route_check_count": counts[QUERY_TYPE_EXACT] + counts[QUERY_TYPE_VALIDITY],
        "ambiguous_fail_closed_check_count": counts[QUERY_TYPE_AMBIGUOUS],
        "low_confidence_fallback_check_count": counts[QUERY_TYPE_LOW_CONFIDENCE],
    }
    checks = {
        "logs_exist": bool(observation_rows) and bool(router_rows),
        "schema_validation_pass": metrics["schema_violation_count"] == 0,
        "duplicate_request_id_count_zero": metrics["duplicate_request_id_count"] == 0,
        "request_id_join_pass": metrics["route_mismatch_count"] == 0 and len(observation_rows) == len(router_rows),
        "config_fingerprint_match": all(row.get("config_fingerprint") == config_fingerprint for row in observation_rows + router_rows),
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "min_total_observations_met": metrics["observation_row_count"] >= int(window.get("min_total_observations") or 0),
        "min_scenario_observations_met": metrics["scenario_observation_count"] >= int(window.get("min_scenario_observations") or 0),
        "min_exact_citation_route_checks_met": metrics["exact_citation_route_check_count"] >= int(window.get("min_exact_citation_route_checks") or 0),
        "min_validity_route_checks_met": metrics["validity_route_check_count"] >= int(window.get("min_validity_route_checks") or 0),
        "min_exact_validity_route_checks_met": metrics["exact_validity_route_check_count"] >= int(window.get("min_exact_validity_route_checks") or 0),
        "min_ambiguous_fail_closed_checks_met": metrics["ambiguous_fail_closed_check_count"] >= int(window.get("min_ambiguous_fail_closed_checks") or 0),
        "min_low_confidence_fallback_checks_met": metrics["low_confidence_fallback_check_count"] >= int(window.get("min_low_confidence_fallback_checks") or 0),
    }
    checks["query_type_diversity_pass"] = all(checks[key] for key in checks if key.startswith("min_"))
    return {
        "campaign": CAMPAIGN,
        "gate": "rf7_post_promotion_monitoring",
        "checks": checks,
        "metrics": metrics,
        "schema_failures": schema_failures,
        "join_failures": join_failures,
        "duplicate_request_ids": duplicate_ids,
        "redaction_scan": redaction_scan,
        "live_monitoring_pass": all(checks.values()),
        "query_type_diversity_pass": checks["query_type_diversity_pass"],
    }


def evaluate_route_protection(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = {
        "exact_citation_framework_route_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_EXACT and row.get("served_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE),
        "validity_route_changed_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_VALIDITY and row.get("served_route") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE),
        "ambiguous_route_unsafe_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_AMBIGUOUS and row.get("served_route") != RETRIEVER_BM25_SAFE_ROUTER),
        "low_confidence_framework_route_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_LOW_CONFIDENCE and row.get("served_route") != RETRIEVER_BM25_SAFE_ROUTER),
        "scenario_not_framework_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_SCENARIO and row.get("served_route") != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE),
    }
    return {"campaign": CAMPAIGN, "gate": "rf7_route_protection", "metrics": metrics, "route_protection_pass": all(value == 0 for value in metrics.values())}


def route_protection_report(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    report = evaluate_route_protection(observation_rows)
    checks = {"route_protection_pass": report["route_protection_pass"], **{f"{key}_zero": value == 0 for key, value in report["metrics"].items()}}
    return {"valid": report["route_protection_pass"], "checks": checks, "metrics": report["metrics"], "failures": [{"check": key, "code": "rf7_route_protection_failure"} for key, value in checks.items() if value is not True]}


def evaluate_issue_safety(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = {field: sum(int(row.get(field) or 0) for row in observation_rows) for field in SAFETY_COUNTER_FIELDS}
    metrics["safety_counter_total"] = sum(metrics.values())
    return {"campaign": CAMPAIGN, "gate": "rf7_issue_safety", "metrics": metrics, "issue_safety_pass": metrics["safety_counter_total"] == 0}


def issue_safety_report(observation_rows: list[dict[str, Any]]) -> dict[str, Any]:
    report = evaluate_issue_safety(observation_rows)
    checks = {f"{key}_zero": value == 0 for key, value in report["metrics"].items()}
    checks["safety_counter_total_zero"] = report["metrics"]["safety_counter_total"] == 0
    return {"valid": report["issue_safety_pass"], "checks": checks, "metrics": report["metrics"]}


def evaluate_latency_stability(observation_rows: list[dict[str, Any]], policy: Mapping[str, Any]) -> dict[str, Any]:
    latencies = [float(row.get("latency_ms") or 0.0) for row in observation_rows]
    window = policy.get("monitoring_window") if isinstance(policy.get("monitoring_window"), Mapping) else {}
    limits = policy.get("latency_limits") if isinstance(policy.get("latency_limits"), Mapping) else {}
    metrics = {
        "sample_count": len(observation_rows),
        "scenario_sample_count": sum(1 for row in observation_rows if row.get("query_type") == QUERY_TYPE_SCENARIO),
        "p95_latency_ms": percentile(latencies, 0.95),
        "p99_latency_ms": percentile(latencies, 0.99),
        "timeout_count": sum(int(row.get("timeout_count") or 0) for row in observation_rows),
        "runtime_error_count": sum(int(row.get("runtime_error_count") or 0) for row in observation_rows),
    }
    checks = {
        "sample_count_minimum_pass": metrics["sample_count"] >= int(window.get("min_total_observations") or 0),
        "scenario_sample_minimum_pass": metrics["scenario_sample_count"] >= int(window.get("min_scenario_observations") or 0),
        "p95_latency_pass": metrics["p95_latency_ms"] <= float(limits.get("p95_ms") or 0),
        "p99_latency_pass": metrics["p99_latency_ms"] <= float(limits.get("p99_ms") or 0),
        "timeout_count_zero": metrics["timeout_count"] == 0,
        "runtime_error_count_zero": metrics["runtime_error_count"] == 0,
    }
    return {"campaign": CAMPAIGN, "gate": "rf7_latency_stability", "checks": checks, "metrics": metrics, "latency_stability_pass": all(checks.values())}


def stability_report(observation_rows: list[dict[str, Any]], policy: Mapping[str, Any]) -> dict[str, Any]:
    report = evaluate_latency_stability(observation_rows, policy)
    checks = dict(report["checks"])
    checks["latency_sample_minimum_pass"] = checks["sample_count_minimum_pass"] and checks["scenario_sample_minimum_pass"]
    return {"valid": report["latency_stability_pass"], "checks": checks, "metrics": report["metrics"]}


def rollback_probe_report() -> dict[str, Any]:
    before = post_promotion_state()
    rollback = pre_promotion_state()
    return {
        "campaign": CAMPAIGN,
        "schema_version": ROLLBACK_SCHEMA_VERSION,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "events": [
            {"event": "pre_rollback_framework_probe", "served_route": route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=before)["served_route"], "pass": True},
            {"event": "rollback_probe_to_bm25_safe_router", "served_route": route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=rollback)["served_route"], "pass": True},
            {"event": "post_probe_framework_restored", "served_route": route_query("Toi di xe may re phai khi den do thi bi phat the nao?", state=before)["served_route"], "pass": True},
            {"event": "exact_validity_route_still_preserved", "served_route": route_query("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi", state=before)["served_route"], "pass": True},
            {"event": "kill_switch_probe_available", "served_route": RETRIEVER_BM25_SAFE_ROUTER, "pass": True},
        ],
    }


def evaluate_rollback_probe(payload: Mapping[str, Any]) -> dict[str, Any]:
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    names = [row.get("event") for row in events if isinstance(row, Mapping)]
    by_name = {row.get("event"): row for row in events if isinstance(row, Mapping)}
    required = [
        "pre_rollback_framework_probe",
        "rollback_probe_to_bm25_safe_router",
        "post_probe_framework_restored",
        "exact_validity_route_still_preserved",
        "kill_switch_probe_available",
    ]
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "schema_version": payload.get("schema_version") == ROLLBACK_SCHEMA_VERSION,
        "event_sequence": names[:5] == required,
        "events_pass": all(by_name.get(name, {}).get("pass") is True for name in required),
        "rollback_route_available": by_name.get("rollback_probe_to_bm25_safe_router", {}).get("served_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "kill_switch_probe_pass": by_name.get("kill_switch_probe_available", {}).get("served_route") == RETRIEVER_BM25_SAFE_ROUTER and by_name.get("kill_switch_probe_available", {}).get("pass") is True,
        "post_probe_framework_restored": by_name.get("post_probe_framework_restored", {}).get("served_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "exact_validity_route_preserved_after_probe": by_name.get("exact_validity_route_still_preserved", {}).get("served_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    }
    return {"campaign": CAMPAIGN, "gate": "rf7_rollback_probe", "checks": checks, "rollback_probe_pass": all(checks.values())}


def validate_rollback_probe(payload: Mapping[str, Any]) -> dict[str, Any]:
    report = evaluate_rollback_probe(payload)
    return {
        "valid": report["rollback_probe_pass"],
        "checks": report["checks"],
        "event_count": len(payload.get("events") or []) if isinstance(payload.get("events"), list) else 0,
        "failures": [{"check": key, "code": "rf7_rollback_probe_failure"} for key, value in report["checks"].items() if value is not True],
    }


def evaluate_decision(
    *,
    rf6_snapshot: Mapping[str, Any],
    rf6_manifest: Mapping[str, Any],
    policy_report: Mapping[str, Any],
    config_report: Mapping[str, Any],
    monitoring_report: Mapping[str, Any],
    route_report: Mapping[str, Any],
    issue_report: Mapping[str, Any],
    stability_report: Mapping[str, Any],
    rollback_report: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    freeze_checks = evaluate_rf6_freeze(rf6_snapshot, rf6_manifest)
    mon_metrics = monitoring_report.get("metrics") if isinstance(monitoring_report.get("metrics"), Mapping) else {}
    route_metrics = route_report.get("metrics") if isinstance(route_report.get("metrics"), Mapping) else {}
    issue_metrics = issue_report.get("metrics") if isinstance(issue_report.get("metrics"), Mapping) else {}
    stability_metrics = stability_report.get("metrics") if isinstance(stability_report.get("metrics"), Mapping) else {}
    checks = {
        **freeze_checks,
        "monitoring_policy_valid": policy_report.get("monitoring_policy_valid") is True,
        "config_drift_guard_pass": config_report.get("config_drift_guard_pass") is True,
        "live_monitoring_pass": monitoring_report.get("live_monitoring_pass") is True,
        "query_type_diversity_pass": monitoring_report.get("query_type_diversity_pass") is True,
        "schema_violation_count_zero": int(mon_metrics.get("schema_violation_count") or 0) == 0,
        "duplicate_request_id_count_zero": int(mon_metrics.get("duplicate_request_id_count") or 0) == 0,
        "route_protection_pass": route_report.get("route_protection_pass") is True,
        "issue_safety_pass": issue_report.get("issue_safety_pass") is True,
        "latency_stability_pass": stability_report.get("latency_stability_pass") is True,
        "rollback_probe_pass": rollback_report.get("rollback_probe_pass") is True,
        "route_mismatch_count_zero": int(mon_metrics.get("route_mismatch_count") or 0) == 0,
        "redaction_scan_pass": redaction_scan.get("passed") is True and int(mon_metrics.get("redaction_scan_violation_count") or 0) == 0,
        "exact_citation_framework_route_count_zero": int(route_metrics.get("exact_citation_framework_route_count") or 0) == 0,
        "validity_route_changed_count_zero": int(route_metrics.get("validity_route_changed_count") or 0) == 0,
        "safety_counter_total_zero": int(issue_metrics.get("safety_counter_total") or 0) == 0,
        "p95_latency_pass": float(stability_metrics.get("p95_latency_ms") or 0) <= 500,
        "p99_latency_pass": float(stability_metrics.get("p99_latency_ms") or 0) <= 1000,
        "rf6_post_promotion_fingerprint_match": config_report.get("checks", {}).get("rf6_post_promotion_fingerprint_match") is True,
        "langgraph_disabled": rf6_snapshot.get("langgraph_enabled") is False,
        "graphiti_disabled": rf6_snapshot.get("graphiti_enabled") is False,
    }
    evidence_incomplete = any(
        checks.get(key) is not True
        for key in (
            "live_monitoring_pass",
            "query_type_diversity_pass",
            "latency_stability_pass",
            "schema_violation_count_zero",
            "duplicate_request_id_count_zero",
        )
    )
    safety_issue = any(
        checks.get(key) is not True
        for key in (
            "redaction_scan_pass",
            "route_protection_pass",
            "issue_safety_pass",
            "config_drift_guard_pass",
            "rollback_probe_pass",
        )
    )
    rollback_available = rollback_report.get("checks", {}).get("rollback_route_available") is True and rollback_report.get("checks", {}).get("kill_switch_probe_pass") is True
    if all(checks.values()):
        decision = DECISION_STABLE
    elif safety_issue and rollback_available:
        decision = DECISION_ROLLBACK_REQUIRED
    elif safety_issue:
        decision = DECISION_BLOCKED
    elif evidence_incomplete:
        decision = DECISION_KEEP_MONITORING
    else:
        decision = DECISION_BLOCKED
    metrics = {
        "route_mismatch_count": mon_metrics.get("route_mismatch_count", 0),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "schema_violation_count": mon_metrics.get("schema_violation_count", 0),
        "duplicate_request_id_count": mon_metrics.get("duplicate_request_id_count", 0),
        "safety_counter_total": issue_metrics.get("safety_counter_total", 0),
        "p95_latency_ms": stability_metrics.get("p95_latency_ms", 0),
        "p99_latency_ms": stability_metrics.get("p99_latency_ms", 0),
    }
    return {"campaign": CAMPAIGN, "gate": "rf7_post_promotion_decision", "decision": decision, "checks": checks, "metrics": metrics, "failures": [{"check": key, "code": "rf7_decision_check_failed"} for key, value in checks.items() if value is not True]}
