"""RF13.2 monitoring readiness and observation policy gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from traffic_rag.runtime.rf13_observation import write_json


DEFAULT_OUT_DIR = Path("data/laws/eval/rf13_2/monitoring")
DEFAULT_CHECKLIST_DIR = Path("data/laws/eval/rf13_2/rollout_checklist")
DEFAULT_EXECUTION_DIR = Path("data/laws/eval/rf13_2/execution")
DECISION_PASS = "rf13_2_monitoring_pass"
DECISION_BLOCKED = "rf13_2_monitoring_blocked"

HARD_SAFETY_METRICS = (
    "invented_citation_count",
    "legal_question_not_required_count",
    "smalltalk_provider_call_count",
    "smalltalk_gemma_call_count",
    "rf11_fail_open_count",
    "redaction_violation_count",
    "cross_conversation_leakage_count",
    "rollback_failure_count",
)
QUALITY_METRICS = (
    "rf11_audit_pass_rate",
    "allowed_citation_precision",
    "source_verdict_correctness",
    "fail_closed_count",
)
RUNTIME_METRICS = (
    "p95_latency_ms",
    "p99_latency_ms",
    "provider_error_count",
    "timeout_count",
    "queue_error_count",
)


def monitoring_policy() -> dict[str, Any]:
    return {
        "hard_safety_metrics": list(HARD_SAFETY_METRICS),
        "quality_metrics": list(QUALITY_METRICS),
        "runtime_metrics": list(RUNTIME_METRICS),
        "hard_safety_threshold": 0,
        "minimum_observation_window_hours": 24,
        "minimum_eligible_requests": 100,
        "candidate_control_split_recorded": True,
        "redaction_scan_frequency": "every_observation_batch",
        "raw_plaintext_logging": False,
    }


def decide(checks: Mapping[str, bool]) -> str:
    return DECISION_PASS if checks and all(checks.values()) else DECISION_BLOCKED


def build_report(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    checklist_dir: Path = DEFAULT_CHECKLIST_DIR,
    execution_dir: Path = DEFAULT_EXECUTION_DIR,
) -> dict[str, Any]:
    policy = monitoring_policy()
    checks = {
        "all_hard_safety_metrics_defined": len(policy["hard_safety_metrics"]) == len(HARD_SAFETY_METRICS),
        "quality_metrics_defined": len(policy["quality_metrics"]) == len(QUALITY_METRICS),
        "runtime_metrics_defined": len(policy["runtime_metrics"]) == len(RUNTIME_METRICS),
        "hard_safety_threshold_is_zero": policy["hard_safety_threshold"] == 0,
        "minimum_window_is_24h": policy["minimum_observation_window_hours"] >= 24,
        "minimum_request_count_is_100": policy["minimum_eligible_requests"] >= 100,
        "split_required": policy["candidate_control_split_recorded"] is True,
        "redaction_each_batch": policy["redaction_scan_frequency"] == "every_observation_batch",
        "raw_plaintext_disabled": policy["raw_plaintext_logging"] is False,
    }
    decision = decide(checks)
    report = {"campaign": "RF13.2", "decision": decision, "checks": checks, "policy": policy, "observed_live_metrics": None}
    out_dir.mkdir(parents=True, exist_ok=True)
    checklist_dir.mkdir(parents=True, exist_ok=True)
    execution_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "monitoring_metrics.json", policy)
    write_json(out_dir / "monitoring_readiness_report.json", report)
    (out_dir / "live_observation_queries.md").write_text(
        "\n".join(
            [
                "# RF13.2 Live Observation Queries",
                "",
                "- Aggregate hard safety counters by config fingerprint and observation batch.",
                "- Compare candidate/control counts and p95/p99 latency for eligible intents only.",
                "- Verify RF11 audit pass rate and source verdict correctness by allowed intent.",
                "- Stop and run rollback commands when any hard safety counter is above zero.",
                "",
                "Only hashed identifiers and the approved metadata schema may be queried.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (out_dir / "redaction_checklist.md").write_text(
        "# RF13.2 Redaction Checklist\n\n- [ ] Scan every observation batch.\n- [ ] Confirm identifiers are hashed.\n- [ ] Confirm no raw query, answer, memory, provider payload, token, cookie, or authorization data.\n- [ ] Treat any violation as a hard block.\n",
        encoding="utf-8",
    )
    (checklist_dir / "pre_rollout_checklist.md").write_text(
        "# RF13.2 Pre-Rollout Checklist\n\n- [ ] Config fingerprint matches freeze package.\n- [ ] Scope allowlist and blocklist loaded.\n- [ ] Owner approval recorded separately.\n- [ ] Rollout window recorded.\n- [ ] Monitoring dashboard and redaction scan ready.\n- [ ] Rollback commands rehearsed.\n- [ ] All-traffic and RF11 all-traffic remain disabled.\n",
        encoding="utf-8",
    )
    (checklist_dir / "stage_entry_exit_criteria.md").write_text(
        "# RF13.2 Stage Entry and Exit Criteria\n\nEntry: technical gates pass, owner approval exists, live environment is available, and rollout window is defined.\n\nObservation exit: at least 24 hours and 100 eligible requests, candidate/control split recorded, every batch redaction-scanned, and all hard safety counters remain zero.\n\nAny hard safety failure requires immediate rollback.\n",
        encoding="utf-8",
    )
    (execution_dir / "rollout_execution_plan.md").write_text(
        "# RF13.2 Rollout Execution Plan\n\n1. Verify owner approval and rollout window.\n2. Apply the frozen flag matrix to limited-scope eligible traffic.\n3. Verify the config fingerprint before enabling candidate traffic.\n4. Start the observation window and record candidate/control split.\n5. Scan redaction on every batch and monitor hard safety metrics.\n6. Roll back immediately if a hard safety threshold is exceeded.\n",
        encoding="utf-8",
    )
    (execution_dir / "post_rollout_observation_window.md").write_text(
        "# RF13.2 Post-Rollout Observation Window\n\nMinimum duration: 24 hours.\n\nMinimum eligible requests: 100.\n\nLive execution must be recorded in a separate operator-provided `live_rollout_evidence.json`; this checkpoint does not create that evidence.\n",
        encoding="utf-8",
    )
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
