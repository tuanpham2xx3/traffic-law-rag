import hashlib
import json

import pytest

from traffic_rag.runtime.rf15_telemetry import (
    EVENT_SCHEMA_VERSION,
    ROLLBACK_TARGET,
    RF15ReleaseFingerprints,
    RF15RolloutTelemetry,
    RF15SLOThresholds,
    RF15TelemetryValidationError,
    SNAPSHOT_SCHEMA_VERSION,
)


FINGERPRINTS = RF15ReleaseFingerprints(
    release="1" * 64,
    config="2" * 64,
    corpus="3" * 64,
    profile="4" * 64,
)


def _observation(observed_at_ms: int, **overrides):
    payload = {
        "schema_version": EVENT_SCHEMA_VERSION,
        "observed_at_ms": observed_at_ms,
        "release_fingerprint": FINGERPRINTS.release,
        "config_fingerprint": FINGERPRINTS.config,
        "corpus_fingerprint": FINGERPRINTS.corpus,
        "profile_fingerprint": FINGERPRINTS.profile,
        "eligible": True,
        "assignment": "candidate",
        "candidate_executed": True,
        "candidate_served": True,
        "candidate_verified": True,
        "control_served": False,
        "shadow_compared": False,
        "disposition": "answered",
        "latency_ms": 100.0,
        "cross_profile_citation_count": 0,
        "cross_action_citation_count": 0,
        "failed_leaf_borrowed_citation_count": 0,
        "unexpected_verifier_failure": False,
        "provider_call_count": 1,
        "provider_error_count": 0,
        "candidate_fallback": False,
        "candidate_rollback": False,
        "upstream_schema_valid": True,
        "upstream_redaction_passed": True,
    }
    payload.update(overrides)
    return payload


def _control(observed_at_ms: int, **overrides):
    return _observation(
        observed_at_ms,
        assignment="control",
        candidate_executed=False,
        candidate_served=False,
        candidate_verified=False,
        control_served=True,
        provider_call_count=0,
        **overrides,
    )


def _shadow(observed_at_ms: int, **overrides):
    return _observation(
        observed_at_ms,
        assignment="shadow",
        candidate_served=False,
        candidate_verified=False,
        control_served=True,
        shadow_compared=True,
        **overrides,
    )


def _alert_codes(snapshot):
    return {row["code"] for row in snapshot["critical_alerts"]}


def test_snapshot_keeps_rollout_denominators_and_dispositions_separate():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)
    telemetry.record(_observation(900, latency_ms=999.0))
    telemetry.record(_observation(1100, latency_ms=100.0))
    telemetry.record(
        _observation(
            1200,
            candidate_executed=False,
            candidate_served=False,
            candidate_verified=False,
            control_served=True,
            candidate_fallback=True,
            provider_call_count=0,
            latency_ms=200.0,
        )
    )
    telemetry.record(_control(1300, latency_ms=80.0))
    telemetry.record(_shadow(1400, latency_ms=120.0))
    telemetry.record(_observation(1500, disposition="clarify", latency_ms=150.0))
    telemetry.record(
        _observation(
            1600,
            eligible=False,
            assignment="none",
            candidate_executed=False,
            candidate_served=False,
            candidate_verified=False,
            control_served=False,
            disposition="unsupported",
            latency_ms=None,
            provider_call_count=0,
        )
    )
    telemetry.record(_observation(2000, latency_ms=888.0))

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["schema_version"] == SNAPSHOT_SCHEMA_VERSION
    assert snapshot["window"] == {
        "start_ms": 1000,
        "end_ms": 2000,
        "accepted_observation_count": 6,
        "rejected_observation_count": 0,
    }
    assert snapshot["denominators"] == {
        "eligible_total": 5,
        "candidate_assigned": 3,
        "candidate_executed": 3,
        "candidate_served": 2,
        "candidate_verified": 2,
        "control_served": 3,
        "shadow_compared": 1,
    }
    assert snapshot["dispositions"] == {
        "answered": 4,
        "clarify": 1,
        "refuse": 0,
        "unsupported": 1,
        "error": 0,
        "no_response": 0,
    }
    rates = snapshot["windowed_slo"]["rates"]
    assert rates["candidate_served_rate"] == {
        "numerator": 2,
        "denominator": 3,
        "denominator_name": "candidate_assigned",
        "value": 0.666667,
    }
    assert rates["candidate_verified_rate"]["value"] == 1.0
    assert snapshot["windowed_slo"]["latency_ms"] == {
        "candidate_served": {"count": 2, "p50": 100.0, "p95": 150.0, "p99": 150.0},
        "control_served": {"count": 3, "p50": 120.0, "p95": 200.0, "p99": 200.0},
    }
    assert snapshot["fingerprints"] == FINGERPRINTS.as_dict()
    assert snapshot["critical_alerts"] == []
    assert snapshot["rollback_recommendation"] == {
        "recommended": False,
        "target": None,
        "reason_codes": [],
        "decision": "hold_current_stage_no_auto_promotion",
    }


