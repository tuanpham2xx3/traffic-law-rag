"""RF13.3 live observation evidence gate."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import read_json, write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_3/live_observation")
DEFAULT_METRICS_DIR = Path("data/laws/eval/rf13_3/metrics")
DEFAULT_EVIDENCE = DEFAULT_OUT_DIR / "live_rollout_evidence.json"
DECISION_NOT_STARTED = "rf13_3_live_observation_not_started"
DECISION_PENDING = "rf13_3_live_observation_pending"
DECISION_PASS = "rf13_3_live_observation_pass"
DECISION_FAILED = "rf13_3_live_observation_failed"

HARD_METRICS = (
    "invented_citation_count", "legal_question_not_required_count", "smalltalk_provider_call_count",
    "smalltalk_gemma_call_count", "rf11_fail_open_count", "redaction_violation_count",
    "cross_conversation_leakage_count", "rollback_failure_count",
)
RUNTIME_METRICS = (
    "p95_latency_ms", "p99_latency_ms", "provider_error_count", "timeout_count", "queue_error_count",
    "fail_closed_count", "rf11_audit_pass_rate", "source_verdict_correctness",
)


def observation_hours(started_at: Any, observed_at: Any) -> float:
    try:
        start = datetime.fromisoformat(str(started_at).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(observed_at).replace("Z", "+00:00"))
        return max(0.0, (end - start).total_seconds() / 3600)
    except ValueError:
        return 0.0


def decide(*, evidence_present: bool, evidence_valid: bool, hard_failures: list[str], hours: float, eligible_requests: int) -> str:
    if not evidence_present:
        return DECISION_NOT_STARTED
    if not evidence_valid or hard_failures:
        return DECISION_FAILED
    if hours < 24 or eligible_requests < 100:
        return DECISION_PENDING
    return DECISION_PASS


def build_report(*, out_dir: Path = DEFAULT_OUT_DIR, metrics_dir: Path = DEFAULT_METRICS_DIR, evidence_path: Path = DEFAULT_EVIDENCE) -> dict[str, Any]:
    evidence = read_json(evidence_path)
    metrics = evidence.get("metrics") if isinstance(evidence.get("metrics"), Mapping) else {}
    complete_metrics = all(name in metrics and isinstance(metrics[name], (int, float)) for name in (*HARD_METRICS, *RUNTIME_METRICS))
    evidence_valid = bool(evidence) and all(
        (
            evidence.get("evidence_type") == "live_rollout_observation",
            evidence.get("rollout_enabled") is True,
            evidence.get("limited_scope_only") is True,
            evidence.get("all_traffic_rollout") is False,
            evidence.get("generated_by_checkpoint") is not True,
            bool(str(evidence.get("config_fingerprint", "")).strip()),
            complete_metrics,
        )
    )
    hours = observation_hours(evidence.get("observation_started_at"), evidence.get("observed_at")) if evidence else 0.0
    eligible = int(evidence.get("eligible_request_count", 0)) if evidence else 0
    hard_failures = [name for name in HARD_METRICS if float(metrics.get(name, 0)) > 0] if complete_metrics else []
    decision = decide(evidence_present=bool(evidence), evidence_valid=evidence_valid, hard_failures=hard_failures, hours=hours, eligible_requests=eligible)
    report = {
        "campaign": "RF13.3", "decision": decision, "evidence_present": bool(evidence),
        "evidence_valid": evidence_valid, "observation_hours": hours, "eligible_request_count": eligible,
        "hard_failures": hard_failures, "minimum_window_hours": 24, "minimum_eligible_requests": 100,
        "live_rollout_evidence_synthesized": False,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in ("live_observation_log.jsonl", "router_access_log.jsonl", "provider_event_log.jsonl", "rf11_audit_log.jsonl"):
        path = out_dir / name
        if not path.exists():
            path.write_text("", encoding="utf-8")
    write_json(out_dir / "live_observation_report.json", report)
    write_json(metrics_dir / "rf13_3_live_metrics.json", {"evidence_present": bool(evidence), "metrics": dict(metrics) if evidence else None})
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, evidence_path=args.evidence)
    print(json.dumps({"decision": report["decision"]}, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
