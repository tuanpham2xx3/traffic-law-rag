"""RF13 feature flags with safe defaults."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from typing import Any, Mapping

from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER


FLAG_NAMES = (
    "TRAFFIC_RAG_RF13_ENABLED",
    "TRAFFIC_RAG_RF11_GUARD_ENABLED",
    "TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY",
    "TRAFFIC_RAG_GEMMA_INTAKE_ENABLED",
    "TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED",
    "TRAFFIC_RAG_CONTEXT_LIMITED_MODE",
    "TRAFFIC_RAG_CANARY_PERCENT",
    "TRAFFIC_RAG_SHADOW_MODE",
    "TRAFFIC_RAG_KILL_SWITCH",
    "TRAFFIC_RAG_ROLLBACK_ROUTE",
    "TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED",
    "TRAFFIC_RAG_REDACTION_SCAN_ENABLED",
)


def _bool(name: str, value: str | None, *, default: bool) -> bool:
    raw = value.strip().casefold() if isinstance(value, str) else ""
    if not raw:
        return default
    if raw in {"1", "true", "yes", "y", "on"}:
        return True
    if raw in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


def _percent(name: str, value: str | None, *, default: float) -> float:
    raw = value.strip() if isinstance(value, str) else ""
    try:
        result = default if not raw else float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(result) or not 0.0 <= result <= 100.0:
        raise ValueError(f"{name} must be between 0 and 100")
    return result


def fingerprint_payload(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RF13Flags:
    rf13_enabled: bool = False
    rf11_guard_enabled: bool = False
    rf11_legal_location_only: bool = True
    gemma_intake_enabled: bool = False
    context_resolution_enabled: bool = False
    context_limited_mode: bool = True
    canary_percent: float = 0.0
    shadow_mode: bool = False
    kill_switch: bool = False
    rollback_route: str = RETRIEVER_BM25_SAFE_ROUTER
    live_observation_enabled: bool = False
    redaction_scan_enabled: bool = True

    def __post_init__(self) -> None:
        if self.rollback_route != RETRIEVER_BM25_SAFE_ROUTER:
            raise ValueError("RF13 rollback_route must be bm25_safe_router")
        if not 0.0 <= float(self.canary_percent) <= 100.0:
            raise ValueError("RF13 canary_percent must be between 0 and 100")
        if self.kill_switch and self.canary_percent != 0.0:
            raise ValueError("RF13 kill switch requires canary_percent=0")
        if self.rf11_guard_enabled and not self.rf11_legal_location_only:
            raise ValueError("RF13 RF11 guard must remain legal-location only")
        if not self.context_limited_mode and not self.context_resolution_enabled:
            raise ValueError("RF13 full context requires context resolution")

    @property
    def fingerprint(self) -> str:
        return fingerprint_payload(self.to_dict(include_fingerprint=False))

    def to_dict(self, *, include_fingerprint: bool = True) -> dict[str, Any]:
        payload = asdict(self)
        if include_fingerprint:
            payload["fingerprint"] = self.fingerprint
        return payload


def flags_from_env(env: Mapping[str, str] | None = None) -> RF13Flags:
    values = {} if env is None else env
    return RF13Flags(
        rf13_enabled=_bool("TRAFFIC_RAG_RF13_ENABLED", values.get("TRAFFIC_RAG_RF13_ENABLED"), default=False),
        rf11_guard_enabled=_bool(
            "TRAFFIC_RAG_RF11_GUARD_ENABLED",
            values.get("TRAFFIC_RAG_RF11_GUARD_ENABLED"),
            default=False,
        ),
        rf11_legal_location_only=_bool(
            "TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY",
            values.get("TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY"),
            default=True,
        ),
        gemma_intake_enabled=_bool(
            "TRAFFIC_RAG_GEMMA_INTAKE_ENABLED",
            values.get("TRAFFIC_RAG_GEMMA_INTAKE_ENABLED"),
            default=False,
        ),
        context_resolution_enabled=_bool(
            "TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED",
            values.get("TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED"),
            default=False,
        ),
        context_limited_mode=_bool(
            "TRAFFIC_RAG_CONTEXT_LIMITED_MODE",
            values.get("TRAFFIC_RAG_CONTEXT_LIMITED_MODE"),
            default=True,
        ),
        canary_percent=_percent(
            "TRAFFIC_RAG_CANARY_PERCENT",
            values.get("TRAFFIC_RAG_CANARY_PERCENT"),
            default=0.0,
        ),
        shadow_mode=_bool("TRAFFIC_RAG_SHADOW_MODE", values.get("TRAFFIC_RAG_SHADOW_MODE"), default=False),
        kill_switch=_bool("TRAFFIC_RAG_KILL_SWITCH", values.get("TRAFFIC_RAG_KILL_SWITCH"), default=False),
        rollback_route=str(values.get("TRAFFIC_RAG_ROLLBACK_ROUTE") or RETRIEVER_BM25_SAFE_ROUTER),
        live_observation_enabled=_bool(
            "TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED",
            values.get("TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED"),
            default=False,
        ),
        redaction_scan_enabled=_bool(
            "TRAFFIC_RAG_REDACTION_SCAN_ENABLED",
            values.get("TRAFFIC_RAG_REDACTION_SCAN_ENABLED"),
            default=True,
        ),
    )


def safe_default_matrix() -> dict[str, Any]:
    flags = RF13Flags()
    return {
        "flags": flags.to_dict(),
        "required_flags": list(FLAG_NAMES),
        "default_safe": True,
        "fail_open": False,
        "rf11_legal_location_only": flags.rf11_legal_location_only,
        "rollback_route": flags.rollback_route,
    }
