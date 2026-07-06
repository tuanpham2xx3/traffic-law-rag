"""Frozen, privacy-safe configuration for Phase 10 runtime promotion."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.router import ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_ROUTED_INTENT_RERANK,
)


DEFAULT_TRAFFIC_LADDER = (0, 1, 5, 10, 25, 50, 100)
SUPPORTED_RETRIEVERS = {
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_ROUTED_INTENT_RERANK,
}
SUPPORTED_ROUTERS = {ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER}
FORBIDDEN_FIELD_FRAGMENTS = (
    "api_key",
    "apikey",
    "credential",
    "password",
    "private_key",
    "secret",
    "token",
)
SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{8,}"),
    re.compile(r"\bsk-[0-9A-Za-z_-]{16,}"),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----"),
    re.compile(r"\bGEMINI_API_KEYS?\b", re.IGNORECASE),
)


@dataclass(frozen=True)
class Phase10SLOConfig:
    availability_min: float = 0.995
    error_rate_control_tolerance: float = 0.005
    source_verification_min: float = 1.0
    p95_latency_ms_max: float = 5000.0
    p95_control_ratio_max: float = 1.25
    p99_latency_ms_max: float = 8000.0

    def __post_init__(self) -> None:
        for name in ("availability_min", "error_rate_control_tolerance", "source_verification_min"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        for name in ("p95_latency_ms_max", "p95_control_ratio_max", "p99_latency_ms_max"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be greater than zero")


@dataclass(frozen=True)
class Phase10RolloutConfig:
    environment: str
    eligible_environments: tuple[str, ...]
    candidate_retriever: str
    control_retriever: str
    rollback_retriever: str
    router_variant: str
    traffic_ladder: tuple[int, ...]
    slos: Phase10SLOConfig
    observation_minutes: int
    minimum_eligible_requests: int
    quota_utilization_limit: float
    cost_per_request_limit: float
    rollback_timeout_seconds: int
    config_version: str
    candidate_enabled: bool = False
    kill_switch: bool = False

    def __post_init__(self) -> None:
        if not self.environment.strip() or not self.config_version.strip():
            raise ValueError("environment and config_version are required")
        if not self.eligible_environments or self.environment not in self.eligible_environments:
            raise ValueError("environment must be included in eligible_environments")
        if self.candidate_retriever not in SUPPORTED_RETRIEVERS:
            raise ValueError("unsupported candidate_retriever")
        if self.control_retriever not in SUPPORTED_RETRIEVERS:
            raise ValueError("unsupported control_retriever")
        if self.rollback_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("rollback_retriever must be bm25_safe_router")
        if self.control_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("control_retriever must be bm25_safe_router")
        if self.candidate_retriever == self.control_retriever:
            raise ValueError("candidate_retriever must differ from control_retriever")
        if self.router_variant not in SUPPORTED_ROUTERS:
            raise ValueError("unsupported router_variant")
        _validate_ladder(self.traffic_ladder)
        if (
            isinstance(self.observation_minutes, bool)
            or not isinstance(self.observation_minutes, int)
            or isinstance(self.minimum_eligible_requests, bool)
            or not isinstance(self.minimum_eligible_requests, int)
            or self.observation_minutes <= 0
            or self.minimum_eligible_requests <= 0
        ):
            raise ValueError("observation window and request minimum must be greater than zero")
        if not 0.0 < self.quota_utilization_limit < 1.0:
            raise ValueError("quota_utilization_limit must be between 0 and 1")
        if (
            isinstance(self.cost_per_request_limit, bool)
            or not isinstance(self.cost_per_request_limit, (int, float))
            or not math.isfinite(self.cost_per_request_limit)
            or self.cost_per_request_limit < 0
        ):
            raise ValueError("cost limit must be a finite non-negative number")
        if (
            isinstance(self.rollback_timeout_seconds, bool)
            or not isinstance(self.rollback_timeout_seconds, int)
            or self.rollback_timeout_seconds <= 0
        ):
            raise ValueError("rollback timeout must be a positive integer")
        _ensure_safe_payload(asdict(self))

    @property
    def fingerprint(self) -> str:
        return fingerprint_config(self)

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        payload["eligible_environments"] = list(self.eligible_environments)
        payload["traffic_ladder"] = list(self.traffic_ladder)
        if include_fingerprint:
            payload["fingerprint"] = fingerprint_payload(payload)
        return payload


# Concise aliases for callers that do not need the phase prefix.
RolloutSLOs = Phase10SLOConfig
RolloutConfig = Phase10RolloutConfig


def _validate_ladder(ladder: tuple[int, ...]) -> None:
    if not ladder:
        raise ValueError("traffic_ladder must not be empty")
    if any(isinstance(step, bool) or not isinstance(step, int) for step in ladder):
        raise ValueError("traffic_ladder steps must be integers")
    if any(step < 0 or step > 100 for step in ladder):
        raise ValueError("traffic_ladder steps must be between 0 and 100")
    if len(set(ladder)) != len(ladder):
        raise ValueError("traffic_ladder must not contain duplicate steps")
    if tuple(sorted(ladder)) != ladder:
        raise ValueError("traffic_ladder must be strictly increasing")
    if ladder[0] != 0 or ladder[-1] != 100:
        raise ValueError("traffic_ladder must start at 0 and end at 100")


def _contains_secret(value: str) -> bool:
    return any(pattern.search(value) for pattern in SECRET_PATTERNS)


def _ensure_safe_payload(value: Any, *, path: str = "config") -> None:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            normalized = str(key).casefold().replace("-", "_")
            if any(fragment in normalized for fragment in FORBIDDEN_FIELD_FRAGMENTS):
                raise ValueError(f"secret-like config field rejected at {path}")
            _ensure_safe_payload(nested, path=f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for nested in value:
            _ensure_safe_payload(nested, path=path)
    elif _contains_secret(str(value)):
        raise ValueError(f"secret-like config value rejected at {path}")


def redact_config_payload(value: Any) -> Any:
    """Return a serializable copy with secret-like fields and values redacted."""
    if isinstance(value, Mapping):
        redacted: dict[str, Any] = {}
        for key, nested in value.items():
            normalized = str(key).casefold().replace("-", "_")
            redacted[str(key)] = (
                "[REDACTED]"
                if any(fragment in normalized for fragment in FORBIDDEN_FIELD_FRAGMENTS)
                else redact_config_payload(nested)
            )
        return redacted
    if isinstance(value, (list, tuple)):
        return [redact_config_payload(item) for item in value]
    return "[REDACTED]" if _contains_secret(str(value)) else value


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    safe_payload = dict(payload)
    safe_payload.pop("fingerprint", None)
    _ensure_safe_payload(safe_payload)
    canonical = json.dumps(safe_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def fingerprint_config(config: Phase10RolloutConfig) -> str:
    return fingerprint_payload(config.to_dict(include_fingerprint=False))


def _reject_unknown_fields(payload: Mapping[str, Any], allowed: set[str], *, section: str) -> None:
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"unknown {section} fields: {unknown}")


def rollout_config_from_dict(payload: Mapping[str, Any]) -> Phase10RolloutConfig:
    if not isinstance(payload, Mapping):
        raise ValueError("rollout config must be an object")
    _ensure_safe_payload(payload)
    config_fields = {field.name for field in fields(Phase10RolloutConfig)}
    _reject_unknown_fields(payload, config_fields | {"fingerprint"}, section="rollout config")
    missing = sorted(config_fields - {"candidate_enabled", "kill_switch"} - set(payload))
    if missing:
        raise ValueError(f"missing rollout config fields: {missing}")
    slo_payload = payload.get("slos")
    if not isinstance(slo_payload, Mapping):
        raise ValueError("slos must be an object")
    slo_fields = {field.name for field in fields(Phase10SLOConfig)}
    _reject_unknown_fields(slo_payload, slo_fields, section="SLO")
    missing_slos = sorted(slo_fields - set(slo_payload))
    if missing_slos:
        raise ValueError(f"missing SLO fields: {missing_slos}")
    config = Phase10RolloutConfig(
        **{
            **{key: value for key, value in payload.items() if key not in {"fingerprint", "slos"}},
            "eligible_environments": tuple(payload["eligible_environments"]),
            "traffic_ladder": tuple(payload["traffic_ladder"]),
            "slos": Phase10SLOConfig(**slo_payload),
        }
    )
    supplied = payload.get("fingerprint")
    if supplied is not None and supplied != config.fingerprint:
        raise ValueError("rollout config fingerprint mismatch")
    return config


def load_rollout_config(path: Path | str) -> Phase10RolloutConfig:
    with Path(path).open("r", encoding="utf-8") as stream:
        payload = json.load(stream)
    return rollout_config_from_dict(payload)


def default_rollout_config(
    *,
    environment: str = "local",
    config_version: str = "phase10-rollout-v1",
) -> Phase10RolloutConfig:
    return Phase10RolloutConfig(
        environment=environment,
        eligible_environments=(environment,),
        candidate_retriever=RETRIEVER_ROUTED_INTENT_RERANK,
        control_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        rollback_retriever=RETRIEVER_BM25_SAFE_ROUTER,
        router_variant=ROUTER_RULE_ROUTER,
        traffic_ladder=DEFAULT_TRAFFIC_LADDER,
        slos=Phase10SLOConfig(),
        observation_minutes=30,
        minimum_eligible_requests=100,
        quota_utilization_limit=0.8,
        # Local dry-run sentinel; production must freeze the approved owner budget.
        cost_per_request_limit=1.0,
        rollback_timeout_seconds=300,
        config_version=config_version,
    )
