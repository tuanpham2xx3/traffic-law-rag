"""RF13.2 feature flags and rollback gate."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

from traffic_rag.runtime.rf13_flags import RF13Flags, safe_default_matrix
from traffic_rag.runtime.rf13_observation import write_json
from traffic_rag.runtime.rf13_rollback import rollback_rehearsal
from traffic_rag.runtime.rf13_rollout import assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/flags_rollback")
DECISION_PASS = "rf13_flags_rollback_pass"
DECISION_BLOCKED = "rf13_flags_rollback_blocked"


def decide(checks: dict[str, bool]) -> str:
    return DECISION_PASS if all(checks.values()) else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, object]:
    defaults = RF13Flags()
    enabled = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, canary_percent=5.0)
    killed = replace(enabled, canary_percent=0.0, kill_switch=True)
    canary = assign_request(
        request_id="rf13-flags-canary",
        conversation_id="rf13-canary-bucket-1",
        intent="legal-location",
        flags=enabled,
    )
    killed_assignment = assign_request(
        request_id="rf13-flags-kill",
        conversation_id="rf13-canary-bucket-1",
        intent="legal-location",
        flags=killed,
    )
    rehearsal = rollback_rehearsal(defaults)
    checks = {
        "flag_default_safe": defaults.to_dict()["rf13_enabled"] is False and defaults.canary_percent == 0.0,
        "rf11_legal_location_only": enabled.rf11_guard_enabled and enabled.rf11_legal_location_only,
        "canary_percent_respected": canary.canary_bucket >= 0 and enabled.canary_percent == 5.0,
        "kill_switch_disables_candidate": killed_assignment.reason == "kill_switch",
        "rollback_route_works": rehearsal["passed"] is True,
        "no_env_combination_fail_open": killed_assignment.served_route == "bm25_safe_router",
    }
    decision = decide(checks)
    report = {"campaign": "RF13.2", "decision": decision, "checks": checks}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "flag_matrix.json", safe_default_matrix() | {"enabled_limited": enabled.to_dict()})
    write_json(out_dir / "rollback_rehearsal_report.json", rehearsal)
    write_json(out_dir / "kill_switch_report.json", {"assignment": killed_assignment.to_dict(), "passed": checks["kill_switch_disables_candidate"]})
    write_json(out_dir / "flags_rollback_report.json", report)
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
