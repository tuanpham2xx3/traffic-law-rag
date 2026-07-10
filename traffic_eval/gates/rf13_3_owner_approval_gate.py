"""RF13.3 owner approval intake gate."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf13_2_owner_approval_gate import validate_owner_approval
from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/owner_approval")
DEFAULT_APPROVAL_PATH = Path("data/laws/eval/rf13_2/owner_approval/owner_approval.json")
DECISION_PASS = "rf13_3_owner_approval_pass"
DECISION_WAITING = "rf13_3_waiting_for_owner_approval"
DECISION_BLOCKED = "rf13_3_owner_approval_blocked"


def validate_rollout_window(value: Any) -> bool:
    try:
        start_raw, end_raw = str(value).split("/", 1)
        return datetime.fromisoformat(start_raw.replace("Z", "+00:00")) < datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False


def decide(*, approval_present: bool, approval_valid: bool, window_valid: bool) -> str:
    if not approval_present:
        return DECISION_WAITING
    return DECISION_PASS if approval_valid and window_valid else DECISION_BLOCKED


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, approval_path: Path = DEFAULT_APPROVAL_PATH) -> dict[str, Any]:
    approval = read_json(approval_path)
    valid, failures = validate_owner_approval(approval) if approval else (False, ["owner_approval_evidence_not_present"])
    window_valid = validate_rollout_window(approval.get("rollout_window")) if approval else False
    if approval and not window_valid:
        failures.append("invalid_rollout_window")
    decision = decide(approval_present=bool(approval), approval_valid=valid, window_valid=window_valid)
    report = {
        "campaign": "RF13.3",
        "decision": decision,
        "approval_present": bool(approval),
        "approval_valid": valid,
        "rollout_window_valid": window_valid,
        "approved_by": approval.get("approved_by") if valid else None,
        "approved_at": approval.get("approved_at") if valid else None,
        "rollout_window": approval.get("rollout_window") if valid else None,
        "context_limited_caveat": approval.get("context_limited_caveat") is True,
        "failures": failures,
        "source_evidence": str(approval_path),
        "approval_synthesized": False,
    }
    write_json(out_dir / "owner_approval_status.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--approval-path", type=Path, default=DEFAULT_APPROVAL_PATH)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, approval_path=args.approval_path)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
