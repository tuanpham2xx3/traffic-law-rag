"""Content-free RF15 rollout telemetry and windowed decision evidence.

The collector accepts only a small scalar observation schema. Raw user or
provider content is rejected before storage, while rejection signals are kept
as aggregate counters so redaction/schema failures still block a rollout.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import re
import time
from typing import Any, Callable, Mapping


EVENT_SCHEMA_VERSION = "rf15-rollout-telemetry-event-v1"
SNAPSHOT_SCHEMA_VERSION = "rf15-rollout-telemetry-snapshot-v1"
ROLLBACK_TARGET = "bm25_safe_router"

ASSIGNMENTS = frozenset({"none", "candidate", "control", "shadow"})
DISPOSITIONS = (
    "answered",
    "clarify",
    "refuse",
    "unsupported",
    "error",
    "no_response",
)

_ALLOWED_FIELDS = frozenset(
    {
        "schema_version",
        "observed_at_ms",
        "release_fingerprint",
        "config_fingerprint",
        "corpus_fingerprint",
        "profile_fingerprint",
        "eligible",
        "assignment",
        "candidate_executed",
        "candidate_served",
        "candidate_verified",
        "control_served",
        "shadow_compared",
        "disposition",
        "latency_ms",
        "cross_profile_citation_count",
        "cross_action_citation_count",
        "failed_leaf_borrowed_citation_count",
        "unexpected_verifier_failure",
        "provider_call_count",
        "provider_error_count",
        "candidate_fallback",
        "candidate_rollback",
        "upstream_schema_valid",
        "upstream_redaction_passed",
    }
)
_REQUIRED_FIELDS = _ALLOWED_FIELDS
_COUNT_FIELDS = (
    "cross_profile_citation_count",
    "cross_action_citation_count",
    "failed_leaf_borrowed_citation_count",
    "provider_call_count",
    "provider_error_count",
)
_BOOL_FIELDS = (
    "eligible",
    "candidate_executed",
    "candidate_served",
    "candidate_verified",
    "control_served",
    "shadow_compared",
    "unexpected_verifier_failure",
    "candidate_fallback",
    "candidate_rollback",
    "upstream_schema_valid",
    "upstream_redaction_passed",
)
_FINGERPRINT_FIELDS = (
    "release_fingerprint",
    "config_fingerprint",
    "corpus_fingerprint",
    "profile_fingerprint",
)
_HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_IPV4_RE = re.compile(r"(?<!\d)(?:\d{1,3}\.){3}\d{1,3}(?!\d)")
_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bBearer\s+[0-9A-Za-z._~-]{8,}", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
)
_FORBIDDEN_KEY_PARTS = frozenset(
    {
        "answer",
        "authorization",
        "cookie",
        "email",
        "ip",
        "message",
        "phone",
        "prompt",
        "query",
        "secret",
        "session",
        "source",
        "span",
        "token",
    }
)
_FORBIDDEN_KEYS = frozenset(
    {
        "api_key",
        "provider_payload",
        "raw_answer",
        "raw_prompt",
        "raw_query",
        "source_span",
    }
)

_SIGNAL_FINGERPRINT = "fingerprint_mismatch"
_SIGNAL_SCHEMA = "schema_violation"
_SIGNAL_REDACTION = "redaction_violation"
REJECTION_SIGNAL_CODES = frozenset(
    {
        _SIGNAL_FINGERPRINT,
        _SIGNAL_SCHEMA,
        _SIGNAL_REDACTION,
    }
)


class RF15TelemetryValidationError(ValueError):
    """A safe, content-free reason that an observation was rejected."""

    def __init__(self, code: str, *, observed_at_ms: int = 0) -> None:
        super().__init__(code)
        self.code = code
        self.observed_at_ms = observed_at_ms


@dataclass(frozen=True)
class RF15ReleaseFingerprints:
    release: str
    config: str
    corpus: str
    profile: str

    def __post_init__(self) -> None:
        for value in (self.release, self.config, self.corpus, self.profile):
            if not isinstance(value, str) or _HEX_SHA256_RE.fullmatch(value) is None:
                raise ValueError("RF15 fingerprints must be lowercase SHA-256 values")

    def as_dict(self) -> dict[str, str]:
        return {
            "release": self.release,
            "config": self.config,
            "corpus": self.corpus,
            "profile": self.profile,
        }


@dataclass(frozen=True)
class RF15SLOThresholds:
    unexpected_verifier_failure_rate: float = 0.02
    provider_error_rate: float = 0.05
    candidate_p95_ms: float = 10_000.0
    min_latency_samples: int = 20

    def __post_init__(self) -> None:
        for name, value in (
            ("unexpected_verifier_failure_rate", self.unexpected_verifier_failure_rate),
            ("provider_error_rate", self.provider_error_rate),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a number")
            if not math.isfinite(float(value)) or not 0.0 <= float(value) <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if (
            isinstance(self.candidate_p95_ms, bool)
            or not isinstance(self.candidate_p95_ms, (int, float))
            or not math.isfinite(float(self.candidate_p95_ms))
            or float(self.candidate_p95_ms) <= 0.0
        ):
            raise ValueError("candidate_p95_ms must be a positive finite number")
        if isinstance(self.min_latency_samples, bool) or not isinstance(self.min_latency_samples, int):
            raise ValueError("min_latency_samples must be an integer")
        if self.min_latency_samples < 1:
            raise ValueError("min_latency_samples must be positive")


@dataclass(frozen=True)
class _SafeObservation:
    observed_at_ms: int
    eligible: bool
    assignment: str
    candidate_executed: bool
    candidate_served: bool
    candidate_verified: bool
    control_served: bool
    shadow_compared: bool
    disposition: str
    latency_ms: float | None
    cross_profile_citation_count: int
    cross_action_citation_count: int
    failed_leaf_borrowed_citation_count: int
    unexpected_verifier_failure: bool
    provider_call_count: int
    provider_error_count: int
    candidate_fallback: bool
    candidate_rollback: bool


class RF15RolloutTelemetry:
    """Aggregate safe RF15 observations into immutable decision snapshots."""

    def __init__(
        self,
        *,
        fingerprints: RF15ReleaseFingerprints,
        thresholds: RF15SLOThresholds | None = None,
        clock_ms: Callable[[], int] | None = None,
    ) -> None:
        self.fingerprints = fingerprints
        self.thresholds = thresholds or RF15SLOThresholds()
        self._clock_ms = clock_ms or (lambda: int(time.time() * 1000))
        self._observations: list[_SafeObservation] = []
        self._rejected_signals: list[tuple[int, str]] = []

    def record(self, observation: Mapping[str, Any]) -> None:
        """Validate and retain one content-free observation.

        Unsafe or invalid rows are never retained. A timestamped aggregate
        rejection signal remains available to the windowed alert decision.
        """
        rejection_at = _safe_timestamp(observation, fallback=self._clock_ms)
        if not isinstance(observation, Mapping):
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        if _contains_sensitive_data(observation):
            self._reject(rejection_at, _SIGNAL_REDACTION)

        keys = set(observation)
        if keys != _REQUIRED_FIELDS:
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        if observation.get("schema_version") != EVENT_SCHEMA_VERSION:
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        if observation.get("upstream_schema_valid") is not True:
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        if observation.get("upstream_redaction_passed") is not True:
            self._reject(rejection_at, _SIGNAL_REDACTION)

        try:
            event_fingerprints = RF15ReleaseFingerprints(
                release=_required_string(observation, "release_fingerprint"),
                config=_required_string(observation, "config_fingerprint"),
                corpus=_required_string(observation, "corpus_fingerprint"),
                profile=_required_string(observation, "profile_fingerprint"),
            )
        except (TypeError, ValueError):
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        if event_fingerprints != self.fingerprints:
            self._reject(rejection_at, _SIGNAL_FINGERPRINT)

        try:
            safe = _build_safe_observation(observation)
            _validate_observation_invariants(safe)
        except (TypeError, ValueError):
            self._reject(rejection_at, _SIGNAL_SCHEMA)
        self._observations.append(safe)

    def snapshot(self, *, window_start_ms: int, window_end_ms: int) -> dict[str, Any]:
        """Return deterministic, aggregate-only evidence for one half-open window."""
        start, end = _validate_window(window_start_ms, window_end_ms)
        rows = [row for row in self._observations if start <= row.observed_at_ms < end]
        rejected = Counter(
            code
            for observed_at_ms, code in self._rejected_signals
            if start <= observed_at_ms < end
        )

        denominators = {
            "eligible_total": sum(row.eligible for row in rows),
            "candidate_assigned": sum(row.assignment == "candidate" for row in rows),
            "candidate_executed": sum(row.candidate_executed for row in rows),
            "candidate_served": sum(row.candidate_served for row in rows),
            "candidate_verified": sum(row.candidate_verified for row in rows),
            "control_served": sum(row.control_served for row in rows),
            "shadow_compared": sum(row.shadow_compared for row in rows),
        }
        disposition_counts = {
            disposition: sum(row.disposition == disposition for row in rows)
            for disposition in DISPOSITIONS
        }
        counters = {
            "cross_profile_citation_count": sum(row.cross_profile_citation_count for row in rows),
            "cross_action_citation_count": sum(row.cross_action_citation_count for row in rows),
            "failed_leaf_borrowed_citation_count": sum(
                row.failed_leaf_borrowed_citation_count for row in rows
            ),
            "unexpected_verifier_failure_count": sum(
                row.unexpected_verifier_failure for row in rows
            ),
            "provider_call_count": sum(row.provider_call_count for row in rows),
            "provider_error_count": sum(row.provider_error_count for row in rows),
            "candidate_fallback_count": sum(row.candidate_fallback for row in rows),
            "candidate_rollback_count": sum(row.candidate_rollback for row in rows),
            "fingerprint_mismatch_count": rejected[_SIGNAL_FINGERPRINT],
            "schema_failure_count": rejected[_SIGNAL_SCHEMA],
            "redaction_failure_count": rejected[_SIGNAL_REDACTION],
        }
        rates = {
            "candidate_served_rate": _rate(
                denominators["candidate_served"],
                denominators["candidate_assigned"],
                "candidate_assigned",
            ),
            "candidate_verified_rate": _rate(
                denominators["candidate_verified"],
                denominators["candidate_served"],
                "candidate_served",
            ),
            "unexpected_verifier_failure_rate": _rate(
                counters["unexpected_verifier_failure_count"],
                denominators["candidate_served"],
                "candidate_served",
            ),
            "provider_error_rate": _rate(
                counters["provider_error_count"],
                counters["provider_call_count"],
                "provider_call_count",
            ),
            "candidate_fallback_rate": _rate(
                counters["candidate_fallback_count"],
                denominators["candidate_assigned"],
                "candidate_assigned",
            ),
            "candidate_rollback_rate": _rate(
                counters["candidate_rollback_count"],
                denominators["candidate_assigned"],
                "candidate_assigned",
            ),
        }
        latency = {
            "candidate_served": _latency_summary(
                [row.latency_ms for row in rows if row.candidate_served and row.latency_ms is not None]
            ),
            "control_served": _latency_summary(
                [row.latency_ms for row in rows if row.control_served and row.latency_ms is not None]
            ),
        }
        alerts = self._critical_alerts(
            counters=counters,
            rates=rates,
            latency=latency,
        )
        reason_codes = [alert["code"] for alert in alerts]
        rollback_recommended = bool(reason_codes)

        snapshot: dict[str, Any] = {
            "schema_version": SNAPSHOT_SCHEMA_VERSION,
            "window": {
                "start_ms": start,
                "end_ms": end,
                "accepted_observation_count": len(rows),
                "rejected_observation_count": sum(rejected.values()),
            },
            "fingerprints": self.fingerprints.as_dict(),
            "denominators": denominators,
            "dispositions": disposition_counts,
            "counters": counters,
            "windowed_slo": {
                "rates": rates,
                "latency_ms": latency,
            },
            "critical_alerts": alerts,
            "rollback_recommendation": {
                "recommended": rollback_recommended,
                "target": ROLLBACK_TARGET if rollback_recommended else None,
                "reason_codes": reason_codes,
                "decision": (
                    "rollback_to_safe_router"
                    if rollback_recommended
                    else "hold_current_stage_no_auto_promotion"
                ),
            },
            "redaction": {
                "aggregate_only": True,
                "passed": counters["redaction_failure_count"] == 0,
            },
        }
        snapshot["snapshot_sha256"] = _sha256_json(snapshot)
        _assert_safe_snapshot(snapshot)
        return snapshot

    def snapshot_json(self, *, window_start_ms: int, window_end_ms: int) -> str:
        """Serialize a snapshot canonically for hashing, diffing, and evidence."""
        return _canonical_json(
            self.snapshot(window_start_ms=window_start_ms, window_end_ms=window_end_ms)
        )

    def record_rejection_signal(self, *, observed_at_ms: int, code: str) -> None:
        """Replay one already-redacted rejection signal from durable storage."""

        timestamp = _nonnegative_int(observed_at_ms)
        if not isinstance(code, str) or code not in REJECTION_SIGNAL_CODES:
            raise ValueError("unknown RF15 telemetry rejection signal")
        self._rejected_signals.append((timestamp, code))

    def _reject(self, observed_at_ms: int, code: str) -> None:
        self.record_rejection_signal(observed_at_ms=observed_at_ms, code=code)
        raise RF15TelemetryValidationError(code, observed_at_ms=observed_at_ms)

    def _critical_alerts(
        self,
        *,
        counters: Mapping[str, int],
        rates: Mapping[str, Mapping[str, Any]],
        latency: Mapping[str, Mapping[str, Any]],
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []

        def add(code: str, metric: str, current: int | float, threshold: int | float) -> None:
            alerts.append(
                {
                    "code": code,
                    "severity": "critical",
                    "metric": metric,
                    "current": current,
                    "threshold": threshold,
                }
            )

        if counters["cross_profile_citation_count"] > 0:
            add(
                "rf15_citation_profile_mismatch",
                "cross_profile_citation_count",
                counters["cross_profile_citation_count"],
                0,
            )
        cross_leaf = (
            counters["cross_action_citation_count"]
            + counters["failed_leaf_borrowed_citation_count"]
        )
        if cross_leaf > 0:
            add("rf15_cross_leaf_citation", "cross_leaf_citation_count", cross_leaf, 0)

        verifier_rate = float(rates["unexpected_verifier_failure_rate"]["value"])
        if verifier_rate > float(self.thresholds.unexpected_verifier_failure_rate):
            add(
                "rf15_unexpected_verifier_failure_rate",
                "unexpected_verifier_failure_rate",
                verifier_rate,
                float(self.thresholds.unexpected_verifier_failure_rate),
            )
        provider_rate = float(rates["provider_error_rate"]["value"])
        if provider_rate > float(self.thresholds.provider_error_rate):
            add(
                "rf15_provider_error_rate",
                "provider_error_rate",
                provider_rate,
                float(self.thresholds.provider_error_rate),
            )

        candidate_latency = latency["candidate_served"]
        candidate_p95 = candidate_latency["p95"]
        if (
            candidate_latency["count"] >= self.thresholds.min_latency_samples
            and candidate_p95 is not None
            and float(candidate_p95) > float(self.thresholds.candidate_p95_ms)
        ):
            add(
                "rf15_candidate_latency_p95",
                "candidate_latency_p95_ms",
                float(candidate_p95),
                float(self.thresholds.candidate_p95_ms),
            )
        if counters["fingerprint_mismatch_count"] > 0:
            add(
                "rf15_fingerprint_mismatch",
                "fingerprint_mismatch_count",
                counters["fingerprint_mismatch_count"],
                0,
            )
        if counters["schema_failure_count"] > 0:
            add(
                "rf15_schema_violation",
                "schema_failure_count",
                counters["schema_failure_count"],
                0,
            )
        if counters["redaction_failure_count"] > 0:
            add(
                "rf15_redaction_violation",
                "redaction_failure_count",
                counters["redaction_failure_count"],
                0,
            )
        return sorted(alerts, key=lambda row: row["code"])


def _build_safe_observation(observation: Mapping[str, Any]) -> _SafeObservation:
    for field in _BOOL_FIELDS:
        if not isinstance(observation.get(field), bool):
            raise TypeError("boolean field required")
    counts = {field: _nonnegative_int(observation.get(field)) for field in _COUNT_FIELDS}
    timestamp = _nonnegative_int(observation.get("observed_at_ms"))
    assignment = _required_string(observation, "assignment")
    disposition = _required_string(observation, "disposition")
    if assignment not in ASSIGNMENTS or disposition not in DISPOSITIONS:
        raise ValueError("unknown rollout enum")
    latency_raw = observation.get("latency_ms")
    latency: float | None
    if latency_raw is None:
        latency = None
    elif (
        isinstance(latency_raw, bool)
        or not isinstance(latency_raw, (int, float))
        or not math.isfinite(float(latency_raw))
        or float(latency_raw) < 0.0
    ):
        raise ValueError("latency must be nonnegative and finite")
    else:
        latency = float(latency_raw)
    return _SafeObservation(
        observed_at_ms=timestamp,
        eligible=observation["eligible"],
        assignment=assignment,
        candidate_executed=observation["candidate_executed"],
        candidate_served=observation["candidate_served"],
        candidate_verified=observation["candidate_verified"],
        control_served=observation["control_served"],
        shadow_compared=observation["shadow_compared"],
        disposition=disposition,
        latency_ms=latency,
        cross_profile_citation_count=counts["cross_profile_citation_count"],
        cross_action_citation_count=counts["cross_action_citation_count"],
        failed_leaf_borrowed_citation_count=counts["failed_leaf_borrowed_citation_count"],
        unexpected_verifier_failure=observation["unexpected_verifier_failure"],
        provider_call_count=counts["provider_call_count"],
        provider_error_count=counts["provider_error_count"],
        candidate_fallback=observation["candidate_fallback"],
        candidate_rollback=observation["candidate_rollback"],
    )


def _validate_observation_invariants(row: _SafeObservation) -> None:
    active = any(
        (
            row.candidate_executed,
            row.candidate_served,
            row.candidate_verified,
            row.control_served,
            row.shadow_compared,
            row.candidate_fallback,
            row.candidate_rollback,
        )
    )
    if not row.eligible and (row.assignment != "none" or active):
        raise ValueError("ineligible rows cannot enter rollout execution")
    if row.eligible and row.assignment == "none":
        raise ValueError("eligible rows require an assignment")
    if row.assignment == "candidate" and not row.eligible:
        raise ValueError("candidate assignment requires eligibility")
    if row.candidate_executed and row.assignment not in {"candidate", "shadow"}:
        raise ValueError("candidate execution requires candidate or shadow assignment")
    if row.candidate_served and (
        row.assignment != "candidate" or not row.candidate_executed or not row.eligible
    ):
        raise ValueError("candidate served requires executed candidate assignment")
    if row.candidate_verified and not row.candidate_served:
        raise ValueError("candidate verified requires candidate served")
    if row.candidate_verified and row.unexpected_verifier_failure:
        raise ValueError("verified candidate cannot have unexpected verifier failure")
    if row.control_served and row.assignment not in {"control", "shadow", "candidate"}:
        raise ValueError("control served requires a rollout assignment")
    if row.assignment == "candidate" and row.control_served and not (
        row.candidate_fallback or row.candidate_rollback
    ):
        raise ValueError("candidate control response requires fallback or rollback")
    if row.shadow_compared and not (
        row.assignment == "shadow" and row.candidate_executed and row.control_served
    ):
        raise ValueError("shadow comparison requires candidate execution and control response")
    if (row.candidate_fallback or row.candidate_rollback) and row.assignment != "candidate":
        raise ValueError("candidate fallback and rollback require candidate assignment")
    if row.provider_error_count > row.provider_call_count:
        raise ValueError("provider errors cannot exceed calls")
    if (row.candidate_served or row.control_served) and row.latency_ms is None:
        raise ValueError("served responses require latency")


def _safe_timestamp(observation: Any, *, fallback: Callable[[], int]) -> int:
    if isinstance(observation, Mapping):
        value = observation.get("observed_at_ms")
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
    value = fallback()
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("clock_ms must return a nonnegative integer")
    return value


def _contains_sensitive_data(value: Any, *, key: str | None = None) -> bool:
    if key is not None and _forbidden_key(key):
        return True
    if isinstance(value, Mapping):
        return any(
            not isinstance(child_key, str)
            or _contains_sensitive_data(child_value, key=child_key)
            for child_key, child_value in value.items()
        )
    if isinstance(value, (list, tuple, set)):
        return any(_contains_sensitive_data(item) for item in value)
    if isinstance(value, str):
        return _IPV4_RE.search(value) is not None or any(
            pattern.search(value) is not None for pattern in _SECRET_PATTERNS
        )
    return False


def _forbidden_key(value: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")
    if normalized in _FORBIDDEN_KEYS:
        return True
    return bool(set(normalized.split("_")) & _FORBIDDEN_KEY_PARTS)


def _required_string(observation: Mapping[str, Any], field: str) -> str:
    value = observation.get(field)
    if not isinstance(value, str) or not value:
        raise TypeError("nonempty string required")
    return value


def _nonnegative_int(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TypeError("nonnegative integer required")
    return value


def _validate_window(start: Any, end: Any) -> tuple[int, int]:
    if (
        isinstance(start, bool)
        or isinstance(end, bool)
        or not isinstance(start, int)
        or not isinstance(end, int)
        or start < 0
        or end <= start
    ):
        raise ValueError("window must be nonnegative, integer, and half-open")
    return start, end


def _rate(numerator: int, denominator: int, denominator_name: str) -> dict[str, Any]:
    value = 0.0 if denominator == 0 else round(numerator / denominator, 6)
    return {
        "numerator": numerator,
        "denominator": denominator,
        "denominator_name": denominator_name,
        "value": value,
    }


def _latency_summary(values: list[float]) -> dict[str, int | float | None]:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return {"count": 0, "p50": None, "p95": None, "p99": None}
    return {
        "count": len(ordered),
        "p50": _percentile(ordered, 0.50),
        "p95": _percentile(ordered, 0.95),
        "p99": _percentile(ordered, 0.99),
    }


def _percentile(ordered: list[float], quantile: float) -> float:
    index = max(0, math.ceil(len(ordered) * quantile) - 1)
    return round(ordered[index], 3)


def _canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_json(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


def _assert_safe_snapshot(snapshot: Mapping[str, Any]) -> None:
    if _contains_sensitive_data(snapshot):
        raise AssertionError("RF15 telemetry snapshot failed redaction")
