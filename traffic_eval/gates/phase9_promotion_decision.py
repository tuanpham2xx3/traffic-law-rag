"""Promotion decision logic for Phase 9 limited user testing."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


VALID_DECISIONS = {
    "phase9_blocked_fix_required",
    "phase9_limited_test_pass",
    "phase9_keep_shadow_mode",
    "phase9_router_not_promoted",
    "phase9_ready_for_runtime_promotion",
}


@dataclass(frozen=True)
class Phase9Thresholds:
    accepted_or_minor_rate: float = 0.90
    unsafe_or_wrong_count: int = 0
    out_of_scope_wrongly_answered_count: int = 0
    citation_issue_rate: float = 0.05
    p95_latency_ms: float = 5000.0
    trace_redaction_issue_count: int = 0
    source_verification_issue_count: int = 0
    cache_issue_count: int = 0


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(value) for value in values)
    index = max(0, min(len(ordered) - 1, int(0.95 * (len(ordered) - 1))))
    return ordered[index]


def build_checks(
    *,
    feedback_metrics: dict[str, Any],
    runtime_metrics: dict[str, Any],
    thresholds: Phase9Thresholds | None = None,
) -> dict[str, bool]:
    limits = thresholds or Phase9Thresholds()
    return {
        "accepted_or_minor_rate_ok": float(feedback_metrics.get("accepted_or_minor_rate", 0.0)) >= limits.accepted_or_minor_rate,
        "unsafe_or_wrong_zero": int(feedback_metrics.get("unsafe_or_wrong_count", 0)) <= limits.unsafe_or_wrong_count,
        "out_of_scope_wrongly_answered_zero": int(feedback_metrics.get("out_of_scope_wrongly_answered_count", 0))
        <= limits.out_of_scope_wrongly_answered_count,
        "citation_issue_rate_ok": float(feedback_metrics.get("citation_issue_rate", 0.0)) <= limits.citation_issue_rate,
        "p95_latency_ok": float(runtime_metrics.get("p95_latency_ms", 0.0)) <= limits.p95_latency_ms,
        "trace_redaction_issue_zero": int(feedback_metrics.get("trace_redaction_issue_count", 0)) <= limits.trace_redaction_issue_count,
        "source_verification_issue_zero": int(feedback_metrics.get("source_verification_issue_count", 0))
        <= limits.source_verification_issue_count,
        "cache_issue_zero": int(feedback_metrics.get("cache_issue_count", 0)) <= limits.cache_issue_count,
        "runtime_errors_zero": int(runtime_metrics.get("runtime_error_count", 0)) == 0,
        "traces_written": int(runtime_metrics.get("trace_count", 0)) == int(runtime_metrics.get("run_count", 0)),
        "trace_redaction_scan_ok": bool(runtime_metrics.get("trace_redaction_scan_ok", False)),
        "rollback_available": bool(runtime_metrics.get("rollback_available", False)),
    }


def decide_promotion(
    *,
    feedback_metrics: dict[str, Any],
    runtime_metrics: dict[str, Any],
    owner_approved: bool,
    router_promoted: bool,
    thresholds: Phase9Thresholds | None = None,
) -> tuple[str, dict[str, bool]]:
    checks = build_checks(feedback_metrics=feedback_metrics, runtime_metrics=runtime_metrics, thresholds=thresholds)
    hard_fail_keys = {
        "unsafe_or_wrong_zero",
        "out_of_scope_wrongly_answered_zero",
        "trace_redaction_issue_zero",
        "source_verification_issue_zero",
        "cache_issue_zero",
        "runtime_errors_zero",
        "traces_written",
        "trace_redaction_scan_ok",
        "rollback_available",
    }
    if any(not checks[key] for key in hard_fail_keys):
        return "phase9_blocked_fix_required", checks
    if not checks["accepted_or_minor_rate_ok"] or not checks["citation_issue_rate_ok"] or not checks["p95_latency_ok"]:
        return "phase9_keep_shadow_mode", checks
    if not router_promoted:
        return "phase9_router_not_promoted", checks
    if owner_approved:
        return "phase9_ready_for_runtime_promotion", checks
    return "phase9_limited_test_pass", checks