def test_snapshot_json_is_canonical_and_independent_of_record_order():
    rows = [
        _observation(1100, latency_ms=90.0),
        _control(1200, latency_ms=70.0, disposition="refuse"),
        _shadow(1300, latency_ms=80.0, disposition="clarify"),
    ]
    forward = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)
    reverse = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)
    for row in rows:
        forward.record(row)
    for row in reversed(rows):
        reverse.record(row)

    first = forward.snapshot_json(window_start_ms=1000, window_end_ms=2000)
    second = reverse.snapshot_json(window_start_ms=1000, window_end_ms=2000)

    assert first == second
    parsed = json.loads(first)
    recorded_hash = parsed.pop("snapshot_sha256")
    canonical_without_hash = json.dumps(
        parsed,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    assert recorded_hash == hashlib.sha256(canonical_without_hash.encode("utf-8")).hexdigest()
    assert first == json.dumps(json.loads(first), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def test_critical_safety_and_slo_alerts_recommend_immediate_rollback():
    telemetry = RF15RolloutTelemetry(
        fingerprints=FINGERPRINTS,
        thresholds=RF15SLOThresholds(
            unexpected_verifier_failure_rate=0.02,
            provider_error_rate=0.05,
            candidate_p95_ms=100.0,
            min_latency_samples=2,
        ),
    )
    telemetry.record(
        _observation(
            1100,
            candidate_verified=False,
            unexpected_verifier_failure=True,
            cross_profile_citation_count=1,
            cross_action_citation_count=1,
            failed_leaf_borrowed_citation_count=1,
            provider_call_count=5,
            provider_error_count=1,
            latency_ms=200.0,
        )
    )
    telemetry.record(_observation(1200, provider_call_count=5, latency_ms=300.0))

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert _alert_codes(snapshot) == {
        "rf15_candidate_latency_p95",
        "rf15_citation_profile_mismatch",
        "rf15_cross_leaf_citation",
        "rf15_provider_error_rate",
        "rf15_unexpected_verifier_failure_rate",
    }
    assert snapshot["windowed_slo"]["rates"]["unexpected_verifier_failure_rate"] == {
        "numerator": 1,
        "denominator": 2,
        "denominator_name": "candidate_served",
        "value": 0.5,
    }
    assert snapshot["windowed_slo"]["rates"]["provider_error_rate"]["value"] == 0.1
    recommendation = snapshot["rollback_recommendation"]
    assert recommendation["recommended"] is True
    assert recommendation["target"] == ROLLBACK_TARGET
    assert recommendation["decision"] == "rollback_to_safe_router"
    assert recommendation["reason_codes"] == sorted(recommendation["reason_codes"])


def test_rejected_fingerprint_schema_and_raw_content_become_aggregate_alerts_only():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS, clock_ms=lambda: 1500)

    mismatch = _observation(1100, corpus_fingerprint="f" * 64)
    with pytest.raises(RF15TelemetryValidationError, match="fingerprint_mismatch"):
        telemetry.record(mismatch)

    wrong_schema = _observation(1200, schema_version="rf15-rollout-telemetry-event-v0")
    with pytest.raises(RF15TelemetryValidationError, match="schema_violation"):
        telemetry.record(wrong_schema)

    raw_query = _observation(1300)
    raw_query["raw_query"] = "xe máy của người dùng"
    with pytest.raises(RF15TelemetryValidationError, match="redaction_violation"):
        telemetry.record(raw_query)

    secret_payload = _observation(1400)
    secret_payload["diagnostic"] = "sk-super-secret-value"
    with pytest.raises(RF15TelemetryValidationError, match="redaction_violation"):
        telemetry.record(secret_payload)

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)
    serialized = telemetry.snapshot_json(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["window"]["accepted_observation_count"] == 0
    assert snapshot["window"]["rejected_observation_count"] == 4
    assert snapshot["counters"]["fingerprint_mismatch_count"] == 1
    assert snapshot["counters"]["schema_failure_count"] == 1
    assert snapshot["counters"]["redaction_failure_count"] == 2
    assert _alert_codes(snapshot) == {
        "rf15_fingerprint_mismatch",
        "rf15_schema_violation",
        "rf15_redaction_violation",
    }
    assert snapshot["redaction"] == {"aggregate_only": True, "passed": False}
    assert "xe máy của người dùng" not in serialized
    assert "sk-super-secret-value" not in serialized
    assert "raw_query" not in serialized
    assert "diagnostic" not in serialized


def test_upstream_schema_and_redaction_failures_are_fail_closed_without_payloads():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)

    with pytest.raises(RF15TelemetryValidationError, match="schema_violation"):
        telemetry.record(_observation(1100, upstream_schema_valid=False))
    with pytest.raises(RF15TelemetryValidationError, match="redaction_violation"):
        telemetry.record(_observation(1200, upstream_redaction_passed=False))
    unknown_safe_field = _observation(1300)
    unknown_safe_field["unknown_counter"] = 1
    with pytest.raises(RF15TelemetryValidationError, match="schema_violation"):
        telemetry.record(unknown_safe_field)

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["counters"]["schema_failure_count"] == 2
    assert snapshot["counters"]["redaction_failure_count"] == 1
    assert snapshot["denominators"]["eligible_total"] == 0
    assert snapshot["rollback_recommendation"]["recommended"] is True


