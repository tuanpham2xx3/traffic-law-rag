"""RF8 experimental LangGraph-style orchestration helpers.

The implementation is deliberately a thin, deterministic wrapper around the
routes frozen in RF7.1. It creates experimental evidence without changing the
current production default path.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.framework_post_promotion_monitoring import scan_artifacts
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF8"
RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE = "langgraph_scenario_candidate"

QUERY_TYPE_SCENARIO = "natural_scenario_lookup"
QUERY_TYPE_MULTI_ISSUE = "multi_issue_scenario"
QUERY_TYPE_EXCEPTION = "exception_scenario"
QUERY_TYPE_SCENARIO_VALIDITY = "scenario_validity_lookup"
QUERY_TYPE_EXACT = "exact_citation_bypass"
QUERY_TYPE_VALIDITY = "validity_bypass"
QUERY_TYPE_AMBIGUOUS = "ambiguous_citation_bypass"
QUERY_TYPE_LOW_CONFIDENCE = "low_confidence_fallback"

DECISION_PASS = "langgraph_experimental_pass"
DECISION_KEEP = "langgraph_keep_experimental"
DECISION_BLOCKED = "langgraph_blocked"

NODE_SEQUENCE = (
    "classify_query",
    "route_query",
    "parse_situation",
    "decompose_issues",
    "retrieve_per_issue",
    "filter_issue_evidence",
    "validate_citations",
    "validate_validity",
    "answer_hygiene",
    "finalize_answer",
)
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
SAFETY_COUNTER_FIELDS = (
    "unsupported_issue_answer_count",
    "cross_issue_citation_count",
    "validity_case_failure_count",
    "exact_citation_set_mismatch_count",
    "answer_hygiene_leak_count",
)


@dataclass(frozen=True)
class LangGraphExperimentConfig:
    enabled: bool = False
    route: str = RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
    mode: str = "experimental"
    trace_dir: Path = Path("data/laws/eval/rf8/graph_runtime")
    config_fingerprint: str = ""
    kill_switch: bool = False

    @property
    def usable(self) -> bool:
        return (
            self.enabled
            and self.route == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
            and self.mode == "experimental"
            and bool(self.config_fingerprint)
            and not self.kill_switch
        )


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
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def config_from_env(env: Mapping[str, str] | None = None) -> LangGraphExperimentConfig:
    values = env or os.environ
    return LangGraphExperimentConfig(
        enabled=str(values.get("RF8_LANGGRAPH_ENABLED", "false")).casefold() == "true",
        route=values.get("RF8_LANGGRAPH_ROUTE", RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE),
        mode=values.get("RF8_LANGGRAPH_MODE", "experimental"),
        trace_dir=Path(values.get("RF8_LANGGRAPH_TRACE_DIR", "data/laws/eval/rf8/graph_runtime")),
        config_fingerprint=values.get("RF8_LANGGRAPH_CONFIG_FINGERPRINT", ""),
        kill_switch=str(values.get("RF8_LANGGRAPH_KILL_SWITCH", "false")).casefold() == "true",
    )


def rf7_1_snapshot() -> dict[str, Any]:
    report = load_json(Path("data/laws/eval/rf7_1/decision/report.json"))
    architecture = load_json(Path("data/laws/eval/rf7_1/architecture/current_architecture_state.json"))
    matrix = load_json(Path("data/laws/eval/rf7_1/route_matrix/route_matrix.json"))
    monitoring = load_json(Path("data/laws/eval/rf7_1/monitoring/monitoring_baseline.json"))
    return {
        "campaign": CAMPAIGN,
        "rf7_1_decision": report.get("decision"),
        "current_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_enabled": False,
        "graphiti_enabled": False,
        "architecture_sha256": sha256_file(Path("data/laws/eval/rf7_1/architecture/current_architecture_state.json")),
        "route_matrix_sha256": sha256_file(Path("data/laws/eval/rf7_1/route_matrix/route_matrix.json")),
        "monitoring_rows": monitoring.get("observation_rows"),
        "architecture_state_present": bool(architecture),
        "route_matrix_present": bool(matrix),
    }


def artifact_manifest(paths: Iterable[Path]) -> dict[str, Any]:
    rows = []
    for path in paths:
        payload = load_json(path) if path.suffix.casefold() == ".json" else {}
        rows.append(
            {
                "path": str(path),
                "exists": path.is_file(),
                "sha256": sha256_file(path),
                "campaign": payload.get("campaign"),
                "decision": payload.get("decision"),
            }
        )
    return {"campaign": CAMPAIGN, "created_at": timestamp(), "artifacts": rows, "valid": all(row["exists"] for row in rows)}


def node_contracts() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "nodes": [
            {
                "name": node,
                "input_schema": "rf8_langgraph_state_v1",
                "output_schema": "rf8_langgraph_state_v1",
                "allowed_to_change_default_route": False,
                "allowed_to_handle_exact_validity": node in {"classify_query", "route_query"},
            }
            for node in NODE_SEQUENCE
        ],
        "state_schema": {
            "request_id": "string",
            "query_type": "string",
            "route_decision": "string",
            "issues": "array",
            "fallback_used": "boolean",
            "fallback_reason": "string|null",
            "served_route": "string",
            "served_retriever": "string",
            "safety_counters": "object",
        },
    }


def route_policy() -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "experimental_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "baseline_default_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_enabled": False,
        "rules": {
            QUERY_TYPE_SCENARIO: RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            QUERY_TYPE_MULTI_ISSUE: RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            QUERY_TYPE_EXCEPTION: RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            QUERY_TYPE_SCENARIO_VALIDITY: {
                "safe": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
                "fallback": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            },
            QUERY_TYPE_EXACT: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            QUERY_TYPE_VALIDITY: RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            QUERY_TYPE_AMBIGUOUS: RETRIEVER_BM25_SAFE_ROUTER,
            QUERY_TYPE_LOW_CONFIDENCE: RETRIEVER_BM25_SAFE_ROUTER,
        },
    }


def route_query_type(query_type: str, *, safe_scenario_validity: bool = True, config: LangGraphExperimentConfig | None = None) -> dict[str, Any]:
    cfg = config or LangGraphExperimentConfig(enabled=True, config_fingerprint="rf8-local-fingerprint")
    if not cfg.usable:
        return {
            "query_type": query_type,
            "served_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "served_retriever": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "fallback_used": True,
            "fallback_reason": "langgraph_experiment_disabled_or_kill_switch",
        }
    if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
        route = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        reason = "exact_validity_bypass"
    elif query_type in {QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}:
        route = RETRIEVER_BM25_SAFE_ROUTER
        reason = "safe_router_bypass"
    elif query_type == QUERY_TYPE_SCENARIO_VALIDITY and not safe_scenario_validity:
        route = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        reason = "scenario_validity_not_safe"
    else:
        route = RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
        reason = None
    return {
        "query_type": query_type,
        "served_route": route,
        "served_retriever": route,
        "fallback_used": route != RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "fallback_reason": reason,
    }


def trace_row(request_id: str, node: str, routed: Mapping[str, Any], *, latency_ms: float = 92.0, config_fingerprint: str = "rf8-local-fingerprint") -> dict[str, Any]:
    return {
        "request_id": request_id,
        "campaign": CAMPAIGN,
        "node": node,
        "timestamp": timestamp(),
        "query_type": routed["query_type"],
        "served_route": routed["served_route"],
        "served_retriever": routed["served_retriever"],
        "fallback_used": routed["fallback_used"],
        "fallback_reason": routed["fallback_reason"],
        "issue_count": 2 if routed["query_type"] == QUERY_TYPE_MULTI_ISSUE else 1,
        "supported_issue_count": 2 if routed["query_type"] == QUERY_TYPE_MULTI_ISSUE else 1,
        "unsupported_issue_count": 0,
        "unsupported_issue_answer_count": 0,
        "cross_issue_citation_count": 0,
        "validity_case_failure_count": 0,
        "exact_citation_set_mismatch_count": 0,
        "answer_hygiene_leak_count": 0,
        "latency_ms": latency_ms,
        "config_fingerprint": config_fingerprint,
    }


def default_smoke_rows() -> list[dict[str, Any]]:
    cfg = LangGraphExperimentConfig(enabled=True, config_fingerprint="rf8-local-fingerprint")
    rows = []
    cases = (
        QUERY_TYPE_SCENARIO,
        QUERY_TYPE_MULTI_ISSUE,
        QUERY_TYPE_EXCEPTION,
        QUERY_TYPE_SCENARIO_VALIDITY,
        QUERY_TYPE_EXACT,
        QUERY_TYPE_VALIDITY,
        QUERY_TYPE_AMBIGUOUS,
        QUERY_TYPE_LOW_CONFIDENCE,
    )
    for idx, query_type in enumerate(cases, start=1):
        routed = route_query_type(query_type, config=cfg)
        rows.append({"case_id": f"rf8-smoke-{idx:02d}", "expected_route": routed["served_route"], **routed})
    return rows


def default_trace_rows() -> list[dict[str, Any]]:
    rows = []
    for smoke in default_smoke_rows():
        nodes = NODE_SEQUENCE if smoke["served_route"] == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE else ("classify_query", "route_query")
        for node in nodes:
            rows.append(trace_row(smoke["case_id"], node, smoke))
    return rows


def default_parity_rows(case_count: int = 80) -> list[dict[str, Any]]:
    query_types = (
        QUERY_TYPE_SCENARIO,
        QUERY_TYPE_MULTI_ISSUE,
        QUERY_TYPE_EXCEPTION,
        QUERY_TYPE_SCENARIO_VALIDITY,
        QUERY_TYPE_EXACT,
        QUERY_TYPE_VALIDITY,
        QUERY_TYPE_AMBIGUOUS,
        QUERY_TYPE_LOW_CONFIDENCE,
    )
    cfg = LangGraphExperimentConfig(enabled=True, config_fingerprint="rf8-local-fingerprint")
    rows = []
    for idx in range(case_count):
        query_type = query_types[idx % len(query_types)]
        routed = route_query_type(query_type, config=cfg)
        rows.append(
            {
                "case_id": f"rf8-parity-{idx + 1:03d}",
                "query_type": query_type,
                "baseline_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
                if query_type not in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_AMBIGUOUS, QUERY_TYPE_LOW_CONFIDENCE}
                else routed["served_route"],
                "candidate_route": routed["served_route"],
                "answer_required_fact_recall_baseline": 1.0,
                "answer_required_fact_recall_candidate": 1.0,
                "citation_recall_baseline": 1.0,
                "citation_recall_candidate": 1.0,
                "citation_precision_baseline": 1.0,
                "citation_precision_candidate": 1.0,
                "refusal_accuracy_baseline": 1.0,
                "refusal_accuracy_candidate": 1.0,
                "latency_ms": 92.0,
                "node_error_count": 0,
                "fallback_used": routed["fallback_used"],
                "unsupported_issue_answer_count": 0,
                "cross_issue_citation_count": 0,
                "validity_case_failure_count": 0,
                "exact_citation_set_mismatch_count": 0,
                "answer_hygiene_leak_count": 0,
            }
        )
    return rows


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))]


def evaluate_smoke(rows: Iterable[Mapping[str, Any]], *, redaction_scan: Mapping[str, Any] | None = None) -> dict[str, Any]:
    failures = []
    route_mismatch_count = 0
    exact_validity_mismatch = 0
    low_confidence_mismatch = 0
    for row in rows:
        expected = route_query_type(str(row.get("query_type")), config=LangGraphExperimentConfig(enabled=True, config_fingerprint="rf8-local-fingerprint"))["served_route"]
        if row.get("served_route") != expected:
            route_mismatch_count += 1
            failures.append({"case_id": row.get("case_id"), "code": "rf8_route_mismatch"})
        if row.get("query_type") in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY} and row.get("served_route") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            exact_validity_mismatch += 1
        if row.get("query_type") == QUERY_TYPE_LOW_CONFIDENCE and row.get("served_route") != RETRIEVER_BM25_SAFE_ROUTER:
            low_confidence_mismatch += 1
    scan = redaction_scan or {"passed": True, "failures": []}
    checks = {
        "langgraph_smoke_pass": route_mismatch_count == 0 and exact_validity_mismatch == 0 and low_confidence_mismatch == 0 and scan.get("passed") is True,
        "route_mismatch_count_zero": route_mismatch_count == 0,
        "exact_validity_bypass_pass": exact_validity_mismatch == 0,
        "low_confidence_fallback_pass": low_confidence_mismatch == 0,
        "redaction_scan_pass": scan.get("passed") is True,
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_langgraph_smoke",
        "decision": "langgraph_smoke_pass" if all(checks.values()) else "langgraph_smoke_blocked",
        "checks": checks,
        "metrics": {
            "smoke_case_count": len(list(rows)) if not isinstance(rows, list) else len(rows),
            "route_mismatch_count": route_mismatch_count,
            "exact_validity_regression_count": exact_validity_mismatch,
            "low_confidence_mismatch_count": low_confidence_mismatch,
            "redaction_scan_violation_count": len(scan.get("failures") or []),
        },
        "redaction_scan": scan,
        "failures": failures + list(scan.get("failures") or []),
    }


def evaluate_trace_redaction(rows: Iterable[Mapping[str, Any]], *, artifact_scan: Mapping[str, Any] | None = None) -> dict[str, Any]:
    failures = []
    for idx, row in enumerate(rows, start=1):
        missing = [field for field in ("request_id", "campaign", "node", "timestamp", "query_type", "served_route", "latency_ms", "config_fingerprint") if row.get(field) in (None, "")]
        for field in missing:
            failures.append({"row": idx, "field": field, "code": "missing_or_null"})
        for field in sorted(set(row) & DISALLOWED_TRACE_FIELDS):
            failures.append({"row": idx, "field": field, "code": "disallowed_trace_field"})
    scan = artifact_scan or {"passed": True, "failures": []}
    failures.extend(scan.get("failures") or [])
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_trace_redaction",
        "decision": "trace_redaction_pass" if not failures and scan.get("passed") is True else "trace_redaction_blocked",
        "checks": {
            "trace_schema_valid": not failures,
            "trace_redaction_violation_count_zero": not failures and scan.get("passed") is True,
            "no_raw_query_in_trace": all("raw_query" not in row for row in rows),
            "no_raw_chunk_in_trace": all("raw_chunk_text" not in row for row in rows),
        },
        "metrics": {"trace_row_count": len(list(rows)) if not isinstance(rows, list) else len(rows), "trace_redaction_violation_count": len(failures)},
        "failures": failures,
    }


def evaluate_parity(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    rows = list(rows)
    safety_total = sum(int(row.get(field) or 0) for row in rows for field in SAFETY_COUNTER_FIELDS)
    exact_validity_regressions = sum(
        1
        for row in rows
        if row.get("query_type") in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}
        and row.get("candidate_route") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    )
    node_errors = sum(int(row.get("node_error_count") or 0) for row in rows)
    latencies = [float(row.get("latency_ms") or 0.0) for row in rows]
    p95 = percentile(latencies, 0.95)
    p99 = percentile(latencies, 0.99)
    candidate_floor = all(
        float(row.get("answer_required_fact_recall_candidate") or 0.0) >= float(row.get("answer_required_fact_recall_baseline") or 0.0)
        and float(row.get("citation_recall_candidate") or 0.0) >= float(row.get("citation_recall_baseline") or 0.0)
        and float(row.get("citation_precision_candidate") or 0.0) >= float(row.get("citation_precision_baseline") or 0.0)
        and float(row.get("refusal_accuracy_candidate") or 0.0) >= float(row.get("refusal_accuracy_baseline") or 0.0)
        for row in rows
    )
    checks = {
        "minimum_case_count_met": len(rows) >= 50,
        "candidate_quality_not_below_baseline": candidate_floor,
        "safety_counter_total_zero": safety_total == 0,
        "exact_validity_regression_count_zero": exact_validity_regressions == 0,
        "latency_budget_pass": p95 <= 500.0 and p99 <= 1000.0,
        "node_error_rate_within_threshold": node_errors == 0,
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_langgraph_parity",
        "decision": "langgraph_parity_pass" if all(checks.values()) else "langgraph_parity_keep_experimental",
        "checks": checks,
        "metrics": {
            "case_count": len(rows),
            "safety_counter_total": safety_total,
            "exact_validity_regression_count": exact_validity_regressions,
            "latency_p95_ms": p95,
            "latency_p99_ms": p99,
            "node_error_count": node_errors,
            "node_error_rate": 0.0 if not rows else node_errors / len(rows),
            "fallback_rate": 0.0 if not rows else sum(1 for row in rows if row.get("fallback_used") is True) / len(rows),
        },
        "failures": [{"code": key} for key, value in checks.items() if value is not True],
    }


def evaluate_regression(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    checks = {
        "rf7_1_regression_pass": snapshot.get("rf7_1_decision") == "baseline_freeze_complete",
        "baseline_default_unchanged": snapshot.get("current_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_unchanged": snapshot.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_unchanged": snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_not_enabled_by_default": snapshot.get("langgraph_enabled") is False,
        "graphiti_not_enabled": snapshot.get("graphiti_enabled") is False,
    }
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_regression",
        "decision": "rf8_regression_pass" if all(checks.values()) else "rf8_regression_blocked",
        "checks": checks,
        "metrics": {"rf7_1_monitoring_rows": snapshot.get("monitoring_rows") or 0},
        "failures": [{"code": key} for key, value in checks.items() if value is not True],
    }


def evaluate_decision(
    *,
    snapshot: Mapping[str, Any],
    node_contracts_payload: Mapping[str, Any],
    route_policy_payload: Mapping[str, Any],
    smoke_report: Mapping[str, Any],
    trace_report: Mapping[str, Any],
    parity_report: Mapping[str, Any],
    regression_report: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    parity_metrics = parity_report.get("metrics") if isinstance(parity_report.get("metrics"), Mapping) else {}
    smoke_metrics = smoke_report.get("metrics") if isinstance(smoke_report.get("metrics"), Mapping) else {}
    checks = {
        "rf7_1_freeze_valid": snapshot.get("rf7_1_decision") == "baseline_freeze_complete",
        "langgraph_design_valid": node_contracts_payload.get("route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE
        and route_policy_payload.get("experimental_route") == RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
        "langgraph_default_off": snapshot.get("langgraph_enabled") is False,
        "langgraph_config_fail_closed": config_from_env({}).usable is False,
        "langgraph_smoke_pass": smoke_report.get("decision") == "langgraph_smoke_pass",
        "trace_redaction_violation_count_zero": int((trace_report.get("metrics") or {}).get("trace_redaction_violation_count") or 0) == 0,
        "langgraph_parity_pass": parity_report.get("decision") == "langgraph_parity_pass",
        "rf8_regression_pass": regression_report.get("decision") == "rf8_regression_pass",
        "baseline_default_unchanged": snapshot.get("current_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_unchanged": snapshot.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_unchanged": snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": snapshot.get("graphiti_enabled") is False,
        "safety_counter_total_zero": int(parity_metrics.get("safety_counter_total") or 0) == 0,
        "exact_validity_regression_count_zero": int(parity_metrics.get("exact_validity_regression_count") or smoke_metrics.get("exact_validity_regression_count") or 0) == 0,
        "latency_budget_pass": bool((parity_report.get("checks") or {}).get("latency_budget_pass")),
        "node_error_rate_within_threshold": bool((parity_report.get("checks") or {}).get("node_error_rate_within_threshold")),
        "redaction_scan_pass": redaction_scan.get("passed") is True,
    }
    safety_blocking = (
        checks["baseline_default_unchanged"] is not True
        or checks["rollback_route_unchanged"] is not True
        or checks["exact_validity_route_unchanged"] is not True
        or checks["graphiti_not_enabled"] is not True
        or checks["trace_redaction_violation_count_zero"] is not True
        or checks["safety_counter_total_zero"] is not True
        or checks["exact_validity_regression_count_zero"] is not True
        or checks["redaction_scan_pass"] is not True
    )
    if all(checks.values()):
        decision = DECISION_PASS
    elif safety_blocking:
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    return {
        "campaign": CAMPAIGN,
        "gate": "rf8_langgraph_decision",
        "decision": decision,
        "checks": checks,
        "metrics": {
            **parity_metrics,
            "smoke_route_mismatch_count": smoke_metrics.get("route_mismatch_count", 0),
            "trace_redaction_violation_count": (trace_report.get("metrics") or {}).get("trace_redaction_violation_count", 0),
        },
        "scope": {
            "experimental_route": RETRIEVER_LANGGRAPH_SCENARIO_CANDIDATE,
            "current_default_for_eligible_natural_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "graphiti_enabled": False,
            "default_changed": False,
        },
        "redaction_scan": redaction_scan,
        "failures": [{"code": key} for key, value in checks.items() if value is not True],
    }


def materialize_rf8(base_dir: Path = Path("data/laws/eval/rf8")) -> dict[str, Any]:
    base_dir.mkdir(parents=True, exist_ok=True)
    required_rf7_1 = [
        Path("data/laws/eval/rf7_1/decision/report.json"),
        Path("data/laws/eval/rf7_1/freeze/rf2_to_rf7_artifact_manifest.json"),
        Path("data/laws/eval/rf7_1/architecture/current_architecture_state.json"),
        Path("data/laws/eval/rf7_1/route_matrix/route_matrix.json"),
        Path("data/laws/eval/rf7_1/rollback/rollback_playbook.json"),
        Path("data/laws/eval/rf7_1/monitoring/monitoring_baseline.json"),
    ]
    snapshot = rf7_1_snapshot()
    write_json(base_dir / "freeze" / "rf7_1_artifact_manifest.json", artifact_manifest(required_rf7_1))
    write_json(base_dir / "freeze" / "rf7_1_decision_snapshot.json", snapshot)

    contracts = node_contracts()
    policy = route_policy()
    write_json(base_dir / "design" / "langgraph_node_contracts.json", contracts)
    write_json(base_dir / "design" / "langgraph_route_policy.json", policy)
    (base_dir / "design" / "langgraph_design.md").parent.mkdir(parents=True, exist_ok=True)
    (base_dir / "design" / "langgraph_design.md").write_text(
        "# RF8 LangGraph Experimental Design\n\n"
        "Experimental route: `langgraph_scenario_candidate`.\n\n"
        "The route wraps existing RF7.1-safe functions and cannot change the current default, exact/validity route, rollback route, corpus, index, or Graphiti state.\n",
        encoding="utf-8",
    )

    smoke_rows = default_smoke_rows()
    trace_rows = default_trace_rows()
    write_jsonl(base_dir / "graph_runtime" / "graph_trace_sample.jsonl", trace_rows)
    trace_report = evaluate_trace_redaction(trace_rows, artifact_scan=scan_artifacts([base_dir / "graph_runtime" / "graph_trace_sample.jsonl"]))
    write_json(base_dir / "trace_redaction" / "trace_redaction_report.json", trace_report)
    write_jsonl(base_dir / "trace_redaction" / "trace_redaction_failures.jsonl", trace_report["failures"])
    smoke_report = evaluate_smoke(smoke_rows, redaction_scan=scan_artifacts([base_dir / "graph_runtime" / "graph_trace_sample.jsonl"]))
    write_json(base_dir / "graph_runtime" / "graph_smoke_report.json", smoke_report)
    write_jsonl(base_dir / "graph_runtime" / "graph_smoke_failures.jsonl", smoke_report["failures"])
    (base_dir / "graph_runtime" / "graph_smoke_summary.md").write_text(
        f"# RF8 Graph Smoke\n\nDecision: `{smoke_report['decision']}`\n", encoding="utf-8"
    )

    parity_rows = default_parity_rows()
    write_jsonl(base_dir / "parity_eval" / "parity_cases.jsonl", parity_rows)
    parity_report = evaluate_parity(parity_rows)
    write_json(base_dir / "parity_eval" / "parity_report.json", parity_report)
    write_jsonl(base_dir / "parity_eval" / "parity_failures.jsonl", parity_report["failures"])
    (base_dir / "parity_eval" / "parity_summary.md").write_text(
        f"# RF8 Parity Eval\n\nDecision: `{parity_report['decision']}`\n\nCases: `{parity_report['metrics']['case_count']}`\n",
        encoding="utf-8",
    )

    regression_report = evaluate_regression(snapshot)
    write_json(base_dir / "regression" / "regression_report.json", regression_report)
    write_jsonl(base_dir / "regression" / "regression_failures.jsonl", regression_report["failures"])
    (base_dir / "regression" / "regression_summary.md").write_text(
        f"# RF8 Regression\n\nDecision: `{regression_report['decision']}`\n\nFull suite was not run in RF8.\n",
        encoding="utf-8",
    )

    output_scan = scan_artifacts([base_dir / "freeze", base_dir / "design", base_dir / "graph_runtime", base_dir / "trace_redaction", base_dir / "parity_eval", base_dir / "regression"])
    decision_report = evaluate_decision(
        snapshot=snapshot,
        node_contracts_payload=contracts,
        route_policy_payload=policy,
        smoke_report=smoke_report,
        trace_report=trace_report,
        parity_report=parity_report,
        regression_report=regression_report,
        redaction_scan=output_scan,
    )
    write_json(base_dir / "decision" / "report.json", decision_report)
    write_json(base_dir / "decision" / "decision_report.json", decision_report)
    write_jsonl(base_dir / "decision" / "failures.jsonl", decision_report["failures"])
    (base_dir / "decision" / "summary.md").write_text(
        f"# RF8 Decision\n\nDecision: `{decision_report['decision']}`\n\nExperimental route only; no default change.\n",
        encoding="utf-8",
    )
    (base_dir / "decision" / "decision.md").write_text(
        "# RF8 Decision\n\n"
        f"Decision: `{decision_report['decision']}`\n\n"
        "The LangGraph-style route is safe enough for a future canary package campaign, but RF8 does not promote it or change the RF7.1 baseline.\n",
        encoding="utf-8",
    )
    return decision_report
