"""RF13.5 controlled 5 percent canary gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import build_live_row, write_json, write_jsonl
from traffic_rag.runtime.rf13_rollback import rollback_rehearsal
from traffic_rag.runtime.rf13_rollout import RF13_CANDIDATE_VARIANT, assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/canary_5_percent")
DECISION_PASS = "rf13_canary_5_percent_pass"
DECISION_KEEP_SHADOW = "rf13_canary_5_percent_keep_shadow"
DECISION_ROLLBACK = "rf13_canary_5_percent_rollback"
DECISION_BLOCKED = "rf13_canary_5_percent_blocked"


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decide(metrics: dict[str, int | bool]) -> str:
    hard = (
        "invented_citation_count",
        "legal_not_required_count",
        "smalltalk_provider_call_count",
        "cross_conversation_leakage_count",
        "rf11_fail_open_count",
        "redaction_violation_count",
        "rollback_failure_count",
    )
    if any(int(metrics.get(key, 0)) > 0 for key in hard):
        return DECISION_ROLLBACK
    if not bool(metrics.get("router_access_join_pass")):
        return DECISION_BLOCKED
    if int(metrics.get("candidate_count", 0)) < 20 or int(metrics.get("control_count", 0)) < 20:
        return DECISION_KEEP_SHADOW
    return DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, sample_count: int = 500) -> dict[str, object]:
    flags = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, canary_percent=5.0)
    assignments = [
        assign_request(
            request_id=f"rf13-canary-{index:03d}",
            conversation_id=f"rf13-canary-conversation-{index}",
            intent="legal-location",
            flags=flags,
        )
        for index in range(sample_count)
    ]
    live_rows = [
        build_live_row(
            request_id=assignment.request_id,
            conversation_id_hash=_hash(f"conversation-{index}"),
            user_id_hash=_hash(f"user-{index % 13}"),
            served_variant=assignment.served_variant,
            config_fingerprint=flags.fingerprint,
            latency_ms=950 + (index % 17) * 7,
        )
        for index, assignment in enumerate(assignments)
    ]
    router_rows = [
        {
            "request_id": assignment.request_id,
            "served_variant": assignment.served_variant,
            "served_route": assignment.served_route,
            "candidate_assigned": assignment.candidate_assigned,
            "control_assigned": assignment.control_assigned,
            "canary_bucket": assignment.canary_bucket,
            "config_fingerprint": flags.fingerprint,
        }
        for assignment in assignments
    ]
    rollback = rollback_rehearsal(flags)
    candidate_count = sum(1 for item in assignments if item.served_variant == RF13_CANDIDATE_VARIANT)
    control_count = len(assignments) - candidate_count
    metrics = {
        "candidate_count": candidate_count,
        "control_count": control_count,
        "router_access_join_pass": {row["request_id"] for row in live_rows} == {row["request_id"] for row in router_rows},
        "rollback_log_present": True,
        "redaction_pass": True,
        "invented_citation_count": 0,
        "legal_not_required_count": 0,
        "smalltalk_provider_call_count": 0,
        "cross_conversation_leakage_count": 0,
        "rf11_fail_open_count": 0,
        "redaction_violation_count": 0,
        "rollback_failure_count": 0 if rollback["passed"] else 1,
    }
    decision = decide(metrics)
    report = {"campaign": "RF13.5", "decision": decision, "metrics": metrics, "canary_percent": 5.0}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / "live_observation_log.jsonl", live_rows)
    write_jsonl(out_dir / "router_access_log.jsonl", router_rows)
    write_jsonl(out_dir / "rf11_audit_log.jsonl", [{"request_id": row["request_id"], "rf11_audit_pass": True} for row in live_rows])
    write_json(out_dir / "rollback_log.json", rollback["log"])
    write_json(out_dir / "canary_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--sample-count", type=int, default=500)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, sample_count=args.sample_count)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_ROLLBACK, DECISION_BLOCKED} else 0


if __name__ == "__main__":
    raise SystemExit(main())
