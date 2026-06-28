"""Deterministic, privacy-safe traffic assignment for Phase 10."""

from __future__ import annotations

import hashlib
import math
from dataclasses import asdict, dataclass
from typing import Any

from traffic_eval.gates.phase10_rollout_config import Phase10RolloutConfig


MODE_SHADOW = "shadow"
MODE_CANARY = "canary"
MODE_PROMOTED = "promoted"
MODE_ROLLBACK = "rollback"
SUPPORTED_ROLLOUT_MODES = {MODE_SHADOW, MODE_CANARY, MODE_PROMOTED, MODE_ROLLBACK}
VARIANT_CONTROL = "control"
VARIANT_CANDIDATE = "candidate"
TRAFFIC_BUCKETS = 10_000


@dataclass(frozen=True)
class TrafficAssignment:
    mode: str
    served_variant: str
    served_retriever: str
    evaluate_candidate: bool
    candidate_percentage: float
    bucket: int
    reason: str
    config_version: str
    config_fingerprint: str
    subject_sha256: str
    include_in_user_metrics: bool

    @property
    def candidate(self) -> bool:
        return self.served_variant == VARIANT_CANDIDATE

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _validated_subject(subject_id: Any) -> str:
    if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 1024:
        raise ValueError("subject identifier must be a non-empty string of at most 1024 characters")
    return subject_id


def _validated_percentage(candidate_percentage: Any) -> float:
    if isinstance(candidate_percentage, bool):
        raise ValueError("candidate_percentage must be a number between 0 and 100")
    try:
        percentage = float(candidate_percentage)
    except (TypeError, ValueError) as exc:
        raise ValueError("candidate_percentage must be a number between 0 and 100") from exc
    if not math.isfinite(percentage) or not 0.0 <= percentage <= 100.0:
        raise ValueError("candidate_percentage must be between 0 and 100")
    return percentage


def _hashes(subject_id: str, *, config_version: str, rollout_step: str) -> tuple[str, int]:
    subject_hash = hashlib.sha256(subject_id.encode("utf-8")).hexdigest()
    assignment_key = f"{config_version}\0{rollout_step}\0{subject_hash}".encode("utf-8")
    bucket = int.from_bytes(hashlib.sha256(assignment_key).digest()[:8], "big") % TRAFFIC_BUCKETS
    return subject_hash, bucket


def assign_traffic(
    subject_id: Any,
    *,
    config: Phase10RolloutConfig,
    mode: str,
    candidate_percentage: float = 0.0,
    rollout_step: str | None = None,
    is_health_check: bool = False,
    is_synthetic: bool = False,
) -> TrafficAssignment:
    """Assign one stable subject without returning or logging its raw identifier."""
    subject = _validated_subject(subject_id)
    if mode not in SUPPORTED_ROLLOUT_MODES:
        raise ValueError("unsupported rollout mode")
    percentage = _validated_percentage(candidate_percentage)
    if mode == MODE_SHADOW and percentage != 0.0:
        raise ValueError("shadow mode requires candidate_percentage=0")
    if mode == MODE_PROMOTED and percentage != 100.0:
        raise ValueError("promoted mode requires candidate_percentage=100")
    if mode == MODE_ROLLBACK and percentage != 0.0:
        raise ValueError("rollback mode requires candidate_percentage=0")

    step = str(rollout_step if rollout_step is not None else f"{mode}:{percentage:g}")
    if not step.strip() or len(step) > 128:
        raise ValueError("rollout_step must be non-empty and at most 128 characters")
    subject_hash, bucket = _hashes(subject, config_version=config.config_version, rollout_step=step)
    metrics_eligible = not (is_health_check or is_synthetic)

    force_control_reason = ""
    if config.kill_switch:
        force_control_reason = "kill_switch"
    elif not config.candidate_enabled and mode in {MODE_CANARY, MODE_PROMOTED}:
        force_control_reason = "candidate_disabled"
    elif config.environment not in config.eligible_environments:
        force_control_reason = "environment_not_eligible"

    if force_control_reason:
        served_variant = VARIANT_CONTROL
        evaluate_candidate = False
        reason = force_control_reason
    elif mode == MODE_SHADOW:
        served_variant = VARIANT_CONTROL
        evaluate_candidate = True
        reason = "shadow_control_served"
    elif mode == MODE_ROLLBACK:
        served_variant = VARIANT_CONTROL
        evaluate_candidate = False
        reason = "rollback_control"
    elif mode == MODE_PROMOTED:
        served_variant = VARIANT_CANDIDATE
        evaluate_candidate = False
        reason = "runtime_promoted"
    else:
        threshold = round(percentage * TRAFFIC_BUCKETS / 100.0)
        served_variant = VARIANT_CANDIDATE if bucket < threshold else VARIANT_CONTROL
        evaluate_candidate = False
        reason = "canary_bucket_candidate" if served_variant == VARIANT_CANDIDATE else "canary_bucket_control"

    served_retriever = (
        config.candidate_retriever if served_variant == VARIANT_CANDIDATE else config.control_retriever
    )
    return TrafficAssignment(
        mode=mode,
        served_variant=served_variant,
        served_retriever=served_retriever,
        evaluate_candidate=evaluate_candidate,
        candidate_percentage=percentage,
        bucket=bucket,
        reason=reason,
        config_version=config.config_version,
        config_fingerprint=config.fingerprint,
        subject_sha256=subject_hash,
        include_in_user_metrics=metrics_eligible,
    )


split_traffic = assign_traffic
