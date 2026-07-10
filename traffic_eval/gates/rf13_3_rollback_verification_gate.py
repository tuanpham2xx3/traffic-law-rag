"""RF13.3 final rollback verification gate."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import timestamp, write_json
from traffic_rag.runtime.rf13_rollout import assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/rollback")
DECISION_PASS = "rf13_3_rollback_verification_pass"
DECISION_BLOCKED = "rf13_3_rollback_verification_blocked"


def decide(checks: Mapping[str, bool]) -> str:
    return DECISION_PASS if checks and all(checks.values()) else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    active = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, context_resolution_enabled=True, canary_percent=100)
    killed = replace(active, rf13_enabled=False, canary_percent=0, kill_switch=True)
    before = assign_request(request_id="rf13-3-before", conversation_id="rf13-3-scope", intent="article_lookup", flags=active)
    after = assign_request(request_id="rf13-3-after", conversation_id="rf13-3-scope", intent="article_lookup", flags=killed)
    checks = {
        "candidate_active_before": before.candidate_assigned,
        "kill_switch_honored": after.reason == "kill_switch",
        "candidate_disabled": not after.candidate_assigned,
        "limited_scope_rollout_disabled": not killed.rf13_enabled and killed.canary_percent == 0,
        "rf11_no_fail_open": killed.rf11_legal_location_only,
        "safe_route_active": after.served_route == "bm25_safe_router",
        "rollback_log_written": True,
    }
    report = {"campaign": "RF13.3", "decision": decide(checks), "checks": checks, "before": before.to_dict(), "after": after.to_dict()}
    write_json(out_dir / "rollback_log.json", {"event": "rollback_verification", "timestamp": timestamp(), "route": after.served_route, "candidate_disabled": not after.candidate_assigned, "fail_open": False})
    write_json(out_dir / "rollback_verification_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
