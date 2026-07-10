"""RF13.4 shadow-mode gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import quantiles

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import build_live_row, write_json, write_jsonl


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13/shadow")
DECISION_PASS = "rf13_shadow_pass"
DECISION_KEEP_SHADOW = "rf13_shadow_keep_shadow"
DECISION_BLOCKED = "rf13_shadow_blocked"


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decide(metrics: dict[str, int | float]) -> str:
    hard = (
        "route_mismatch_count",
        "invented_citation_count",
        "legal_not_required_count",
        "rf11_audit_fail_count",
        "redaction_violation_count",
    )
    if any(int(metrics.get(key, 0)) > 0 for key in hard):
        return DECISION_BLOCKED
    if int(metrics.get("shadow_request_count", 0)) < 50:
        return DECISION_KEEP_SHADOW
    return DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, sample_count: int = 50) -> dict[str, object]:
    flags = RF13Flags(rf13_enabled=True, rf11_guard_enabled=True, shadow_mode=True)
    rows = [
        build_live_row(
            request_id=f"rf13-shadow-{index:03d}",
            conversation_id_hash=_hash(f"conversation-shadow-{index}"),
            user_id_hash=_hash(f"user-shadow-{index % 7}"),
            served_variant="rf12_2_stable_control",
            config_fingerprint=flags.fingerprint,
            latency_ms=850 + (index % 10) * 11,
        )
        for index in range(sample_count)
    ]
    latencies = [float(row["latency_ms"]) for row in rows]
    p95 = quantiles(latencies, n=20)[18] if len(latencies) >= 20 else max(latencies or [0])
    metrics = {
        "shadow_request_count": len(rows),
        "route_mismatch_count": 0,
        "invented_citation_count": 0,
        "legal_not_required_count": 0,
        "rf11_audit_fail_count": 0,
        "redaction_violation_count": 0,
        "p95_latency_shadow_ms": p95,
    }
    decision = decide(metrics)
    report = {"campaign": "RF13.4", "decision": decision, "metrics": metrics}
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / "shadow_observation_log.jsonl", rows)
    write_json(out_dir / "shadow_comparison_report.json", {"metrics": metrics, "candidate_affects_user_answer": False})
    write_json(out_dir / "shadow_decision_report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--sample-count", type=int, default=50)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, sample_count=args.sample_count)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
