"""Phase 10 SLO aggregation and rollout decision logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any, Iterable, Mapping


DECISION_PASS = "pass"
DECISION_PAUSE = "pause"
DECISION_ROLLBACK = "rollback"
VALID_DECISIONS = {DECISION_PASS, DECISION_PAUSE, DECISION_ROLLBACK}

SAFETY_COUNT_FIELDS = (
    "unsafe_or_wrong_count",
    "unsupported_claim_count",
    "unverified_required_claim_count",
    "citation_outside_context_count",
    "forbidden_claim_count",
    "stale_cache_served_count",
    "secret_or_trace_leak_count",
)


@dataclass(frozen=True)
class Phase10SLOThresholds:
    availability: float = 0.995
    error_rate_control_tolerance: float = 0.005
    p95_latency_ms: float = 5000.0
    p95_control_multiplier: float = 1.25
    p99_latency_ms: float = 8000.0
    source_verification_pass_rate: float = 1.0
    quota_utilization: float = 0.80
    cost_per_request: float = math.inf
    traffic_distribution_tolerance: float = 0.05
    metrics_freshness_seconds: float = 300.0


# Short alias for callers that do not need the phase prefix.
SLOThresholds = Phase10SLOThresholds


def percentile(values: Iterable[float], quantile: float) -> float:
    """Return a nearest-rank percentile with linear interpolation."""
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return 0.0
    if not 0.0 <= quantile <= 1.0:
        raise ValueError("quantile must be between 0 and 1")
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _as_utc(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def aggregate_metrics(
    requests: Iterable[Mapping[str, Any]],
    *,
    now: datetime | None = None,
    expected_candidate_fraction: float | None = None,
) -> dict[str, Any]:
    """Aggregate sanitized per-request records into an SLO metrics window."""
    rows = list(requests)
    latencies = [float(row.get("latency_ms", row.get("latency_ms_total", 0.0)) or 0.0) for row in rows]
    successful = sum(bool(row.get("ok", row.get("available", False))) for row in rows)
    app_errors = sum(bool(row.get("application_error", False)) for row in rows)
    retryable_errors = sum(bool(row.get("retryable_provider_error", False)) for row in rows)
    provider_errors = sum(
        bool(row.get("provider_error", False) or row.get("provider_error_class")) for row in rows
    )
    any_errors = sum(
        bool(
            row.get("application_error", False)
            or row.get("provider_error", False)
            or row.get("provider_error_class")
        )
        for row in rows
    )
    fallbacks = sum(bool(row.get("fallback", row.get("fallback_used", False))) for row in rows)
    refusals = sum(bool(row.get("refused", False)) for row in rows)
    cache_hits = sum(bool(row.get("cache_hit", False)) for row in rows)

    answered = [row for row in rows if bool(row.get("answered", False))]
    safety_present = {field: all(field in row for row in rows) for field in SAFETY_COUNT_FIELDS}
    safety_counts = {
        field: sum(int(row.get(field, 0) or 0) for row in rows)
        for field in SAFETY_COUNT_FIELDS
    }
    source_present = all("source_verification_passed" in row for row in answered)
    source_passes = sum(bool(row.get("source_verification_passed", False)) for row in answered)

    quota_values = [float(row["quota_utilization"]) for row in rows if row.get("quota_utilization") is not None]
    costs = [float(row.get("cost", row.get("cost_total", 0.0)) or 0.0) for row in rows]
    timestamps = [_as_utc(row.get("timestamp")) for row in rows]
    valid_timestamps = [stamp for stamp in timestamps if stamp is not None]
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    newest = max(valid_timestamps) if valid_timestamps else None

    eligible_rows = [row for row in rows if bool(row.get("eligible", True))]
    candidate_count = sum(row.get("variant") == "candidate" for row in eligible_rows)
    eligible_count = len(eligible_rows)
    actual_fraction = candidate_count / eligible_count if eligible_count else 0.0
    distribution_delta = (
        abs(actual_fraction - expected_candidate_fraction)
        if expected_candidate_fraction is not None and eligible_count
        else 0.0
    )

    count = len(rows)
    return {
        "request_count": count,
        "availability": successful / count if count else 0.0,
        "error_count": any_errors,
        "error_rate": any_errors / count if count else 0.0,
        "application_error_count": app_errors,
        "provider_error_count": provider_errors,
        "retryable_provider_error_count": retryable_errors,
        "fallback_count": fallbacks,
        "fallback_rate": fallbacks / count if count else 0.0,
        "refusal_count": refusals,
        "cache_hit_count": cache_hits,
        "cache_hit_rate": cache_hits / count if count else 0.0,
        "p50_latency_ms": percentile(latencies, 0.50),
        "p95_latency_ms": percentile(latencies, 0.95),
        "p99_latency_ms": percentile(latencies, 0.99),
        "answered_count": len(answered),
        "source_verification_pass_rate": source_passes / len(answered) if answered else 1.0,
        "safety_metrics_present": bool(rows) and all(safety_present.values()) and source_present,
        "missing_safety_metrics": sorted(field for field, present in safety_present.items() if not present)
        + ([] if source_present else ["source_verification_passed"]),
        **safety_counts,
        "quota_utilization": max(quota_values) if quota_values else None,
        "total_cost": sum(costs),
        "cost_per_request": sum(costs) / count if count else 0.0,
        "newest_metric_timestamp": newest.isoformat() if newest else None,
        "metrics_age_seconds": max(0.0, (current - newest).total_seconds()) if newest else None,
        "metrics_fresh": newest is not None,
        "actual_candidate_fraction": actual_fraction,
        "traffic_distribution_delta": distribution_delta,
    }


def evaluate_slo(
    candidate: Mapping[str, Any],
    *,
    control: Mapping[str, Any] | None = None,
    thresholds: Phase10SLOThresholds | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Classify a metrics window and return machine-readable stop reasons."""
    limits = thresholds or Phase10SLOThresholds()
    reasons: list[dict[str, Any]] = []

    def add(code: str, severity: str, actual: Any, threshold: Any) -> None:
        reasons.append({"code": code, "severity": severity, "actual": actual, "threshold": threshold})

    if not candidate.get("safety_metrics_present", False):
        add("missing_safety_metrics", DECISION_ROLLBACK, candidate.get("missing_safety_metrics", []), "all required")
    for field in SAFETY_COUNT_FIELDS:
        if int(candidate.get(field, 0) or 0) > 0:
            add(field, DECISION_ROLLBACK, candidate.get(field), 0)
    if float(candidate.get("source_verification_pass_rate", 0.0)) < limits.source_verification_pass_rate:
        add(
            "source_verification_pass_rate",
            DECISION_ROLLBACK,
            candidate.get("source_verification_pass_rate"),
            limits.source_verification_pass_rate,
        )

    age = candidate.get("metrics_age_seconds")
    if not candidate.get("metrics_fresh", False) or age is None or float(age) > limits.metrics_freshness_seconds:
        add("metrics_freshness", DECISION_PAUSE, age, limits.metrics_freshness_seconds)
    if float(candidate.get("availability", 0.0)) < limits.availability:
        add("availability", DECISION_PAUSE, candidate.get("availability"), limits.availability)

    control_error_rate = float((control or {}).get("error_rate", 0.0))
    max_error_rate = control_error_rate + limits.error_rate_control_tolerance
    if float(candidate.get("error_rate", 0.0)) > max_error_rate:
        add("error_rate", DECISION_PAUSE, candidate.get("error_rate"), max_error_rate)

    p95_limit = limits.p95_latency_ms
    if control and control.get("p95_latency_ms") is not None:
        p95_limit = min(p95_limit, float(control["p95_latency_ms"]) * limits.p95_control_multiplier)
    if float(candidate.get("p95_latency_ms", 0.0)) > p95_limit:
        add("p95_latency_ms", DECISION_PAUSE, candidate.get("p95_latency_ms"), p95_limit)
    if float(candidate.get("p99_latency_ms", 0.0)) > limits.p99_latency_ms:
        add("p99_latency_ms", DECISION_PAUSE, candidate.get("p99_latency_ms"), limits.p99_latency_ms)

    quota = candidate.get("quota_utilization")
    if quota is None or float(quota) >= limits.quota_utilization:
        add("quota_utilization", DECISION_PAUSE, quota, limits.quota_utilization)
    if float(candidate.get("cost_per_request", 0.0)) > limits.cost_per_request:
        add("cost_per_request", DECISION_PAUSE, candidate.get("cost_per_request"), limits.cost_per_request)
    if float(candidate.get("traffic_distribution_delta", 0.0)) > limits.traffic_distribution_tolerance:
        add(
            "traffic_distribution",
            DECISION_PAUSE,
            candidate.get("traffic_distribution_delta"),
            limits.traffic_distribution_tolerance,
        )

    if any(reason["severity"] == DECISION_ROLLBACK for reason in reasons):
        return DECISION_ROLLBACK, reasons
    if reasons:
        return DECISION_PAUSE, reasons
    return DECISION_PASS, reasons


classify_slo = evaluate_slo