def test_thresholds_are_strictly_greater_than_two_and_five_percent():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)
    for index in range(100):
        telemetry.record(
            _observation(
                1000 + index,
                candidate_verified=index >= 2,
                unexpected_verifier_failure=index < 2,
                provider_error_count=1 if index < 5 else 0,
            )
        )

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["windowed_slo"]["rates"]["unexpected_verifier_failure_rate"]["value"] == 0.02
    assert snapshot["windowed_slo"]["rates"]["provider_error_rate"]["value"] == 0.05
    assert "rf15_unexpected_verifier_failure_rate" not in _alert_codes(snapshot)
    assert "rf15_provider_error_rate" not in _alert_codes(snapshot)


def test_invalid_counter_relationship_is_rejected_as_schema_signal():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)

    with pytest.raises(RF15TelemetryValidationError, match="schema_violation"):
        telemetry.record(_observation(1100, provider_call_count=0, provider_error_count=1))
    with pytest.raises(RF15TelemetryValidationError, match="schema_violation"):
        telemetry.record(_observation(1200, candidate_executed=False))

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["counters"]["schema_failure_count"] == 2
    assert snapshot["window"]["accepted_observation_count"] == 0


def test_empty_window_has_explicit_zero_denominators_and_no_percentiles():
    telemetry = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)

    snapshot = telemetry.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert set(snapshot["denominators"].values()) == {0}
    assert snapshot["windowed_slo"]["rates"]["provider_error_rate"] == {
        "numerator": 0,
        "denominator": 0,
        "denominator_name": "provider_call_count",
        "value": 0.0,
    }
    assert snapshot["windowed_slo"]["latency_ms"]["candidate_served"] == {
        "count": 0,
        "p50": None,
        "p95": None,
        "p99": None,
    }
    assert snapshot["critical_alerts"] == []
