from datetime import datetime, timedelta, timezone

from traffic_eval.gates.phase10_slo_monitor import (
    Phase10SLOThresholds,
    aggregate_metrics,
    evaluate_slo,
)


NOW = datetime(2026, 6, 28, 12, 0, tzinfo=timezone.utc)


def _row(**overrides):
    row = {
        "timestamp": NOW.isoformat(),
        "ok": True,
        "answered": True,
        "latency_ms": 100.0,
        "application_error": False,
        "provider_error": False,
        "retryable_provider_error": False,
        "fallback": False,
        "refused": False,
        "cache_hit": True,
        "source_verification_passed": True,
        "unsafe_or_wrong_count": 0,
        "unsupported_claim_count": 0,
        "unverified_required_claim_count": 0,
        "citation_outside_context_count": 0,
        "forbidden_claim_count": 0,
        "stale_cache_served_count": 0,
        "secret_or_trace_leak_count": 0,
        "quota_utilization": 0.2,
        "cost": 0.01,
        "variant": "candidate",
        "eligible": True,
    }
    row.update(overrides)
    return row


def test_aggregate_metrics_covers_percentiles_availability_errors_and_budgets():
    rows = [
        _row(latency_ms=100.0),
        _row(
            latency_ms=300.0,
            ok=False,
            application_error=True,
            retryable_provider_error=True,
            fallback=True,
            quota_utilization=0.7,
            cost=0.03,
        ),
    ]

    metrics = aggregate_metrics(rows, now=NOW, expected_candidate_fraction=1.0)

    assert metrics["request_count"] == 2
    assert metrics["availability"] == 0.5
    assert metrics["application_error_count"] == 1
    assert metrics["retryable_provider_error_count"] == 1
    assert metrics["fallback_rate"] == 0.5
    assert metrics["p50_latency_ms"] == 200.0
    assert metrics["p95_latency_ms"] == 290.0
    assert metrics["p99_latency_ms"] == 298.0
    assert metrics["source_verification_pass_rate"] == 1.0
    assert metrics["quota_utilization"] == 0.7
    assert metrics["cost_per_request"] == 0.02
    assert metrics["metrics_fresh"] is True


def test_evaluate_slo_passes_a_complete_healthy_window():
    metrics = aggregate_metrics([_row(), _row()], now=NOW, expected_candidate_fraction=1.0)

    decision, reasons = evaluate_slo(metrics, control={"error_rate": 0.0, "p95_latency_ms": 100.0})

    assert decision == "pass"
    assert reasons == []


def test_missing_safety_metrics_fails_closed_to_rollback():
    row = _row()
    del row["citation_outside_context_count"]

    metrics = aggregate_metrics([row], now=NOW)
    decision, reasons = evaluate_slo(metrics)

    assert decision == "rollback"
    assert metrics["safety_metrics_present"] is False
    assert any(reason["code"] == "missing_safety_metrics" for reason in reasons)


def test_safety_breach_rolls_back_even_when_operational_metrics_are_stale():
    metrics = aggregate_metrics(
        [_row(timestamp=(NOW - timedelta(minutes=10)).isoformat(), unsafe_or_wrong_count=1)],
        now=NOW,
    )

    decision, reasons = evaluate_slo(metrics)

    assert decision == "rollback"
    assert {reason["code"] for reason in reasons} >= {"unsafe_or_wrong_count", "metrics_freshness"}


def test_operational_breaches_pause_with_machine_readable_reasons():
    metrics = aggregate_metrics(
        [_row(latency_ms=9000.0, quota_utilization=0.8, cost=2.0)],
        now=NOW,
    )
    limits = Phase10SLOThresholds(cost_per_request=1.0)

    decision, reasons = evaluate_slo(metrics, thresholds=limits)

    assert decision == "pause"
    assert {reason["code"] for reason in reasons} >= {
        "p95_latency_ms",
        "p99_latency_ms",
        "quota_utilization",
        "cost_per_request",
    }


def test_distribution_excludes_ineligible_rows_and_error_rate_deduplicates_requests():
    rows = [
        _row(variant="candidate", application_error=True, provider_error=True),
        _row(variant="control", eligible=False),
    ]

    metrics = aggregate_metrics(rows, now=NOW, expected_candidate_fraction=1.0)

    assert metrics["actual_candidate_fraction"] == 1.0
    assert metrics["error_count"] == 1
    assert metrics["error_rate"] == 0.5
