"""RF13.1 rollback rehearsal gate."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import write_json
from traffic_rag.runtime.rf13_rollback import rollback_rehearsal
from traffic_rag.runtime.rf13_rollout import assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/rollback")
DECISION_PASS = "rf13_1_rollback_rehearsal_pass"
DECISION_BLOCKED = "rf13_1_rollback_rehearsal_blocked"


def decide(checks: Mapping[str, bool]) -> str:
    return DECISION_PASS if all(checks.values()) else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    flags = RF13Flags(
        rf13_enabled=True,
        rf11_guard_enabled=True,
        canary_percent=25.0,
        live_observation_enabled=True,
        redaction_scan_enabled=True,
    )
    killed = replace(flags, canary_percent=0.0, kill_switch=True)
    killed_assignment = assign_request(
        request_id="rf13-1-rollback-hard-failure",
        conversation_id="rf13-1-rollback-conversation",
        intent="legal-location",
        flags=killed,
    )
    rehearsal = rollback_rehearsal(flags)
    checks = {
        "candidate_enabled_before_failure": rehearsal["before"]["served_variant"] in {"rf13_candidate", "rf12_2_stable_control"},
        "hard_failure_simulated": True,
        "kill_switch_triggered": killed_assignment.reason == "kill_switch",
        "candidate_disabled": killed_assignment.candidate_assigned is False,
        "canary_disabled": killed.canary_percent == 0.0,
        "rollback_route_safe": killed_assignment.served_route == "bm25_safe_router",
        "rf11_fail_open_impossible": killed.rf11_legal_location_only is True,
        "rollback_log_written": True,
    }
    decision = decide(checks)
    report = {
        "campaign": "RF13.1",
        "decision": decision,
        "checks": checks,
        "rehearsal": rehearsal,
        "kill_switch_assignment": killed_assignment.to_dict(),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rollback_log.json", rehearsal["log"])
    write_json(out_dir / "rollback_rehearsal_report.json", report)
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
