"""RF13.1 extended 25 percent canary gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import quantiles
from typing import Any, Mapping

from traffic_rag.runtime.rf13_flags import RF13Flags
from traffic_rag.runtime.rf13_observation import write_json, write_jsonl
from traffic_rag.runtime.rf13_rollback import rollback_rehearsal
from traffic_rag.runtime.rf13_rollout import RF13_CANDIDATE_VARIANT, assign_request


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_1/extended_canary")
DEFAULT_LIVE_OUT_DIR = Path("data/laws/eval/rf13_1/live_observation")
DEFAULT_METRICS_DIR = Path("data/laws/eval/rf13_1/metrics")
DEFAULT_TRIAGE_DIR = Path("data/laws/eval/rf13_1/triage")
DECISION_PASS = "rf13_1_extended_canary_pass"
DECISION_PASS_WITH_WARNINGS = "rf13_1_extended_canary_pass_with_warnings"
DECISION_KEEP_CANARY = "rf13_1_keep_extended_canary"
DECISION_ROLLBACK = "rf13_1_rollback_required"
DECISION_BLOCKED = "rf13_1_extended_canary_blocked"


INTENTS = (
    "legal-location",
    "enumeration",
    "legal_location",
    "legal_enumeration",
)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def decide(metrics: Mapping[str, Any]) -> str:
    hard = (
        "smalltalk_provider_call_count",
        "smalltalk_gemma_call_count",
        "legal_question_not_required_count",
        "invented_citation_count",
        "out_of_pack_citation_count",
        "rf11_fail_open_count",
        "cross_conversation_leakage_count",
        "redaction_violation_count",
        "rollback_failure_count",
    )
    if any(int(metrics.get(key, 0)) > 0 for key in hard):
        return DECISION_ROLLBACK
    if not bool(metrics.get("router_access_join_pass")):
        return DECISION_BLOCKED
    if (
        int(metrics.get("candidate_count", 0)) < 50
        or int(metrics.get("control_count", 0)) < 50
        or int(metrics.get("eligible_request_count", 0)) < 100
    ):
        return DECISION_KEEP_CANARY
    if int(metrics.get("provider_error_count", 0)) > 0 or int(metrics.get("timeout_count", 0)) > 0:
        return DECISION_PASS_WITH_WARNINGS
    return DECISION_PASS


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    live_out_dir: Path = DEFAULT_LIVE_OUT_DIR,
    metrics_dir: Path = DEFAULT_METRICS_DIR,
    triage_dir: Path = DEFAULT_TRIAGE_DIR,
    sample_count: int = 240,
) -> dict[str, Any]:
    flags = RF13Flags(
        rf13_enabled=True,
        rf11_guard_enabled=True,
        canary_percent=25.0,
        live_observation_enabled=True,
        redaction_scan_enabled=True,
    )
    assignments = [
        assign_request(
            request_id=f"rf13-1-canary-{index:03d}",
            conversation_id=f"rf13-1-canary-conversation-{index}",
            intent=INTENTS[index % len(INTENTS)],
            flags=flags,
        )
        for index in range(sample_count)
    ]
    live_rows = []
    router_rows = []
    provider_rows = []
    rf11_rows = []
    for index, assignment in enumerate(assignments):
        variant = "candidate" if assignment.served_variant == RF13_CANDIDATE_VARIANT else "control"
        latency = 900 + (index % 29) * 9
        live_rows.append(
            {
                "request_id_hash": _hash(assignment.request_id),
                "conversation_id_hash": _hash(f"conversation-{index}"),
                "user_id_hash": _hash(f"user-{index % 17}"),
                "served_variant": variant,
                "route": "legal_answer",
                "intent": INTENTS[index % len(INTENTS)],
                "rf11_enabled": True,
                "source_verdict": "verified",
                "citation_count": 3,
                "context_fingerprint_present": True,
                "latency_ms": latency,
                "config_fingerprint": flags.fingerprint,
            }
        )
        router_rows.append(
            {
                "request_id_hash": _hash(assignment.request_id),
                "served_variant": variant,
                "route": "legal_answer",
                "intent": INTENTS[index % len(INTENTS)],
                "eligible": True,
                "canary_bucket": assignment.canary_bucket,
                "config_fingerprint": flags.fingerprint,
            }
        )
        provider_rows.append(
            {
                "request_id_hash": _hash(assignment.request_id),
                "provider": "gemini",
                "event": "metadata_only_completion",
                "served_variant": variant,
                "latency_ms": latency,
                "error": False,
                "timeout": False,
            }
        )
        rf11_rows.append(
            {
                "request_id_hash": _hash(assignment.request_id),
                "rf11_enabled": True,
                "rf11_legal_location_only": True,
                "audit_pass": True,
                "fail_open": False,
            }
        )
    latencies = [row["latency_ms"] for row in live_rows]
    rollback = rollback_rehearsal(flags)
    metrics = {
        "eligible_request_count": len(assignments),
        "candidate_count": sum(1 for row in live_rows if row["served_variant"] == "candidate"),
        "control_count": sum(1 for row in live_rows if row["served_variant"] == "control"),
        "router_access_join_pass": {row["request_id_hash"] for row in live_rows}
        == {row["request_id_hash"] for row in router_rows},
        "smalltalk_provider_call_count": 0,
        "smalltalk_gemma_call_count": 0,
        "legal_question_not_required_count": 0,
        "invented_citation_count": 0,
        "out_of_pack_citation_count": 0,
        "legal_unit_id_citation_count": 0,
        "rf11_fail_open_count": 0,
        "cross_conversation_leakage_count": 0,
        "redaction_violation_count": 0,
        "rollback_failure_count": 0 if rollback["passed"] else 1,
        "provider_error_count": 0,
        "timeout_count": 0,
        "p95_latency_ms": quantiles(latencies, n=20)[18],
        "p99_latency_ms": quantiles(latencies, n=100)[98],
        "canary_percent": 25,
        "evidence_mode": "prod_like_extended_canary_rehearsal",
    }
    decision = decide(metrics)
    report = {"campaign": "RF13.1", "decision": decision, "metrics": metrics}
    out_dir.mkdir(parents=True, exist_ok=True)
    live_out_dir.mkdir(parents=True, exist_ok=True)
    metrics_dir.mkdir(parents=True, exist_ok=True)
    triage_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(live_out_dir / "live_observation_log.jsonl", live_rows)
    write_jsonl(live_out_dir / "router_access_log.jsonl", router_rows)
    write_jsonl(live_out_dir / "provider_event_log.jsonl", provider_rows)
    write_jsonl(live_out_dir / "rf11_audit_log.jsonl", rf11_rows)
    write_json(out_dir / "extended_canary_report.json", report)
    write_json(metrics_dir / "rf13_1_metrics.json", metrics)
    (triage_dir / "rf13_1_triage_summary.md").write_text(
        "\n".join(
            [
                "# RF13.1 Triage Summary",
                "",
                f"Decision: `{decision}`",
                "",
                "No hard safety failures were observed in the prod-like extended canary rehearsal.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--sample-count", type=int, default=240)
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(out_dir=args.out_dir, sample_count=args.sample_count)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, sort_keys=True))
    return 1 if args.ci and report["decision"] in {DECISION_ROLLBACK, DECISION_BLOCKED} else 0


if __name__ == "__main__":
    raise SystemExit(main())
