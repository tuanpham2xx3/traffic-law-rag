"""RF13.2 human owner approval package gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/owner_approval")
DEFAULT_APPROVAL_PATH = DEFAULT_OUT_DIR / "owner_approval.json"
DECISION_READY = "rf13_2_owner_approval_ready"
DECISION_MISSING = "rf13_2_owner_approval_missing"


def validate_owner_approval(approval: Mapping[str, Any]) -> tuple[bool, list[str]]:
    checks = {
        "human_evidence_type": approval.get("evidence_type") == "human_owner_approval",
        "approved": approval.get("approved") is True,
        "approved_by": bool(str(approval.get("approved_by", "")).strip()),
        "approved_at": bool(str(approval.get("approved_at", "")).strip()),
        "rollout_window": bool(str(approval.get("rollout_window", "")).strip()),
        "limited_scope_only": approval.get("limited_scope_only") is True,
        "all_traffic_not_approved": approval.get("all_traffic_approved") is False,
        "rf11_all_traffic_not_approved": approval.get("rf11_all_traffic_approved") is False,
        "context_limited_acknowledged": approval.get("context_limited_caveat") is True,
        "not_generated_by_checkpoint": approval.get("generated_by_checkpoint") is not True,
    }
    return all(checks.values()), [name for name, passed in checks.items() if not passed]


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, approval_path: Path = DEFAULT_APPROVAL_PATH) -> dict[str, Any]:
    approval = read_json(approval_path)
    valid, missing = validate_owner_approval(approval) if approval else (False, ["owner_approval_evidence_not_present"])
    decision = DECISION_READY if valid else DECISION_MISSING
    report = {
        "campaign": "RF13.2",
        "decision": decision,
        "approval_present": bool(approval),
        "approval_valid": valid,
        "missing_or_invalid": missing,
        "approval_evidence_path": str(approval_path),
        "approval_not_synthesized": True,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "owner_approval_required.json", report)
    (out_dir / "owner_approval_template.md").write_text(
        "# RF13.2 Owner Approval\n\nDecision requested: approve limited-scope rollout for legal-location, enumeration, and explicit point/clause/article lookup.\n\nNot approved: all traffic, RF11 all traffic, or a full Supabase context-ready claim.\n\nKnown caveat: `context_limited_caveat=true`.\n\nRollback: kill switch available; route `bm25_safe_router`.\n\nApproved by:\n\nDate/time:\n\nRollout window:\n\nNotes:\n",
        encoding="utf-8",
    )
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
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
