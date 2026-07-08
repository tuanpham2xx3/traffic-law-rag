"""RF5 gradual-rollout helpers for framework_scenario_candidate."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.config import ConfigError, ProductionConfig
from traffic_rag.query_understanding.scenario_router import build_scenario_route
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF5"
OBSERVATION_SCHEMA_VERSION = "rf5-framework-scenario-gradual-rollout-observation-v1"
ROUTER_ACCESS_SCHEMA_VERSION = "rf5-framework-scenario-router-access-v1"
ROLLBACK_SCHEMA_VERSION = "rf5-framework-scenario-live-rollback-v1"
CONFIG_VERSION = "rf5-framework-scenario-gradual-rollout-v1"
ROLLOUT_STEP = "rf5:rollout_live_evidence"
CAPTURE_MODE_LIVE_RUNTIME = "live_runtime"
CAPTURE_SOURCE_OBSERVATION = "framework_scenario_rollout_runtime"
CAPTURE_SOURCE_ROUTER = "framework_scenario_rollout_router"
TRAFFIC_MODE_STAGING = "staging"
TRAFFIC_MODE_PRODUCTION_OPT_IN = "production_opt_in"
MODE_DISABLED = "disabled"
VALID_MODES = {MODE_DISABLED, TRAFFIC_MODE_STAGING, TRAFFIC_MODE_PRODUCTION_OPT_IN}
STAGE_DISABLED = "disabled"
STAGE_1 = "stage_1"
STAGE_2 = "stage_2"
VALID_STAGES = {STAGE_DISABLED, STAGE_1, STAGE_2}
STAGE_PERCENT = {STAGE_DISABLED: 0.0, STAGE_1: 5.0, STAGE_2: 10.0}
ASSIGNMENT_MODE_DETERMINISTIC = "deterministic_percent"
ASSIGNMENT_MODE_STAGING_ALLOWLIST = "staging_allowlist"
ASSIGNMENT_MODE_PRODUCTION_ALLOWLIST = "production_opt_in_allowlist"
MAX_TRAFFIC_PERCENT = 10.0
TRAFFIC_BUCKETS = 10_000

QUERY_TYPE_SCENARIO = "natural_scenario_lookup"
QUERY_TYPE_EXACT = "exact_citation_lookup"
QUERY_TYPE_VALIDITY = "validity_lookup"
QUERY_TYPE_AMBIGUOUS = "ambiguous"

ASSIGNMENT_CANDIDATE = "canary_bucket_candidate"
ASSIGNMENT_CONTROL = "canary_bucket_control"
REASON_PROTECTED_BYPASS = "protected_route_bypass"
REASON_LOW_CONFIDENCE = "low_confidence_fallback"
REASON_KILL_SWITCH = "kill_switch"
REASON_CANDIDATE_DISABLED = "candidate_disabled"
REASON_CONFIG_ERROR = "config_error_sanitized"
REASON_ALLOWLIST_MISS = "allowlist_miss"

HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
)
FORBIDDEN_ARTIFACT_KEYS = {
    "access_token",
    "answer",
    "answerText",
    "answer_text",
    "authorization",
    "cookie",
    "email",
    "full_answer",
    "ip_address",
    "messages",
    "phone",
    "prompt",
    "providerPayload",
    "provider_payload",
    "rawAnswer",
    "rawChunkText",
    "rawPrompt",
    "rawQuery",
    "raw_answer",
    "raw_chunk_text",
    "raw_prompt",
    "raw_query",
    "refresh_token",
    "retrieval_queries",
    "retrieval_query",
    "session_id",
    "source_span",
    "userQuery",
    "user_id",
}
OWNER_APPROVAL_ALLOWED_FIELDS = {
    "approval_scope",
    "approval_type",
    "approved_at",
    "approved_by",
    "bounded_exposure",
    "campaign",
    "candidate_route",
    "rollout_config_fingerprint",
    "decision_requested",
    "explicit_non_approval",
    "notes",
    "owner_id",
    "rollback_owner",
}
BOUNDED_EXPOSURE_ALLOWED_FIELDS = {
    "allowed_subjects",
    "max_candidate_observations",
    "max_candidate_percent",
    "max_duration_minutes",
    "min_candidate_observations",
    "min_control_observations",
    "stages",
    "max_total_duration_minutes",
}
REQUIRED_NON_APPROVALS = {
    "automatic_default_promotion",
    "unbounded_rollout",
    "langgraph_enablement",
    "graphiti_enablement",
    "removing_bm25_safe_router",
    "changing_rollback_route",
}
ALLOWLIST_ALLOWED_FIELDS = {
    "allowed_subject_sha256",
    "campaign",
    "config_fingerprint",
    "expires_at",
    "max_candidate_percent",
    "mode",
    "subject_hash_algorithm",
    "window_id",
}
OBSERVATION_ALLOWED_KEYS = {
    "assignment_mode",
    "campaign",
    "candidate_assigned",
    "capture_mode",
    "capture_source",
    "citation_precision_proxy",
    "config_fingerprint",
    "control_assigned",
    "cross_issue_citation_count",
    "exact_citation_set_mismatch_count",
    "fallback_reason",
    "fallback_used",
    "hard_reject_violation_count",
    "issue_count",
    "latency_ms",
    "query_type",
    "redaction_version",
    "request_id",
    "route_decision",
    "runtime_answer_observed",
    "schema_version",
    "served_retriever",
    "served_route",
    "stage",
    "supported_issue_count",
    "timestamp",
    "traffic_mode",
    "unsupported_issue_answer_count",
    "unsupported_issue_count",
    "validity_case_failure_count",
    "window_id",
}
ROUTER_ALLOWED_KEYS = {
    "assignment_bucket",
    "assignment_mode",
    "assignment_percent",
    "assignment_reason",
    "campaign",
    "capture_mode",
    "capture_source",
    "config_fingerprint",
    "framework_rollout_eligible",
    "kill_switch_active",
    "protected_route_bypass",
    "query_type",
    "request_id",
    "route_decision",
    "runtime_answer_observed",
    "schema_version",
    "served_retriever",
    "served_route",
    "stage",
    "subject_sha256",
    "timestamp",
    "traffic_mode",
    "window_id",
}
ROLLBACK_TOP_LEVEL_KEYS = {
    "campaign",
    "candidate_route",
    "capture_mode",
    "capture_source",
    "config_fingerprint",
    "events",
    "rollback_route",
    "runtime_answer_observed",
    "schema_version",
    "stage",
    "traffic_mode",
    "window_id",
}
ROLLBACK_EVENT_KEYS = {"event", "pass", "request_id", "served_route", "timestamp"}


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256_text(canonical)


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and HEX_SHA256_RE.fullmatch(value.strip().casefold()) is not None


def _bool_from_env(name: str, value: str | None, *, default: bool = False) -> bool:
    raw = value.strip().casefold() if isinstance(value, str) else ""
    if not raw:
        return default
    if raw in {"1", "true", "yes", "y", "on"}:
        return True
    if raw in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


def _float_from_env(name: str, value: str | None, *, required: bool = True, default: float = 0.0) -> float:
    raw = value.strip() if isinstance(value, str) else ""
    if not raw:
        if required:
            raise ValueError(f"{name} is required")
        return default
    if raw.casefold() in {"true", "false"}:
        raise ValueError(f"{name} must be a number")
    try:
        result = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


@dataclass(frozen=True)
class FrameworkScenarioRolloutConfig:
    environment: str = "local"
    mode: str = MODE_DISABLED
    stage: str = STAGE_DISABLED
    candidate_route: str = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
    control_route: str = RETRIEVER_BM25_SAFE_ROUTER
    exact_validity_route: str = RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
    rollback_route: str = RETRIEVER_BM25_SAFE_ROUTER
    rollout_enabled: bool = False
    candidate_disabled: bool = False
    kill_switch: bool = False
    percent: float = 0.0
    max_percent: float = MAX_TRAFFIC_PERCENT
    log_dir: str = ""
    window_id: str = ""
    config_version: str = CONFIG_VERSION
    rollout_step: str = ROLLOUT_STEP
    allowlist_path: str = ""
    config_error: str | None = None

    def __post_init__(self) -> None:
        if self.candidate_route != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
            raise ValueError("candidate_route must be framework_scenario_candidate")
        if self.control_route != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("control_route must be bm25_safe_router")
        if self.exact_validity_route != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            raise ValueError("exact_validity_route must be bm25_validity_location_locked_candidate")
        if self.rollback_route != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("rollback_route must be bm25_safe_router")
        if self.mode not in VALID_MODES:
            raise ValueError("mode must be disabled, staging, or production_opt_in")
        if self.stage not in VALID_STAGES:
            raise ValueError("stage must be disabled, stage_1, or stage_2")
        if not all(isinstance(value, bool) for value in (self.rollout_enabled, self.candidate_disabled, self.kill_switch)):
            raise ValueError("rollout_enabled, candidate_disabled, and kill_switch must be booleans")
        for name, value in (("percent", self.percent), ("max_percent", self.max_percent)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{name} must be a finite number")
        if not 0.0 <= float(self.percent) <= float(self.max_percent) <= MAX_TRAFFIC_PERCENT:
            raise ValueError("percent must satisfy 0 <= percent <= max_percent <= 10")
        if self.rollout_enabled and self.stage == STAGE_DISABLED:
            raise ValueError("stage cannot be disabled when enabled")
        if not self.rollout_enabled and self.stage != STAGE_DISABLED:
            raise ValueError("stage must be disabled when rollout is disabled")
        if float(self.percent) != STAGE_PERCENT[self.stage]:
            raise ValueError("percent must match rollout stage policy")
        if self.rollout_enabled and not self.window_id.strip():
            raise ValueError("window_id is required when enabled")
        if self.rollout_enabled and not self.log_dir.strip():
            raise ValueError("log_dir is required when enabled")
        if self.mode == TRAFFIC_MODE_PRODUCTION_OPT_IN and not self.allowlist_path.strip():
            raise ValueError("allowlist_path is required for production_opt_in")
        if self.rollout_enabled and self.mode == MODE_DISABLED:
            raise ValueError("mode cannot be disabled when enabled")
        if not self.config_version.strip() or not self.rollout_step.strip():
            raise ValueError("config_version and rollout_step are required")

    @property
    def traffic_mode(self) -> str:
        return TRAFFIC_MODE_STAGING if self.mode == MODE_DISABLED else self.mode

    @property
    def fingerprint(self) -> str:
        return fingerprint_payload(self.to_dict(include_fingerprint=False, include_error=False))

    def to_dict(self, *, include_fingerprint: bool = True, include_error: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if not include_error:
            payload.pop("config_error", None)
        if include_fingerprint:
            payload["fingerprint"] = self.fingerprint
        return payload


@dataclass(frozen=True)
class FrameworkScenarioRolloutAssignment:
    request_id: str
    window_id: str
    stage: str
    traffic_mode: str
    capture_mode: str
    assignment_mode: str
    served_route: str
    served_retriever: str
    query_type: str
    route_decision: str
    candidate_assigned: bool
    control_assigned: bool
    framework_rollout_eligible: bool
    protected_route_bypass: bool
    assignment_percent: float
    assignment_bucket: int
    assignment_reason: str
    subject_sha256: str
    config_fingerprint: str
    kill_switch_active: bool
    runtime_answer_observed: bool = True
    fallback_used: bool = False
    fallback_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_rollout_config(
    *,
    rollout_enabled: bool = False,
    mode: str = MODE_DISABLED,
    stage: str = STAGE_DISABLED,
    percent: float = 0.0,
    log_dir: str = "",
    window_id: str = "",
    kill_switch: bool = False,
    candidate_disabled: bool = False,
    allowlist_path: str = "",
) -> FrameworkScenarioRolloutConfig:
    return FrameworkScenarioRolloutConfig(
        rollout_enabled=rollout_enabled,
        mode=mode,
        stage=stage,
        percent=percent,
        log_dir=log_dir,
        window_id=window_id,
        kill_switch=kill_switch,
        candidate_disabled=candidate_disabled,
        allowlist_path=allowlist_path,
    )


def _disabled_config(error: str) -> FrameworkScenarioRolloutConfig:
    return FrameworkScenarioRolloutConfig(rollout_enabled=False, percent=0.0, config_error=error)


def config_from_env(env: Mapping[str, str] | None = None) -> FrameworkScenarioRolloutConfig:
    values = {} if env is None else env
    prefix = "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_"
    try:
        enabled = _bool_from_env(prefix + "ENABLED", values.get(prefix + "ENABLED"), default=False)
        mode = str(values.get(prefix + "MODE") or MODE_DISABLED)
        stage = str(values.get(prefix + "STAGE") or STAGE_DISABLED)
        kill_switch = _bool_from_env(prefix + "KILL_SWITCH", values.get(prefix + "KILL_SWITCH"), default=False)
        candidate_disabled = _bool_from_env(prefix + "CANDIDATE_DISABLED", values.get(prefix + "CANDIDATE_DISABLED"), default=False)
        percent = _float_from_env(prefix + "PERCENT", values.get(prefix + "PERCENT"), required=enabled, default=0.0)
        max_percent = _float_from_env(prefix + "MAX_PERCENT", values.get(prefix + "MAX_PERCENT"), required=False, default=MAX_TRAFFIC_PERCENT)
        config = FrameworkScenarioRolloutConfig(
            rollout_enabled=enabled,
            mode=mode,
            stage=stage,
            percent=percent,
            max_percent=max_percent,
            log_dir=str(values.get(prefix + "LOG_DIR") or ""),
            window_id=str(values.get(prefix + "WINDOW_ID") or ""),
            config_version=str(values.get(prefix + "CONFIG_VERSION") or CONFIG_VERSION),
            kill_switch=kill_switch,
            candidate_disabled=candidate_disabled,
            allowlist_path=str(values.get(prefix + "ALLOWLIST_PATH") or ""),
        )
        expected = str(values.get(prefix + "CONFIG_FINGERPRINT") or "")
        if enabled and not expected:
            raise ValueError("missing_config_fingerprint")
        if enabled and expected != config.fingerprint:
            raise ValueError("config_fingerprint_mismatch")
        return config
    except ValueError as exc:
        return _disabled_config(str(exc).replace(" ", "_"))


def _query_type(route_decision: str, reason: str, query: str) -> str:
    if route_decision == "scenario_decomposed":
        return QUERY_TYPE_SCENARIO
    if route_decision == "bypass_legal_location":
        normalized = str(query).casefold()
        validity_hints = ("validity", "hieu luc", "hiÃ¡Â»â€¡u lÃ¡Â»Â±c", "con hieu", "cÃƒÂ²n hiÃ¡Â»â€¡u", "het hieu", "hÃ¡ÂºÂ¿t hiÃ¡Â»â€¡u")
        return QUERY_TYPE_VALIDITY if "validity" in str(reason).casefold() or any(hint in normalized for hint in validity_hints) else QUERY_TYPE_EXACT
    return QUERY_TYPE_AMBIGUOUS


def _hash_subject(subject_id: str, config: FrameworkScenarioRolloutConfig) -> tuple[str, int]:
    if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 1024:
        raise ValueError("subject_id must be a non-empty string of at most 1024 characters")
    subject_sha256 = sha256_text(subject_id)
    assignment_key = f"{config.config_version}\0{config.rollout_step}\0{config.window_id}\0{subject_sha256}".encode("utf-8")
    bucket = int.from_bytes(hashlib.sha256(assignment_key).digest()[:8], "big") % TRAFFIC_BUCKETS
    return subject_sha256, bucket


def _assignment_mode(config: FrameworkScenarioRolloutConfig, allowlist_payload: Mapping[str, Any] | None) -> str:
    if config.mode == TRAFFIC_MODE_PRODUCTION_OPT_IN:
        return ASSIGNMENT_MODE_PRODUCTION_ALLOWLIST
    if allowlist_payload and allowlist_payload.get("allowed_subject_sha256"):
        return ASSIGNMENT_MODE_STAGING_ALLOWLIST
    return ASSIGNMENT_MODE_DETERMINISTIC


def assign_rollout_request(
    *,
    query: str,
    request_id: str,
    subject_id: str,
    config: FrameworkScenarioRolloutConfig,
    allowlist_payload: Mapping[str, Any] | None = None,
    config_fingerprint: str | None = None,
    query_date: str | None = None,
) -> FrameworkScenarioRolloutAssignment:
    plan = build_scenario_route(query, query_date=query_date)
    route_decision = str(plan.decision)
    query_type = _query_type(route_decision, str(plan.reason), query)
    subject_sha256, bucket = _hash_subject(subject_id, config)
    assignment_mode = _assignment_mode(config, allowlist_payload)
    common = {
        "request_id": request_id,
        "window_id": config.window_id or "rf5-window-disabled",
        "stage": config.stage,
        "traffic_mode": config.traffic_mode,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "assignment_mode": assignment_mode,
        "query_type": query_type,
        "route_decision": route_decision,
        "assignment_percent": float(config.percent),
        "assignment_bucket": bucket,
        "subject_sha256": subject_sha256,
        "config_fingerprint": config_fingerprint or config.fingerprint,
        "kill_switch_active": config.kill_switch,
    }
    if config.config_error:
        return FrameworkScenarioRolloutAssignment(
            served_route=config.rollback_route,
            served_retriever=config.rollback_route,
            candidate_assigned=False,
            control_assigned=True,
            framework_rollout_eligible=False,
            protected_route_bypass=False,
            assignment_reason=REASON_CONFIG_ERROR,
            fallback_used=True,
            fallback_reason=config.config_error,
            **common,
        )
    if config.kill_switch:
        return FrameworkScenarioRolloutAssignment(
            served_route=config.rollback_route,
            served_retriever=config.rollback_route,
            candidate_assigned=False,
            control_assigned=True,
            framework_rollout_eligible=False,
            protected_route_bypass=False,
            assignment_reason=REASON_KILL_SWITCH,
            fallback_used=True,
            fallback_reason=REASON_KILL_SWITCH,
            **common,
        )
    if route_decision == "bypass_legal_location":
        return FrameworkScenarioRolloutAssignment(
            served_route=config.exact_validity_route,
            served_retriever=config.exact_validity_route,
            candidate_assigned=False,
            control_assigned=False,
            framework_rollout_eligible=False,
            protected_route_bypass=True,
            assignment_reason=REASON_PROTECTED_BYPASS,
            **common,
        )
    if route_decision != "scenario_decomposed":
        return FrameworkScenarioRolloutAssignment(
            served_route=config.control_route,
            served_retriever=config.control_route,
            candidate_assigned=False,
            control_assigned=True,
            framework_rollout_eligible=False,
            protected_route_bypass=False,
            assignment_reason=REASON_LOW_CONFIDENCE,
            fallback_used=True,
            fallback_reason=REASON_LOW_CONFIDENCE,
            **common,
        )
    if config.candidate_disabled or not config.rollout_enabled or config.percent <= 0.0:
        return FrameworkScenarioRolloutAssignment(
            served_route=config.control_route,
            served_retriever=config.control_route,
            candidate_assigned=False,
            control_assigned=True,
            framework_rollout_eligible=True,
            protected_route_bypass=False,
            assignment_reason=REASON_CANDIDATE_DISABLED,
            fallback_used=config.candidate_disabled,
            fallback_reason=REASON_CANDIDATE_DISABLED if config.candidate_disabled else None,
            **common,
        )
    allowed = None
    if allowlist_payload and isinstance(allowlist_payload.get("allowed_subject_sha256"), list):
        allowed = {str(item).casefold() for item in allowlist_payload.get("allowed_subject_sha256") or []}
    if config.mode == TRAFFIC_MODE_PRODUCTION_OPT_IN and (not allowed or subject_sha256 not in allowed):
        return FrameworkScenarioRolloutAssignment(
            served_route=config.control_route,
            served_retriever=config.control_route,
            candidate_assigned=False,
            control_assigned=True,
            framework_rollout_eligible=True,
            protected_route_bypass=False,
            assignment_reason=REASON_ALLOWLIST_MISS,
            fallback_used=True,
            fallback_reason=REASON_ALLOWLIST_MISS,
            **common,
        )
    threshold = round(float(config.percent) * TRAFFIC_BUCKETS / 100.0)
    if bucket < threshold:
        return FrameworkScenarioRolloutAssignment(
            served_route=config.candidate_route,
            served_retriever=config.candidate_route,
            candidate_assigned=True,
            control_assigned=False,
            framework_rollout_eligible=True,
            protected_route_bypass=False,
            assignment_reason=ASSIGNMENT_CANDIDATE,
            **common,
        )
    return FrameworkScenarioRolloutAssignment(
        served_route=config.control_route,
        served_retriever=config.control_route,
        candidate_assigned=False,
        control_assigned=True,
        framework_rollout_eligible=True,
        protected_route_bypass=False,
        assignment_reason=ASSIGNMENT_CONTROL,
        **common,
    )


def build_observation_row(
    assignment: FrameworkScenarioRolloutAssignment,
    *,
    latency_ms: float,
    timestamp: str | None = None,
    issue_count: int = 0,
    supported_issue_count: int = 0,
    unsupported_issue_count: int = 0,
    unsupported_issue_answer_count: int = 0,
    cross_issue_citation_count: int = 0,
    hard_reject_violation_count: int = 0,
    validity_case_failure_count: int = 0,
    exact_citation_set_mismatch_count: int = 0,
    citation_precision_proxy: float | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": OBSERVATION_SCHEMA_VERSION,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": CAPTURE_SOURCE_OBSERVATION,
        "traffic_mode": assignment.traffic_mode,
        "runtime_answer_observed": assignment.runtime_answer_observed,
        "assignment_mode": assignment.assignment_mode,
        "request_id": assignment.request_id,
        "timestamp": timestamp or _timestamp(),
        "campaign": CAMPAIGN,
        "window_id": assignment.window_id,
        "stage": assignment.stage,
        "served_route": assignment.served_route,
        "served_retriever": assignment.served_retriever,
        "query_type": assignment.query_type,
        "route_decision": assignment.route_decision,
        "candidate_assigned": assignment.candidate_assigned,
        "control_assigned": assignment.control_assigned,
        "fallback_used": assignment.fallback_used,
        "fallback_reason": assignment.fallback_reason,
        "issue_count": int(issue_count),
        "supported_issue_count": int(supported_issue_count),
        "unsupported_issue_count": int(unsupported_issue_count),
        "unsupported_issue_answer_count": int(unsupported_issue_answer_count),
        "cross_issue_citation_count": int(cross_issue_citation_count),
        "hard_reject_violation_count": int(hard_reject_violation_count),
        "validity_case_failure_count": int(validity_case_failure_count),
        "exact_citation_set_mismatch_count": int(exact_citation_set_mismatch_count),
        "citation_precision_proxy": citation_precision_proxy,
        "latency_ms": float(latency_ms),
        "config_fingerprint": assignment.config_fingerprint,
        "redaction_version": "rf5",
    }


def build_router_access_row(assignment: FrameworkScenarioRolloutAssignment, *, timestamp: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": ROUTER_ACCESS_SCHEMA_VERSION,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": CAPTURE_SOURCE_ROUTER,
        "traffic_mode": assignment.traffic_mode,
        "runtime_answer_observed": assignment.runtime_answer_observed,
        "assignment_mode": assignment.assignment_mode,
        "request_id": assignment.request_id,
        "timestamp": timestamp or _timestamp(),
        "campaign": CAMPAIGN,
        "window_id": assignment.window_id,
        "stage": assignment.stage,
        "route_decision": assignment.route_decision,
        "served_route": assignment.served_route,
        "served_retriever": assignment.served_retriever,
        "assignment_bucket": assignment.assignment_bucket,
        "assignment_percent": assignment.assignment_percent,
        "assignment_reason": assignment.assignment_reason,
        "subject_sha256": assignment.subject_sha256,
        "query_type": assignment.query_type,
        "config_fingerprint": assignment.config_fingerprint,
        "kill_switch_active": assignment.kill_switch_active,
        "framework_rollout_eligible": assignment.framework_rollout_eligible,
        "protected_route_bypass": assignment.protected_route_bypass,
    }


def validate_allowlist(payload: Mapping[str, Any] | None, *, config: FrameworkScenarioRolloutConfig) -> dict[str, Any]:
    if config.mode != TRAFFIC_MODE_PRODUCTION_OPT_IN and not payload:
        return {"present": False, "valid": True, "reason": "not_required", "checks": {"not_required": True}}
    if not isinstance(payload, Mapping) or not payload:
        return {"present": False, "valid": False, "reason": "missing", "checks": {"present": False}}
    unknown = sorted(set(payload) - ALLOWLIST_ALLOWED_FIELDS)
    if unknown:
        return {"present": True, "valid": False, "reason": "unknown_fields", "unknown_fields": unknown, "checks": {}}
    subjects = payload.get("allowed_subject_sha256")
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "window_id": payload.get("window_id") == config.window_id,
        "mode": payload.get("mode") == config.mode,
        "subject_hash_algorithm": payload.get("subject_hash_algorithm") == "sha256",
        "allowed_subject_sha256": isinstance(subjects, list) and all(_is_sha256(item) for item in subjects),
        "max_candidate_percent": isinstance(payload.get("max_candidate_percent"), (int, float))
        and not isinstance(payload.get("max_candidate_percent"), bool)
        and 0.0 <= float(payload.get("max_candidate_percent")) <= MAX_TRAFFIC_PERCENT,
        "expires_at": _parse_timestamp(payload.get("expires_at")),
        "config_fingerprint": payload.get("config_fingerprint") == config.fingerprint,
    }
    return {"present": True, "valid": all(checks.values()), "reason": "valid" if all(checks.values()) else "schema_check_failed", "checks": checks}


def validate_owner_approval(payload: Mapping[str, Any] | None, *, config: FrameworkScenarioRolloutConfig) -> dict[str, Any]:
    if not isinstance(payload, Mapping) or not payload:
        return {"present": False, "valid": False, "reason": "missing", "checks": {}}
    unknown = sorted(set(payload) - OWNER_APPROVAL_ALLOWED_FIELDS)
    if unknown:
        return {"present": True, "valid": False, "reason": "unknown_fields", "unknown_fields": unknown, "checks": {}}
    bounded = payload.get("bounded_exposure") if isinstance(payload.get("bounded_exposure"), Mapping) else {}
    unknown_bounded = sorted(set(bounded) - BOUNDED_EXPOSURE_ALLOWED_FIELDS)
    if unknown_bounded:
        return {"present": True, "valid": False, "reason": "unknown_bounded_exposure_fields", "unknown_fields": unknown_bounded, "checks": {}}
    non_approvals = set(payload.get("explicit_non_approval") or [])
    stages = bounded.get("stages")
    stage_checks = (
        isinstance(stages, list)
        and len(stages) >= 1
        and all(
            isinstance(stage, Mapping)
            and stage.get("stage") in {STAGE_1, STAGE_2}
            and isinstance(stage.get("candidate_percent"), (int, float))
            and float(stage.get("candidate_percent")) == STAGE_PERCENT[str(stage.get("stage"))]
            and isinstance(stage.get("min_candidate_observations"), int)
            and stage.get("min_candidate_observations") >= 1
            and isinstance(stage.get("min_control_observations"), int)
            and stage.get("min_control_observations") >= 1
            for stage in stages
        )
    )
    checks = {
        "campaign": payload.get("campaign") == CAMPAIGN,
        "candidate_route": payload.get("candidate_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "approval_type": payload.get("approval_type") == "gradual_rollout_default_readiness_only",
        "decision_requested": payload.get("decision_requested") == "gradual_rollout_default_readiness",
        "approved_by": isinstance(payload.get("approved_by"), str) and bool(str(payload.get("approved_by")).strip()),
        "owner_id": isinstance(payload.get("owner_id"), str) and bool(str(payload.get("owner_id")).strip()),
        "rollback_owner": isinstance(payload.get("rollback_owner"), str) and bool(str(payload.get("rollback_owner")).strip()),
        "approved_at": _parse_timestamp(payload.get("approved_at")),
        "explicit_non_approval": REQUIRED_NON_APPROVALS.issubset(non_approvals),
        "max_candidate_percent": isinstance(bounded.get("max_candidate_percent"), (int, float)) and float(bounded.get("max_candidate_percent")) <= MAX_TRAFFIC_PERCENT,
        "max_total_duration_minutes": isinstance(bounded.get("max_total_duration_minutes"), int) and bounded.get("max_total_duration_minutes") <= 240,
        "stages": stage_checks,
        "config_fingerprint": payload.get("rollout_config_fingerprint") == config.fingerprint,
    }
    return {"present": True, "valid": all(checks.values()), "reason": "valid" if all(checks.values()) else "schema_check_failed", "checks": checks}


def validate_observation_rows(rows: Iterable[Mapping[str, Any]], *, config_fingerprint: str, window_id: str, stage: str | None = None) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    normalized = list(rows)
    for index, row in enumerate(normalized, start=1):
        path = f"$[{index}]"
        for key in sorted(set(row) - OBSERVATION_ALLOWED_KEYS):
            failures.append({"file": "live_observation_log", "path": f"{path}.{key}", "reason": "unknown_observation_field", "key": key})
        checks = {
            "schema_version": row.get("schema_version") == OBSERVATION_SCHEMA_VERSION,
            "capture_mode": row.get("capture_mode") == CAPTURE_MODE_LIVE_RUNTIME,
            "capture_source": row.get("capture_source") == CAPTURE_SOURCE_OBSERVATION,
            "runtime_answer_observed": row.get("runtime_answer_observed") is True,
            "campaign": row.get("campaign") == CAMPAIGN,
            "window_id": row.get("window_id") == window_id,
            "stage": stage is None or row.get("stage") == stage,
            "request_id": isinstance(row.get("request_id"), str) and bool(str(row.get("request_id")).strip()),
            "timestamp": _parse_timestamp(row.get("timestamp")),
            "served_route": row.get("served_route") in {RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
            "served_retriever": row.get("served_retriever") == row.get("served_route"),
            "query_type": row.get("query_type") in {QUERY_TYPE_SCENARIO, QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY, QUERY_TYPE_AMBIGUOUS},
            "config_fingerprint": row.get("config_fingerprint") == config_fingerprint,
            "latency_ms": isinstance(row.get("latency_ms"), (int, float)) and not isinstance(row.get("latency_ms"), bool) and float(row.get("latency_ms")) >= 0.0,
        }
        for name, passed in checks.items():
            if not passed:
                failures.append({"file": "live_observation_log", "path": f"{path}.{name}", "reason": "schema_check_failed", "key": name})
    return {"valid": not failures, "row_count": len(normalized), "failures": failures}


def validate_router_access_rows(rows: Iterable[Mapping[str, Any]], *, config_fingerprint: str, window_id: str, stage: str | None = None) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    normalized = list(rows)
    for index, row in enumerate(normalized, start=1):
        path = f"$[{index}]"
        for key in sorted(set(row) - ROUTER_ALLOWED_KEYS):
            failures.append({"file": "router_access_log", "path": f"{path}.{key}", "reason": "unknown_router_access_field", "key": key})
        checks = {
            "schema_version": row.get("schema_version") == ROUTER_ACCESS_SCHEMA_VERSION,
            "capture_mode": row.get("capture_mode") == CAPTURE_MODE_LIVE_RUNTIME,
            "capture_source": row.get("capture_source") == CAPTURE_SOURCE_ROUTER,
            "runtime_answer_observed": row.get("runtime_answer_observed") is True,
            "campaign": row.get("campaign") == CAMPAIGN,
            "window_id": row.get("window_id") == window_id,
            "stage": stage is None or row.get("stage") == stage,
            "request_id": isinstance(row.get("request_id"), str) and bool(str(row.get("request_id")).strip()),
            "timestamp": _parse_timestamp(row.get("timestamp")),
            "subject_sha256": _is_sha256(row.get("subject_sha256")),
            "config_fingerprint": row.get("config_fingerprint") == config_fingerprint,
            "assignment_bucket": isinstance(row.get("assignment_bucket"), int) and 0 <= int(row.get("assignment_bucket")) < TRAFFIC_BUCKETS,
            "served_route": row.get("served_route") in {RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE, RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
            "served_retriever": row.get("served_retriever") == row.get("served_route"),
        }
        for name, passed in checks.items():
            if not passed:
                failures.append({"file": "router_access_log", "path": f"{path}.{name}", "reason": "schema_check_failed", "key": name})
    return {"valid": not failures, "row_count": len(normalized), "failures": failures}


def validate_router_access_join(observation_rows: Iterable[Mapping[str, Any]], router_rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    obs_list = list(observation_rows)
    router_list = list(router_rows)
    obs_ids = [str(row.get("request_id")) for row in obs_list]
    router_ids = [str(row.get("request_id")) for row in router_list]
    for request_id in sorted({item for item in obs_ids if obs_ids.count(item) > 1}):
        failures.append({"request_id": request_id, "reason": "duplicate_observation_request_id", "key": "request_id"})
    for request_id in sorted({item for item in router_ids if router_ids.count(item) > 1}):
        failures.append({"request_id": request_id, "reason": "duplicate_router_access_request_id", "key": "request_id"})
    obs_by_id = {str(row.get("request_id")): row for row in obs_list}
    router_by_id = {str(row.get("request_id")): row for row in router_list}
    for request_id, obs in obs_by_id.items():
        router = router_by_id.get(request_id)
        if router is None:
            failures.append({"request_id": request_id, "reason": "missing_router_access_row", "key": "request_id"})
            continue
        for key in ("served_route", "served_retriever", "query_type", "window_id", "stage", "config_fingerprint", "runtime_answer_observed"):
            if obs.get(key) != router.get(key):
                failures.append({"request_id": request_id, "reason": f"{key}_mismatch", "key": key})
    for request_id in sorted(set(router_by_id) - set(obs_by_id)):
        failures.append({"request_id": request_id, "reason": "missing_observation_row", "key": "request_id"})
    return {"valid": not failures, "joined_count": len(set(obs_by_id) & set(router_by_id)), "failures": failures}


def validate_rollback_log(payload: Mapping[str, Any], *, config_fingerprint: str, window_id: str, stage: str | None = None) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    for key in sorted(set(payload) - ROLLBACK_TOP_LEVEL_KEYS):
        failures.append({"path": f"$.{key}", "reason": "unknown_rollback_field", "key": key})
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    event_names = {str(event.get("event")) for event in events if isinstance(event, Mapping)}
    event_sequence = [str(event.get("event")) for event in events if isinstance(event, Mapping)]
    required_sequence = ["pre_rollback_candidate_probe", "kill_switch_enabled", "post_rollback_safe_router_probe", "candidate_disabled"]
    allowed_events = set(required_sequence) | {"candidate_disabled", "config_reloaded", "operator_acknowledged", "kill_switch_disabled_after_window"}
    required = {
        "schema_version": payload.get("schema_version") == ROLLBACK_SCHEMA_VERSION,
        "capture_mode": payload.get("capture_mode") == CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": payload.get("capture_source") == CAPTURE_SOURCE_OBSERVATION,
        "runtime_answer_observed": payload.get("runtime_answer_observed") is True,
        "campaign": payload.get("campaign") == CAMPAIGN,
        "window_id": payload.get("window_id") == window_id,
        "stage": stage is None or payload.get("stage") == stage,
        "candidate_route": payload.get("candidate_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": payload.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "config_fingerprint": payload.get("config_fingerprint") == config_fingerprint,
        "required_events": set(required_sequence).issubset(event_names),
        "event_sequence": event_sequence[:4] == required_sequence,
        "known_events_only": event_names.issubset(allowed_events),
    }
    for name, passed in required.items():
        if not passed:
            failures.append({"path": f"$.{name}", "reason": "rollback_check_failed", "key": name})
    for index, event in enumerate(events, start=1):
        if not isinstance(event, Mapping):
            failures.append({"path": f"$.events[{index}]", "reason": "event_not_object", "key": "events"})
            continue
        for key in sorted(set(event) - ROLLBACK_EVENT_KEYS):
            failures.append({"path": f"$.events[{index}].{key}", "reason": "unknown_rollback_event_field", "key": key})
        if not _parse_timestamp(event.get("timestamp")):
            failures.append({"path": f"$.events[{index}].timestamp", "reason": "event_schema_check_failed", "key": "timestamp"})
        if event.get("pass") is not True:
            failures.append({"path": f"$.events[{index}].pass", "reason": "rollback_event_failed", "key": "pass"})
    return {"valid": not failures, "event_count": len(events), "checks": {key: bool(value) for key, value in required.items()}, "failures": failures}


def rollback_rehearsal(config: FrameworkScenarioRolloutConfig, *, subject_id: str, query: str) -> dict[str, Any]:
    before = assign_rollout_request(query=query, request_id="rf5-rollback-before", subject_id=subject_id, config=config)
    killed = assign_rollout_request(
        query=query,
        request_id="rf5-rollback-kill",
        subject_id=subject_id,
        config=replace(config, kill_switch=True),
        config_fingerprint=config.fingerprint,
    )
    disabled = assign_rollout_request(
        query=query,
        request_id="rf5-rollback-disabled",
        subject_id=subject_id,
        config=replace(config, candidate_disabled=True),
        config_fingerprint=config.fingerprint,
    )
    log = {
        "schema_version": ROLLBACK_SCHEMA_VERSION,
        "capture_mode": CAPTURE_MODE_LIVE_RUNTIME,
        "capture_source": CAPTURE_SOURCE_OBSERVATION,
        "traffic_mode": config.traffic_mode,
        "runtime_answer_observed": True,
        "campaign": CAMPAIGN,
        "window_id": config.window_id,
        "stage": config.stage,
        "candidate_route": config.candidate_route,
        "rollback_route": config.rollback_route,
        "config_fingerprint": config.fingerprint,
        "events": [
            {"event": "pre_rollback_candidate_probe", "request_id": before.request_id, "timestamp": _timestamp(), "served_route": before.served_route, "pass": before.served_route == config.candidate_route},
            {"event": "kill_switch_enabled", "request_id": killed.request_id, "timestamp": _timestamp(), "served_route": killed.served_route, "pass": killed.served_route == config.rollback_route},
            {"event": "post_rollback_safe_router_probe", "request_id": disabled.request_id, "timestamp": _timestamp(), "served_route": disabled.served_route, "pass": disabled.served_route == config.control_route},
            {"event": "candidate_disabled", "request_id": disabled.request_id, "timestamp": _timestamp(), "served_route": disabled.served_route, "pass": disabled.served_route == config.control_route},
        ],
    }
    return {
        "passed": before.served_route == config.candidate_route and killed.served_route == config.rollback_route and disabled.served_route == config.control_route,
        "before": before.to_dict(),
        "after_kill_switch": killed.to_dict(),
        "after_candidate_disabled": disabled.to_dict(),
        "log": log,
    }


def runtime_default_config_guard_pass() -> bool:
    try:
        ProductionConfig().validate()
    except ConfigError:
        return False
    try:
        ProductionConfig(live_canary_candidate_retriever=RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE).validate()
    except ConfigError:
        return True
    return False


def _secret_hits(text: str) -> list[str]:
    hits = []
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            hits.append("secret_pattern")
    return sorted(set(hits))


def _scan_value(value: Any, *, path: str) -> list[dict[str, str]]:
    failures: list[dict[str, str]] = []
    if isinstance(value, Mapping):
        for key, nested in value.items():
            key_text = str(key)
            child = f"{path}.{key_text}"
            if key_text in FORBIDDEN_ARTIFACT_KEYS:
                failures.append({"path": child, "reason": "forbidden_key", "key": key_text})
            failures.extend(_scan_value(nested, path=child))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            failures.extend(_scan_value(nested, path=f"{path}[{index}]"))
    elif isinstance(value, str):
        for reason in _secret_hits(value):
            failures.append({"path": path, "reason": reason, "key": ""})
    return failures


def scan_artifacts(paths: Iterable[Path]) -> dict[str, Any]:
    failures: list[dict[str, str]] = []
    scanned_files = 0
    for root in paths:
        if root is None or not root.exists():
            continue
        files = [root] if root.is_file() else [path for path in root.rglob("*") if path.is_file()]
        for path in files:
            scanned_files += 1
            text = path.read_text(encoding="utf-8")
            for reason in _secret_hits(text):
                failures.append({"file": str(path), "path": "", "reason": reason, "key": ""})
            if path.suffix.casefold() == ".json":
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    continue
                failures.extend({"file": str(path), **failure} for failure in _scan_value(payload, path="$"))
            elif path.suffix.casefold() == ".jsonl":
                for line_no, line in enumerate(text.splitlines(), start=1):
                    if not line.strip():
                        continue
                    try:
                        payload = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    failures.extend({"file": str(path), **failure} for failure in _scan_value(payload, path=f"$[{line_no}]"))
    return {"passed": not failures, "scanned_files": scanned_files, "failures": failures}


