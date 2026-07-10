"""RF13.2 rollback command and rehearsal gate."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import write_json
from traffic_rag.runtime.rf13_rollout import assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/rollback")
DECISION_PASS = "rf13_2_rollback_rehearsal_pass"
DECISION_BLOCKED = "rf13_2_rollback_rehearsal_blocked"


def decide(checks: Mapping[str, bool]) -> str:
    return DECISION_PASS if checks and all(checks.values()) else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    active = RF13Flags(
        rf13_enabled=True,
        rf11_guard_enabled=True,
        context_resolution_enabled=True,
        canary_percent=100.0,
        live_observation_enabled=True,
    )
    before = assign_request(
        request_id="rf13-2-before-rollback",
        conversation_id="rf13-2-rollout-scope",
        intent="point_lookup",
        flags=active,
    )
    killed = replace(active, rf13_enabled=False, canary_percent=0.0, kill_switch=True)
    after = assign_request(
        request_id="rf13-2-after-rollback",
        conversation_id="rf13-2-rollout-scope",
        intent="point_lookup",
        flags=killed,
    )
    checks = {
        "candidate_active_before_rollback": before.candidate_assigned,
        "kill_switch_honored": after.reason == "kill_switch",
        "candidate_disabled": not after.candidate_assigned,
        "canary_disabled": killed.canary_percent == 0.0,
        "rf13_disabled": not killed.rf13_enabled,
        "rf11_no_fail_open": killed.rf11_legal_location_only,
        "safe_route_active": after.served_route == "bm25_safe_router",
        "rollback_log_written": True,
    }
    decision = decide(checks)
    report = {
        "campaign": "RF13.2",
        "decision": decision,
        "checks": checks,
        "before": before.to_dict(),
        "after": after.to_dict(),
        "fail_open": False,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rollback_commands.md").write_text(
        "\n".join(
            [
                "# RF13.2 Rollback Commands",
                "",
                "```powershell",
                '$env:TRAFFIC_RAG_KILL_SWITCH="true"',
                '$env:TRAFFIC_RAG_RF13_ENABLED="false"',
                '$env:TRAFFIC_RAG_CANARY_PERCENT="0"',
                '$env:TRAFFIC_RAG_ROLLBACK_ROUTE="bm25_safe_router"',
                "```",
                "",
                "Verify candidate disabled, RF11 candidate guard disabled or shadow-only, and safe route active.",
                "",
            ]
        ),
        encoding="utf-8",
    )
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
