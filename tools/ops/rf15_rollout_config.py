"""Generate a sealed, secret-free RF15 rollout config fragment."""
from __future__ import annotations

import argparse
import json
from typing import Any, Sequence

from traffic_rag.runtime.rf15_rollout import RF15Mode, RF15RolloutConfig


def build_rollout_fragment(
    *,
    mode: str,
    canary_percent: float,
    kill_switch: bool,
    config_version: str,
    rollout_step: str,
) -> dict[str, Any]:
    config = RF15RolloutConfig.sealed(
        mode=mode,
        canary_percent=canary_percent,
        kill_switch=kill_switch,
        config_version=config_version,
        rollout_step=rollout_step,
    )
    if not config.is_valid:
        raise ValueError(
            "invalid RF15 rollout config: " + ", ".join(config.validation_errors)
        )
    return {
        "TRAFFIC_RAG_RF15_MODE": str(mode),
        "TRAFFIC_RAG_RF15_CANARY_PERCENT": format(float(canary_percent), "g"),
        "TRAFFIC_RAG_RF15_KILL_SWITCH": str(bool(kill_switch)).lower(),
        "TRAFFIC_RAG_RF15_CONFIG_VERSION": config_version,
        "TRAFFIC_RAG_RF15_ROLLOUT_STEP": rollout_step,
        "TRAFFIC_RAG_RF15_CONFIG_FINGERPRINT": config.config_fingerprint,
    }


def _env_text(payload: dict[str, Any]) -> str:
    return "\n".join(f"{key}={value}" for key, value in payload.items())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Print a deterministic RF15 rollout fragment. Assignment secrets "
            "are never accepted or emitted by this tool."
        )
    )
    parser.add_argument("--mode", choices=[mode.value for mode in RF15Mode], required=True)
    parser.add_argument("--canary-percent", type=float, required=True)
    parser.add_argument("--config-version", required=True)
    parser.add_argument("--rollout-step", required=True)
    kill_group = parser.add_mutually_exclusive_group(required=True)
    kill_group.add_argument("--kill-switch", action="store_true")
    kill_group.add_argument("--no-kill-switch", action="store_true")
    parser.add_argument("--format", choices=("env", "json"), default="env")
    args = parser.parse_args(argv)
    try:
        payload = build_rollout_fragment(
            mode=args.mode,
            canary_percent=args.canary_percent,
            kill_switch=bool(args.kill_switch),
            config_version=args.config_version,
            rollout_step=args.rollout_step,
        )
    except ValueError as exc:
        parser.error(str(exc))
    if args.format == "json":
        print(json.dumps(payload, ensure_ascii=True, sort_keys=True))
    else:
        print(_env_text(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
