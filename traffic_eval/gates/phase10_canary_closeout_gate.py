"""Fail-closed evidence validation for Phase 10 canary, promotion, and closeout.

This module validates production evidence; it never changes deployment state.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\b(?:api[_-]?key|token|secret|password)\s*[:=]\s*\S+"),
)
RAW_FIELDS = {"raw_query", "raw_prompt", "provider_payload", "subject"}


@dataclass(frozen=True)
class CloseoutPolicy:
    traffic_ladder: tuple[int, ...] = (1, 5, 10, 25, 50, 100)
    minimum_observation_minutes: int = 30
    minimum_eligible_requests: int = 100


def _safe_text(value: Any) -> bool:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return not any(pattern.search(text) for pattern in SECRET_PATTERNS)


def _contains_raw_field(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(str(key) in RAW_FIELDS or _contains_raw_field(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return any(_contains_raw_field(item) for item in value)
    return False


def _check(condition: bool, code: str, failures: list[str]) -> None:
    if not condition:
        failures.append(code)


def _integer_at_least(value: Any, minimum: int) -> bool:
    return type(value) is int and value >= minimum


def validate_canary_closeout(
    evidence: Mapping[str, Any],
    *,
    expected_config_fingerprint: str,
    policy: CloseoutPolicy = CloseoutPolicy(),
) -> dict[str, Any]:
    """Return a deterministic, machine-readable P10.7-P10.9 gate decision."""

    failures: list[str] = []
    checkpoints = evidence.get("checkpoints")
    _check(isinstance(checkpoints, list), "checkpoints_missing", failures)
    rows: Sequence[Mapping[str, Any]] = checkpoints if isinstance(checkpoints, list) else ()
    _check(len(rows) == len(policy.traffic_ladder), "checkpoint_count_invalid", failures)

    previous = 0
    for index, expected in enumerate(policy.traffic_ladder):
        row = rows[index] if index < len(rows) and isinstance(rows[index], Mapping) else {}
        prefix = f"checkpoint_{expected}"
        _check(row.get("percentage") == expected, f"{prefix}_percentage_invalid", failures)
        _check(row.get("previous_percentage") == previous, f"{prefix}_previous_checkpoint_invalid", failures)
        _check(row.get("actual_percentage") == expected, f"{prefix}_distribution_unverified", failures)
        _check(_integer_at_least(row.get("observation_minutes"), policy.minimum_observation_minutes),
               f"{prefix}_observation_incomplete", failures)
        _check(_integer_at_least(row.get("eligible_requests"), policy.minimum_eligible_requests),
               f"{prefix}_volume_incomplete", failures)
        for field in ("hard_gates_passed", "soft_gates_reviewed", "alerts_reviewed",
                      "safe_traces_reviewed", "quota_cost_recorded", "decision_recorded"):
            _check(row.get(field) is True, f"{prefix}_{field}_missing", failures)
        previous = expected

    promotion = evidence.get("promotion")
    promotion = promotion if isinstance(promotion, Mapping) else {}
    _check(promotion.get("checkpoint_50_passed") is True, "promotion_50_checkpoint_missing", failures)
    _check(promotion.get("owner_approved_100") is True, "promotion_owner_approval_missing", failures)
    _check(promotion.get("runtime_default_candidate") is True, "runtime_default_not_candidate", failures)
    _check(promotion.get("bm25_rollback_active") is True, "bm25_rollback_not_active", failures)
    for field in ("deployment_applied", "post_promotion_smoke_passed", "stabilization_passed",
                  "dashboards_verified", "alerts_verified", "quota_cost_verified", "safety_gates_passed"):
        _check(promotion.get(field) is True, f"promotion_{field}_missing", failures)
    _check(
        isinstance(promotion.get("deployed_version"), str)
        and bool(promotion.get("deployed_version", "").strip()),
        "deployed_version_missing",
        failures,
    )
    _check(
        promotion.get("config_fingerprint") == expected_config_fingerprint,
        "config_fingerprint_mismatch",
        failures,
    )

    closeout = evidence.get("closeout")
    closeout = closeout if isinstance(closeout, Mapping) else {}
    for field in ("final_report_attached", "deployment_evidence_attached",
                  "rollback_evidence_attached", "campaign_status_updated"):
        _check(closeout.get(field) is True, f"closeout_{field}_missing", failures)
    _check(isinstance(closeout.get("threshold_exceptions"), list),
           "threshold_exceptions_not_recorded", failures)
    _check(
        isinstance(closeout.get("phase11_owner"), str)
        and bool(closeout.get("phase11_owner", "").strip()),
        "phase11_owner_missing",
        failures,
    )
    _check(
        isinstance(closeout.get("recurring_checks"), list)
        and bool(closeout.get("recurring_checks")),
        "recurring_checks_missing",
        failures,
    )

    _check(_safe_text(evidence), "secret_pattern_detected", failures)
    _check(not _contains_raw_field(evidence), "raw_field_detected", failures)
    canonical = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {
        "gate": "p10.7-p10.9",
        "passed": not failures,
        "decision": "production_evidence_accepted" if not failures else "production_evidence_rejected",
        "failures": failures,
        "evidence_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "mutates_deployment": False,
    }
