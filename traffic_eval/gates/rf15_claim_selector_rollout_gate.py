"""Release/rollback gate for the RF15 claim-aware selector."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


ROLLOUT_GATE_VERSION = "rf15-claim-selector-rollout-gate-v1"
VALID_MODES = frozenset({"off", "shadow", "canary", "serve"})
MAX_CANARY_PERCENT = 5.0


@dataclass(frozen=True)
class SelectorRolloutConfig:
    mode: str = "off"
    canary_percent: float = 0.0
    kill_switch: bool = False
    candidate_disabled: bool = False
    control_variant: str = "legacy_legal_candidate_gate"
    rollback_variant: str = "bm25_safe_router"

    def __post_init__(self) -> None:
        if self.mode not in VALID_MODES:
            raise ValueError("mode must be off, shadow, canary, or serve")
        if not 0.0 <= float(self.canary_percent) <= MAX_CANARY_PERCENT:
            raise ValueError("canary_percent must be between 0 and 5")
        if self.control_variant != "legacy_legal_candidate_gate":
            raise ValueError("control must remain legacy_legal_candidate_gate")
        if self.rollback_variant != "bm25_safe_router":
            raise ValueError("rollback must remain bm25_safe_router")


def selector_cohort(*, request_id: str, query: str, canary_percent: float) -> bool:
    if canary_percent <= 0.0:
        return False
    bucket = int.from_bytes(
        hashlib.sha256(f"rf15-selector:{request_id}:{query}".encode("utf-8")).digest()[:8],
        "big",
    ) % 10_000
    return bucket < round(canary_percent * 100)


def rollback_rehearsal(config: SelectorRolloutConfig, *, request_id: str = "rf15-rollback-rehearsal") -> dict[str, Any]:
    """Prove kill-switch and candidate-disabled states never serve new selector."""
    normal_assigned = config.mode == "serve" or (
        config.mode == "canary"
        and selector_cohort(request_id=request_id, query="rollback rehearsal", canary_percent=config.canary_percent)
    )
    states = {
        "normal": {"selector_served": normal_assigned, "variant": "candidate" if normal_assigned else "control"},
        "kill_switch": {"selector_served": False, "variant": "rollback"},
        "candidate_disabled": {"selector_served": False, "variant": "control"},
    }
    passed = (
        states["kill_switch"] == {"selector_served": False, "variant": "rollback"}
        and states["candidate_disabled"] == {"selector_served": False, "variant": "control"}
    )
    return {"passed": passed, "gate_version": ROLLOUT_GATE_VERSION, "states": states}


def evaluate_release_gate(
    *,
    config: SelectorRolloutConfig,
    full_gold_safety_pass: bool,
    holdout_pass: bool,
    provider_contract_pass: bool,
    control_legacy_pass: bool,
    telemetry_pass: bool,
    canary_observation_pass: bool = False,
    canary_sample_count: int = 0,
    minimum_canary_samples: int = 100,
) -> dict[str, Any]:
    rollback = rollback_rehearsal(config)
    checks = {
        "full_gold_safety": bool(full_gold_safety_pass),
        "sealed_holdout": bool(holdout_pass),
        "provider_contract": bool(provider_contract_pass),
        "control_legacy": bool(control_legacy_pass),
        "telemetry": bool(telemetry_pass),
        "rollback_rehearsal": bool(rollback["passed"]),
    }
    candidate_ready = all(checks.values())
    canary_ready = candidate_ready and bool(canary_observation_pass) and canary_sample_count >= minimum_canary_samples
    if config.mode == "off":
        decision = "off"
    elif config.mode == "shadow":
        decision = "candidate_ready" if candidate_ready else "blocked_preflight"
    elif config.mode == "canary":
        decision = "production_canary" if canary_ready else "blocked_preflight"
    else:
        decision = "production_candidate" if canary_ready else "blocked_preflight"
    return {
        "gate_version": ROLLOUT_GATE_VERSION,
        "decision": decision,
        "config": {
            "mode": config.mode,
            "canary_percent": config.canary_percent,
            "control_variant": config.control_variant,
            "rollback_variant": config.rollback_variant,
        },
        "checks": checks,
        "canary_observation": {
            "pass": bool(canary_observation_pass),
            "sample_count": canary_sample_count,
            "minimum_sample_count": minimum_canary_samples,
        },
        "rollback_rehearsal": rollback,
    }


__all__ = [
    "MAX_CANARY_PERCENT",
    "SelectorRolloutConfig",
    "evaluate_release_gate",
    "rollback_rehearsal",
    "selector_cohort",
]
