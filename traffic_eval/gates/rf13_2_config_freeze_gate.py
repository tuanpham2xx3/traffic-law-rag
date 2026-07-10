"""RF13.2 limited-scope rollout config freeze gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import RF13Flags, fingerprint_payload
from traffic_rag.runtime.rf13_observation import write_json
from traffic_rag.runtime.rf13_rollout import assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/config_freeze")
DECISION_PASS = "rf13_2_config_freeze_pass"
DECISION_BLOCKED = "rf13_2_config_freeze_blocked"

ALLOWED_INTENTS = (
    "legal_location_lookup",
    "enumerate_violations",
    "point_lookup",
    "clause_lookup",
    "article_lookup",
    "explicit_validity_lookup",
)
BLOCKED_INTENTS = (
    "smalltalk",
    "procedure_guidance",
    "natural_scenario_broad",
    "multi_issue_without_explicit_location",
    "ambiguous",
    "low_confidence",
    "out_of_scope",
)


def execution_config() -> dict[str, Any]:
    return {
        "TRAFFIC_RAG_RF13_ENABLED": True,
        "TRAFFIC_RAG_RF11_GUARD_ENABLED": True,
        "TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY": True,
        "TRAFFIC_RAG_CANARY_PERCENT": 100.0,
        "TRAFFIC_RAG_SHADOW_MODE": False,
        "TRAFFIC_RAG_KILL_SWITCH": False,
        "TRAFFIC_RAG_CONTEXT_LIMITED_MODE": True,
        "TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED": True,
        "TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED": True,
        "TRAFFIC_RAG_REDACTION_SCAN_ENABLED": True,
        "TRAFFIC_RAG_ROLLBACK_ROUTE": "bm25_safe_router",
        "TRAFFIC_RAG_ALL_TRAFFIC_ENABLED": False,
    }


def validate_config(config: Mapping[str, Any]) -> dict[str, bool]:
    return {
        "rf13_enabled": config.get("TRAFFIC_RAG_RF13_ENABLED") is True,
        "rf11_guard_enabled": config.get("TRAFFIC_RAG_RF11_GUARD_ENABLED") is True,
        "rf11_legal_location_only": config.get("TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY") is True,
        "eligible_scope_percent_is_100": float(config.get("TRAFFIC_RAG_CANARY_PERCENT", -1)) == 100.0,
        "shadow_disabled": config.get("TRAFFIC_RAG_SHADOW_MODE") is False,
        "kill_switch_available_and_off": config.get("TRAFFIC_RAG_KILL_SWITCH") is False,
        "context_limited_caveat_recorded": config.get("TRAFFIC_RAG_CONTEXT_LIMITED_MODE") is True,
        "context_resolution_enabled": config.get("TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED") is True,
        "live_observation_enabled": config.get("TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED") is True,
        "redaction_scan_enabled": config.get("TRAFFIC_RAG_REDACTION_SCAN_ENABLED") is True,
        "rollback_route_safe": config.get("TRAFFIC_RAG_ROLLBACK_ROUTE") == "bm25_safe_router",
        "all_traffic_disabled": config.get("TRAFFIC_RAG_ALL_TRAFFIC_ENABLED") is False,
    }


def decide(checks: Mapping[str, bool]) -> str:
    return DECISION_PASS if checks and all(checks.values()) else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    frozen = dict(execution_config() if config is None else config)
    flags = RF13Flags(
        rf13_enabled=bool(frozen.get("TRAFFIC_RAG_RF13_ENABLED")),
        rf11_guard_enabled=bool(frozen.get("TRAFFIC_RAG_RF11_GUARD_ENABLED")),
        rf11_legal_location_only=bool(frozen.get("TRAFFIC_RAG_RF11_LEGAL_LOCATION_ONLY")),
        context_resolution_enabled=bool(frozen.get("TRAFFIC_RAG_CONTEXT_RESOLUTION_ENABLED")),
        context_limited_mode=bool(frozen.get("TRAFFIC_RAG_CONTEXT_LIMITED_MODE")),
        canary_percent=float(frozen.get("TRAFFIC_RAG_CANARY_PERCENT", 0)),
        shadow_mode=bool(frozen.get("TRAFFIC_RAG_SHADOW_MODE")),
        kill_switch=bool(frozen.get("TRAFFIC_RAG_KILL_SWITCH")),
        rollback_route=str(frozen.get("TRAFFIC_RAG_ROLLBACK_ROUTE", "")),
        live_observation_enabled=bool(frozen.get("TRAFFIC_RAG_LIVE_OBSERVATION_ENABLED")),
        redaction_scan_enabled=bool(frozen.get("TRAFFIC_RAG_REDACTION_SCAN_ENABLED")),
    )
    checks = validate_config(frozen)
    checks["allowlist_routes_to_candidate"] = all(
        assign_request(request_id=f"allow-{intent}", conversation_id=f"allow-{intent}", intent=intent, flags=flags).candidate_assigned
        for intent in ALLOWED_INTENTS
    )
    checks["blocklist_routes_to_control"] = all(
        not assign_request(request_id=f"block-{intent}", conversation_id=f"block-{intent}", intent=intent, flags=flags).candidate_assigned
        for intent in BLOCKED_INTENTS
    )
    fingerprint = fingerprint_payload(frozen)
    decision = decide(checks)
    allowlist = {
        "allowed_intents": list(ALLOWED_INTENTS),
        "rf11_mode": "legal_location_only",
        "context_limited_caveat": True,
        "percent_of_eligible_traffic": 100,
    }
    blocklist = {
        "blocked_intents": list(BLOCKED_INTENTS),
        "all_traffic_rollout": False,
        "rf11_all_traffic": False,
    }
    report = {"campaign": "RF13.2", "decision": decision, "checks": checks, "config_fingerprint": fingerprint}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "flag_matrix.json", frozen)
    write_json(out_dir / "config_fingerprint.json", {"algorithm": "sha256", "fingerprint": fingerprint})
    write_json(out_dir / "scope_allowlist.json", allowlist)
    write_json(out_dir / "scope_blocklist.json", blocklist)
    write_json(out_dir / "config_freeze_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
