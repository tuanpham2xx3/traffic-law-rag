"""RF13.2 rollout execution checkpoint inventory gate."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import FLAG_NAMES
from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/setup")
DECISION_PASS = "rf13_2_inventory_pass"
DECISION_PASS_WITH_WARNINGS = "rf13_2_inventory_pass_with_warnings"
DECISION_BLOCKED = "rf13_2_inventory_blocked"

REQUIRED_PATHS = (
    Path("traffic_rag/runtime/rf13_flags.py"),
    Path("traffic_rag/runtime/rf13_rollout.py"),
    Path("traffic_rag/runtime/rf13_rollback.py"),
    Path("traffic_rag/runtime/rf13_redaction.py"),
    Path("traffic_rag/runtime/rf13_observation.py"),
    Path("docs/06-campaigns/traffic-rag-rf13-rollout-playbook.md"),
)


def decide(checks: Mapping[str, bool], warnings: list[str]) -> str:
    hard = (
        "rf13_1_completed",
        "rf13_completed",
        "rf12_2_completed",
        "rollback_helper_available",
        "kill_switch_available",
        "redaction_scan_available",
        "rollout_playbook_available",
    )
    if any(not checks.get(key, False) for key in hard):
        return DECISION_BLOCKED
    return DECISION_PASS_WITH_WARNINGS if warnings else DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, env: Mapping[str, str] | None = None) -> dict[str, Any]:
    values = os.environ if env is None else env
    rf13_1 = read_json(Path("data/laws/eval/rf13_1/decision/rf13_1_decision_report.json"))
    rf13 = read_json(Path("data/laws/eval/rf13/decision/rf13_decision_report.json"))
    rf12_2 = read_json(Path("data/laws/eval/rf12_2/decision/rf12_2_decision_report.json"))
    paths = {str(path): path.is_file() for path in REQUIRED_PATHS}
    checks = {
        "rf13_1_completed": rf13_1.get("decision") == "rf13_1_ready_for_limited_scope_rollout",
        "rf13_completed": rf13.get("decision") == "rf13_ready_for_extended_canary",
        "rf12_2_completed": rf12_2.get("decision") == "rf12_2_all_flow_stability_pass_context_limited",
        "rollback_helper_available": paths[str(REQUIRED_PATHS[2])],
        "kill_switch_available": "TRAFFIC_RAG_KILL_SWITCH" in FLAG_NAMES,
        "redaction_scan_available": paths[str(REQUIRED_PATHS[3])],
        "live_observation_available": paths[str(REQUIRED_PATHS[4])],
        "rollout_playbook_available": paths[str(REQUIRED_PATHS[5])],
        "context_limited_caveat_preserved": rf13_1.get("context_limited_caveat") is True,
    }
    warnings: list[str] = []
    if not (values.get("TRAFFIC_RAG_SUPABASE_URL") and values.get("TRAFFIC_RAG_SUPABASE_SERVICE_ROLE_KEY")):
        warnings.append("live_environment_not_present")
    if not Path("data/laws/eval/rf13_2/owner_approval/owner_approval.json").is_file():
        warnings.append("owner_approval_not_present")
    decision = decide(checks, warnings)
    report = {
        "campaign": "RF13.2",
        "decision": decision,
        "checks": checks,
        "warnings": warnings,
        "path_inventory": paths,
        "dirty_worktree_policy": "preserve_all_pre_existing_out_of_scope_changes",
        "evidence_mode": "local_execution_checkpoint",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "rf13_2_setup_inventory.json", report)
    write_json(out_dir / "missing_requirements.json", {"missing_requirements": warnings})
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
