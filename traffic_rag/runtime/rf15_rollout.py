"""Fail-closed RF15 rollout assignment primitives.

This module deliberately has no dependency on the API or runtime orchestration
layers.  A caller creates exactly one :class:`RF15DecisionContext` at request
intake and passes that frozen value through clarification and answer execution.

Owner identity and the assignment secret are input-only.  The decision contains
only a domain-separated HMAC subject, so raw IP, device cookies, owner values,
and prompts cannot leak through its representation or safe serialization.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any


RF15_ROLLOUT_SCHEMA_VERSION = "rf15-rollout-decision-v1"
RF15_CONFIG_SCHEMA_VERSION = "rf15-rollout-config-v1"
RF15_COHORT_BUCKETS = 10_000
RF15_MIN_ASSIGNMENT_SECRET_BYTES = 32

RESPONSE_PATH_CONTROL = "control"
RESPONSE_PATH_CANDIDATE = "candidate"

REASON_MODE_OFF = "mode_off"
REASON_SHADOW_ONLY = "shadow_only"
REASON_CANARY_CANDIDATE = "canary_candidate"
REASON_CANARY_CONTROL = "canary_control"
REASON_SERVE_ELIGIBLE = "serve_eligible"
REASON_KILL_SWITCH = "kill_switch"
REASON_INVALID_CONFIG = "invalid_config"
REASON_INVALID_ASSIGNMENT_MATERIAL = "invalid_assignment_material"
REASON_NOT_ELIGIBLE = "not_eligible"

ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE = "outside_reviewed_scope"
ELIGIBILITY_PROTECTED_BYPASS = "protected_exact_or_validity_bypass"
ELIGIBILITY_PLANNER_NOT_READY = "planner_not_ready"
ELIGIBILITY_CONTRACT_BOUNDS = "contract_bounds_exceeded"
ELIGIBILITY_PROVIDER_BUDGET = "provider_budget_not_reserved"

_OWNER_HMAC_RE = re.compile(r"^[0-9a-f]{64}$")
_FINGERPRINT_RE = re.compile(r"^[0-9a-f]{64}$")
_CONFIG_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_COHORT_SUBJECT_DOMAIN = b"traffic-rag:rf15:cohort-subject:v1\0"
_ASSIGNMENT_ERROR_CODES = frozenset(
    {
        "owner_hmac_invalid",
        "assignment_secret_invalid",
        "assignment_secret_too_short",
        "config_version_invalid",
        "rollout_step_invalid",
    }
)


class RF15Mode(StrEnum):
    """Mutually exclusive RF15 core rollout modes."""

    OFF = "off"
    SHADOW = "shadow"
    CANARY = "canary"
    SERVE = "serve"


def _mode_value(value: RF15Mode | str) -> str:
    if isinstance(value, RF15Mode):
        return value.value
    return value if isinstance(value, str) else "<invalid>"


def _safe_mode_value(value: RF15Mode | str) -> str:
    rendered = _mode_value(value)
    return rendered if rendered in {mode.value for mode in RF15Mode} else "invalid"


def _finite_percent(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    rendered = float(value)
    return rendered if math.isfinite(rendered) else None


def _percent_fingerprint_value(value: object) -> str:
    rendered = _finite_percent(value)
    if rendered is None:
        return "<invalid>"
    return format(rendered, ".8f").rstrip("0").rstrip(".") or "0"


def _safe_label(value: object) -> str:
    return value if isinstance(value, str) and _CONFIG_LABEL_RE.fullmatch(value) else ""


@dataclass(frozen=True, slots=True)
class RF15RolloutConfig:
    """Sealed rollout inputs.

    ``config_fingerprint`` authenticates accidental/torn configuration changes;
    it is not a replacement for deployment-secret protection.  The assignment
    secret is intentionally supplied only to :func:`decide_rf15_rollout` and is
    excluded from both this object and the fingerprint.
    """

    mode: RF15Mode | str = RF15Mode.OFF
    canary_percent: float = 0.0
    kill_switch: bool = False
    config_version: str = "rf15-default-off"
    rollout_step: str = "rf15:off"
    config_fingerprint: str = ""

    @classmethod
    def sealed(
        cls,
        *,
        mode: RF15Mode | str = RF15Mode.OFF,
        canary_percent: float | None = None,
        kill_switch: bool = False,
        config_version: str = "rf15-default-off",
        rollout_step: str = "rf15:off",
    ) -> "RF15RolloutConfig":
        """Build a config with its deterministic SHA-256 fingerprint attached."""

        rendered_mode = _mode_value(mode)
        if canary_percent is None:
            canary_percent = 100.0 if rendered_mode == RF15Mode.SERVE.value else 0.0
        provisional = cls(
            mode=mode,
            canary_percent=canary_percent,
            kill_switch=kill_switch,
            config_version=config_version,
            rollout_step=rollout_step,
        )
        return replace(provisional, config_fingerprint=provisional.computed_fingerprint)

    @property
    def computed_fingerprint(self) -> str:
        payload = {
            "canary_percent": _percent_fingerprint_value(self.canary_percent),
            "config_version": self.config_version
            if isinstance(self.config_version, str)
            else "<invalid>",
            "kill_switch": self.kill_switch
            if isinstance(self.kill_switch, bool)
            else "<invalid>",
            "mode": _mode_value(self.mode),
            "rollout_step": self.rollout_step
            if isinstance(self.rollout_step, str)
            else "<invalid>",
            "schema_version": RF15_CONFIG_SCHEMA_VERSION,
        }
        canonical = json.dumps(
            payload,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()

    @property
    def validation_errors(self) -> tuple[str, ...]:
        errors: list[str] = []
        mode_value = _mode_value(self.mode)
        valid_modes = {mode.value for mode in RF15Mode}
        percent = _finite_percent(self.canary_percent)

        if mode_value not in valid_modes:
            errors.append("mode_invalid")
        if not isinstance(self.kill_switch, bool):
            errors.append("kill_switch_invalid")
        if percent is None:
            errors.append("canary_percent_invalid")
        elif not 0.0 <= percent <= 100.0:
            errors.append("canary_percent_out_of_range")
        elif (
            mode_value in {RF15Mode.OFF.value, RF15Mode.SHADOW.value}
            and percent != 0.0
        ):
            errors.append("canary_percent_must_be_zero")
        elif mode_value == RF15Mode.SERVE.value and percent != 100.0:
            errors.append("serve_percent_must_be_100")

        if not isinstance(self.config_version, str) or not _CONFIG_LABEL_RE.fullmatch(
            self.config_version
        ):
            errors.append("config_version_invalid")
        if not isinstance(self.rollout_step, str) or not _CONFIG_LABEL_RE.fullmatch(
            self.rollout_step
        ):
            errors.append("rollout_step_invalid")

        supplied_fingerprint = (
            self.config_fingerprint.casefold()
            if isinstance(self.config_fingerprint, str)
            else ""
        )
        if not _FINGERPRINT_RE.fullmatch(supplied_fingerprint):
            errors.append("config_fingerprint_invalid")
        elif not hmac.compare_digest(
            supplied_fingerprint,
            self.computed_fingerprint,
        ):
            errors.append("config_fingerprint_mismatch")
        return tuple(errors)

    @property
    def is_valid(self) -> bool:
        return not self.validation_errors


@dataclass(frozen=True, slots=True)
class RF15CandidateEligibility:
    """Reviewed-scope and execution guards evaluated before RF15 assignment."""

    reviewed_scope: bool
    protected_bypass: bool = False
    planner_ready: bool = True
    within_contract_bounds: bool = True
    provider_budget_reserved: bool = True

    def __post_init__(self) -> None:
        values = (
            self.reviewed_scope,
            self.protected_bypass,
            self.planner_ready,
            self.within_contract_bounds,
            self.provider_budget_reserved,
        )
        if not all(isinstance(value, bool) for value in values):
            raise ValueError("RF15 eligibility fields must be booleans")

    @property
    def rejection_reasons(self) -> tuple[str, ...]:
        reasons: list[str] = []
        if self.protected_bypass:
            reasons.append(ELIGIBILITY_PROTECTED_BYPASS)
        if not self.reviewed_scope:
            reasons.append(ELIGIBILITY_OUTSIDE_REVIEWED_SCOPE)
        if not self.planner_ready:
            reasons.append(ELIGIBILITY_PLANNER_NOT_READY)
        if not self.within_contract_bounds:
            reasons.append(ELIGIBILITY_CONTRACT_BOUNDS)
        if not self.provider_budget_reserved:
            reasons.append(ELIGIBILITY_PROVIDER_BUDGET)
        return tuple(reasons)

    @property
    def candidate_eligible(self) -> bool:
        return not self.rejection_reasons


@dataclass(frozen=True, slots=True)
class RF15CohortAssignment:
    """Pseudonymous sticky cohort material safe for bounded telemetry."""

    bucket: int
    subject_hmac: str = field(repr=False)

    def __post_init__(self) -> None:
        if isinstance(self.bucket, bool) or not 0 <= self.bucket < RF15_COHORT_BUCKETS:
            raise ValueError("RF15 cohort bucket is out of range")
        if not _OWNER_HMAC_RE.fullmatch(self.subject_hmac):
            raise ValueError("RF15 cohort subject must be a SHA-256 HMAC")


@dataclass(frozen=True, slots=True)
class RF15DecisionContext:
    """One immutable RF15 decision to share across every request layer."""

    schema_version: str
    configured_mode: str
    effective_mode: RF15Mode
    response_path: str
    run_shadow: bool
    candidate_eligible: bool
    candidate_assigned: bool
    control_assigned: bool
    eligibility_reasons: tuple[str, ...]
    decision_reason: str
    canary_percent: float
    cohort_bucket: int | None
    cohort_subject_hmac: str | None = field(repr=False)
    config_version: str
    rollout_step: str
    config_fingerprint: str | None
    kill_switch_active: bool
    config_errors: tuple[str, ...] = ()
    assignment_error: str | None = None

    def __post_init__(self) -> None:
        if self.schema_version != RF15_ROLLOUT_SCHEMA_VERSION:
            raise ValueError("unsupported RF15 decision schema")
        if self.response_path not in {
            RESPONSE_PATH_CONTROL,
            RESPONSE_PATH_CANDIDATE,
        }:
            raise ValueError("invalid RF15 response path")
        if self.candidate_assigned == self.control_assigned:
            raise ValueError("exactly one RF15 response assignment is required")
        if self.candidate_assigned != (
            self.response_path == RESPONSE_PATH_CANDIDATE
        ):
            raise ValueError("candidate assignment and response path disagree")
        if self.run_shadow and (
            self.candidate_assigned or self.effective_mode != RF15Mode.SHADOW
        ):
            raise ValueError("shadow work cannot serve the RF15 candidate")
        if self.candidate_assigned and not self.candidate_eligible:
            raise ValueError("an ineligible request cannot serve the RF15 candidate")
        if (self.cohort_bucket is None) != (self.cohort_subject_hmac is None):
            raise ValueError("RF15 cohort bucket and subject must be present together")
        if self.cohort_bucket is not None and (
            isinstance(self.cohort_bucket, bool)
            or not 0 <= self.cohort_bucket < RF15_COHORT_BUCKETS
        ):
            raise ValueError("RF15 cohort bucket is out of range")
        if (
            self.cohort_subject_hmac is not None
            and not _OWNER_HMAC_RE.fullmatch(self.cohort_subject_hmac)
        ):
            raise ValueError("RF15 cohort subject must be a SHA-256 HMAC")

    @property
    def serve_candidate(self) -> bool:
        return self.candidate_assigned

    @property
    def run_rf15(self) -> bool:
        return self.run_shadow or self.candidate_assigned

    @property
    def provider_calls_allowed(self) -> bool:
        """Shadow and control decisions must never add provider calls."""

        return self.candidate_assigned

    def to_safe_dict(self) -> dict[str, Any]:
        """Return an allowlisted payload with no raw identity or secret fields."""

        return {
            "schema_version": self.schema_version,
            "configured_mode": self.configured_mode,
            "effective_mode": self.effective_mode.value,
            "response_path": self.response_path,
            "run_shadow": self.run_shadow,
            "candidate_eligible": self.candidate_eligible,
            "candidate_assigned": self.candidate_assigned,
            "control_assigned": self.control_assigned,
            "eligibility_reasons": list(self.eligibility_reasons),
            "decision_reason": self.decision_reason,
            "canary_percent": self.canary_percent,
            "cohort_bucket": self.cohort_bucket,
            "cohort_subject_hmac": self.cohort_subject_hmac,
            "config_version": self.config_version,
            "rollout_step": self.rollout_step,
            "config_fingerprint": self.config_fingerprint,
            "kill_switch_active": self.kill_switch_active,
            "config_errors": list(self.config_errors),
            "assignment_error": self.assignment_error,
        }


def derive_sticky_cohort(
    *,
    owner_hmac: str,
    assignment_secret: str | bytes,
    config_version: str,
    rollout_step: str,
) -> RF15CohortAssignment:
    """Derive a sticky bucket without retaining the supplied owner identity."""

    if not isinstance(owner_hmac, str) or not _OWNER_HMAC_RE.fullmatch(
        owner_hmac.casefold()
    ):
        raise ValueError("owner_hmac_invalid")
    if isinstance(assignment_secret, str):
        try:
            secret = assignment_secret.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("assignment_secret_invalid") from exc
    elif isinstance(assignment_secret, bytes):
        secret = assignment_secret
    else:
        raise ValueError("assignment_secret_invalid")
    if len(secret) < RF15_MIN_ASSIGNMENT_SECRET_BYTES:
        raise ValueError("assignment_secret_too_short")
    if not isinstance(config_version, str) or not _CONFIG_LABEL_RE.fullmatch(
        config_version
    ):
        raise ValueError("config_version_invalid")
    if not isinstance(rollout_step, str) or not _CONFIG_LABEL_RE.fullmatch(
        rollout_step
    ):
        raise ValueError("rollout_step_invalid")

    message = (
        _COHORT_SUBJECT_DOMAIN
        + config_version.encode("utf-8")
        + b"\0"
        + rollout_step.encode("utf-8")
        + b"\0"
        + owner_hmac.casefold().encode("ascii")
    )
    digest = hmac.new(secret, message, hashlib.sha256).digest()
    return RF15CohortAssignment(
        bucket=int.from_bytes(digest[:8], "big") % RF15_COHORT_BUCKETS,
        subject_hmac=digest.hex(),
    )


def _safe_fingerprint(config: RF15RolloutConfig) -> str | None:
    if not isinstance(config.config_fingerprint, str):
        return None
    rendered = config.config_fingerprint.casefold()
    return rendered if _FINGERPRINT_RE.fullmatch(rendered) else None


def _context(
    *,
    config: RF15RolloutConfig,
    eligibility: RF15CandidateEligibility,
    effective_mode: RF15Mode,
    response_path: str,
    run_shadow: bool,
    candidate_assigned: bool,
    decision_reason: str,
    cohort: RF15CohortAssignment | None = None,
    config_errors: tuple[str, ...] = (),
    assignment_error: str | None = None,
) -> RF15DecisionContext:
    percent = _finite_percent(config.canary_percent)
    return RF15DecisionContext(
        schema_version=RF15_ROLLOUT_SCHEMA_VERSION,
        configured_mode=_safe_mode_value(config.mode),
        effective_mode=effective_mode,
        response_path=response_path,
        run_shadow=run_shadow,
        candidate_eligible=eligibility.candidate_eligible,
        candidate_assigned=candidate_assigned,
        control_assigned=not candidate_assigned,
        eligibility_reasons=eligibility.rejection_reasons,
        decision_reason=decision_reason,
        canary_percent=percent if percent is not None else 0.0,
        cohort_bucket=cohort.bucket if cohort is not None else None,
        cohort_subject_hmac=cohort.subject_hmac if cohort is not None else None,
        config_version=_safe_label(config.config_version),
        rollout_step=_safe_label(config.rollout_step),
        config_fingerprint=_safe_fingerprint(config),
        kill_switch_active=config.kill_switch is True,
        config_errors=config_errors,
        assignment_error=assignment_error,
    )


def decide_rf15_rollout(
    *,
    config: RF15RolloutConfig,
    eligibility: RF15CandidateEligibility,
    owner_hmac: str = "",
    assignment_secret: str | bytes = b"",
) -> RF15DecisionContext:
    """Create the single fail-closed RF15 decision for a request.

    Decision ordering is security-significant:

    1. a strict boolean kill switch always selects control;
    2. invalid or fingerprint-mismatched config selects control;
    3. ``off`` selects control without needing assignment material;
    4. all active modes require a valid HMAC owner and assignment secret;
    5. eligibility/protected-route guards run before mode assignment.
    """

    config_errors = config.validation_errors

    if config.kill_switch is True:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.OFF,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=False,
            candidate_assigned=False,
            decision_reason=REASON_KILL_SWITCH,
            config_errors=config_errors,
        )

    if config_errors:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.OFF,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=False,
            candidate_assigned=False,
            decision_reason=REASON_INVALID_CONFIG,
            config_errors=config_errors,
        )

    mode = RF15Mode(_mode_value(config.mode))
    if mode == RF15Mode.OFF:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.OFF,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=False,
            candidate_assigned=False,
            decision_reason=REASON_MODE_OFF,
        )

    try:
        cohort = derive_sticky_cohort(
            owner_hmac=owner_hmac,
            assignment_secret=assignment_secret,
            config_version=config.config_version,
            rollout_step=config.rollout_step,
        )
    except ValueError as exc:
        error_code = str(exc)
        if error_code not in _ASSIGNMENT_ERROR_CODES:
            error_code = "assignment_material_invalid"
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.OFF,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=False,
            candidate_assigned=False,
            decision_reason=REASON_INVALID_ASSIGNMENT_MATERIAL,
            assignment_error=error_code,
        )

    if not eligibility.candidate_eligible:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=mode,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=False,
            candidate_assigned=False,
            decision_reason=REASON_NOT_ELIGIBLE,
            cohort=cohort,
        )

    if mode == RF15Mode.SHADOW:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.SHADOW,
            response_path=RESPONSE_PATH_CONTROL,
            run_shadow=True,
            candidate_assigned=False,
            decision_reason=REASON_SHADOW_ONLY,
            cohort=cohort,
        )

    if mode == RF15Mode.SERVE:
        return _context(
            config=config,
            eligibility=eligibility,
            effective_mode=RF15Mode.SERVE,
            response_path=RESPONSE_PATH_CANDIDATE,
            run_shadow=False,
            candidate_assigned=True,
            decision_reason=REASON_SERVE_ELIGIBLE,
            cohort=cohort,
        )

    threshold = int(float(config.canary_percent) * RF15_COHORT_BUCKETS / 100.0)
    candidate_assigned = cohort.bucket < threshold
    return _context(
        config=config,
        eligibility=eligibility,
        effective_mode=RF15Mode.CANARY,
        response_path=(
            RESPONSE_PATH_CANDIDATE
            if candidate_assigned
            else RESPONSE_PATH_CONTROL
        ),
        run_shadow=False,
        candidate_assigned=candidate_assigned,
        decision_reason=(
            REASON_CANARY_CANDIDATE
            if candidate_assigned
            else REASON_CANARY_CONTROL
        ),
        cohort=cohort,
    )
