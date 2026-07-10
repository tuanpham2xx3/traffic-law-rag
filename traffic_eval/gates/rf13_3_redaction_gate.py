"""RF13.3 live log redaction and privacy gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from traffic_rag.runtime.rf13_observation import read_json, write_json
from traffic_rag.runtime.rf13_redaction import scan_artifacts


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/redaction")
DEFAULT_LIVE_DIR = Path("data/laws/eval/rf13_3/live_observation")
DEFAULT_ROLLBACK_DIR = Path("data/laws/eval/rf13_3/rollback")
DECISION_READY = "rf13_3_redaction_ready"
DECISION_PASS = "rf13_3_redaction_pass"
DECISION_BLOCKED = "rf13_3_redaction_blocked"


def decide(*, evidence_present: bool, scan_passed: bool) -> str:
    if not scan_passed:
        return DECISION_BLOCKED
    return DECISION_PASS if evidence_present else DECISION_READY


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, live_dir: Path = DEFAULT_LIVE_DIR, rollback_dir: Path = DEFAULT_ROLLBACK_DIR) -> dict[str, Any]:
    observation = read_json(live_dir / "live_observation_report.json")
    paths = [
        live_dir / "live_observation_log.jsonl", live_dir / "router_access_log.jsonl",
        live_dir / "provider_event_log.jsonl", live_dir / "rf11_audit_log.jsonl",
        rollback_dir / "rollback_log.json",
    ]
    scan = scan_artifacts(paths)
    evidence_present = observation.get("evidence_present") is True
    decision = decide(evidence_present=evidence_present, scan_passed=bool(scan["passed"]))
    report = {"campaign": "RF13.3", "decision": decision, "evidence_present": evidence_present, "rollback_required": decision == DECISION_BLOCKED, "scan": scan}
    write_json(out_dir / "redaction_scan_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--live-dir", type=Path, default=DEFAULT_LIVE_DIR)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, live_dir=args.live_dir)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
