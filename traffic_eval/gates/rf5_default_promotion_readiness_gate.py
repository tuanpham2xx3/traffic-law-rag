"""RF5 final decision gate for framework_scenario_candidate gradual rollout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf5_rollout_observation_gate import (
    DECISION_PASS as OBSERVATION_PASS,
    load_jsonl,
)
from traffic_eval.gates.rf5_preflight_gate import (
    DECISION_PASS as PREFLIGHT_PASS,
    input_artifact,
    load_json,
    route_baseline_valid,
    write_json,
    write_jsonl,
)
from traffic_rag.runtime.framework_rollout import (
    CAMPAIGN,
    runtime_default_config_guard_pass,
    scan_artifacts,
    validate_rollback_log,
)
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE


DEFAULT_PREFLIGHT_REPORT = Path("data/laws/eval/rf5/preflight/preflight_report.json")
DEFAULT_OBSERVATION_REPORT = Path("data/laws/eval/rf5/observation/observation_report.json")
DEFAULT_REGRESSION_REPORT = Path("data/laws/eval/rf5/regression/regression_report.json")
DEFAULT_ROUTE_BASELINE = Path("data/laws/eval/rf5/freeze/route_baseline.json")
DEFAULT_ROLLBACK_LOG = Path("data/laws/eval/rf5/live_capture/live_rollback_log.json")
DEFAULT_ROUTER_ACCESS_LOG = Path("data/laws/eval/rf5/live_capture/router_access_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf5/decision")

DECISION_DEFAULT_READY = "default_promotion_ready"
DECISION_ROLLOUT_PASS = "gradual_rollout_observed_pass"
DECISION_KEEP = "keep_controlled_canary"
DECISION_BLOCKED = "blocked"

SAFETY_CRITICAL_CHECKS = {
    "preflight_pass",
    "observation_pass",
    "rollback_log_valid",
    "rollback_probe_router_join_pass",
    "runtime_default_config_guard_pass",
    "no_default_route_change",
    "redaction_scan_pass",
    "no_safety_counter_violations",
    "no_route_mismatches",
    "no_config_fingerprint_mismatch",
}


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"check": key, "metric_value": metrics.get(key), "code": "rf5_decision_check_failed"}
        for key, value in sorted(checks.items())
        if value is not True
    ]


def rollback_probe_join(rollback_log: Mapping[str, Any], router_rows: list[dict[str, Any]]) -> dict[str, Any]:
    router_ids = {str(row.get("request_id")) for row in router_rows}
    events = rollback_log.get("events") if isinstance(rollback_log.get("events"), list) else []
    required = {"pre_rollback_candidate_probe", "post_rollback_safe_router_probe"}
    missing = []
    for event in events:
        if not isinstance(event, Mapping) or event.get("event") not in required:
            continue
        request_id = str(event.get("request_id") or "")
        if request_id not in router_ids:
            missing.append({"event": event.get("event"), "request_id": request_id, "reason": "missing_router_access_probe"})
    return {"valid": not missing, "failures": missing}


def evaluate_decision(
    *,
    preflight_report: Mapping[str, Any],
    observation_report: Mapping[str, Any],
    regression_report: Mapping[str, Any],
    route_baseline: Mapping[str, Any],
    rollback_log: Mapping[str, Any],
    router_rows: list[dict[str, Any]],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    config = preflight_report.get("config") if isinstance(preflight_report.get("config"), Mapping) else {}
    fingerprint = str(config.get("fingerprint") or "")
    window_id = str(config.get("window_id") or "")
    stage = str(config.get("stage") or "")
    rollback_check = validate_rollback_log(rollback_log, config_fingerprint=fingerprint, window_id=window_id)
    rollback_join = rollback_probe_join(rollback_log, router_rows)
    obs_metrics = observation_report.get("metrics") if isinstance(observation_report.get("metrics"), Mapping) else {}
    safety_total = sum(int(obs_metrics.get(key) or 0) for key in (
        "unsupported_issue_answer_count",
        "cross_issue_citation_count",
        "hard_reject_violation_count",
        "validity_case_failure_count",
        "exact_citation_set_mismatch_count",
    ))
    checks = {
        "preflight_pass": preflight_report.get("decision") == PREFLIGHT_PASS,
        "observation_pass": observation_report.get("decision") == OBSERVATION_PASS,
        "rollback_log_valid": rollback_check.get("valid") is True,
        "rollback_probe_router_join_pass": rollback_join.get("valid") is True,
        "runtime_default_config_guard_pass": runtime_default_config_guard_pass(),
        "no_default_route_change": route_baseline_valid(route_baseline),
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "no_safety_counter_violations": safety_total == 0,
        "no_route_mismatches": int(obs_metrics.get("route_mismatch_count") or 0) == 0,
        "no_config_fingerprint_mismatch": bool((observation_report.get("checks") or {}).get("config_fingerprint_match_pass")),
        "candidate_and_control_observed": int(obs_metrics.get("candidate_observation_count") or 0) > 0
        and int(obs_metrics.get("control_observation_count") or 0) > 0,
        "rf5_regression_pass": regression_report.get("decision") in {"rf5_regression_pass", "pass"} or regression_report.get("rf5_regression_pass") is True,
        "full_suite_clean_or_waived": regression_report.get("full_suite_clean_or_waived") is True,
        "production_default_not_promoted_during_rf5": route_baseline.get("production_default_changed") is False,
    }
    metrics = {
        "observation_row_count": obs_metrics.get("observation_row_count", 0),
        "router_access_row_count": obs_metrics.get("router_access_row_count", 0),
        "candidate_observation_count": obs_metrics.get("candidate_observation_count", 0),
        "control_observation_count": obs_metrics.get("control_observation_count", 0),
        "route_mismatch_count": obs_metrics.get("route_mismatch_count", 0),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "safety_counter_total": safety_total,
        "rollback_event_count": rollback_check.get("event_count", 0),
        "stage": stage,
    }
    rollout_clean = (
        checks["preflight_pass"]
        and checks["observation_pass"]
        and checks["rollback_log_valid"]
        and checks["rollback_probe_router_join_pass"]
        and checks["runtime_default_config_guard_pass"]
        and checks["no_default_route_change"]
        and checks["redaction_scan_pass"]
        and checks["no_safety_counter_violations"]
        and checks["no_route_mismatches"]
        and checks["no_config_fingerprint_mismatch"]
        and checks["candidate_and_control_observed"]
    )
    if all(checks.values()) and stage == "stage_2":
        decision = DECISION_DEFAULT_READY
    elif rollout_clean:
        decision = DECISION_ROLLOUT_PASS
    elif any(checks.get(key) is not True for key in SAFETY_CRITICAL_CHECKS):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    return {
        "campaign": CAMPAIGN,
        "gate": "rf5_default_promotion_readiness",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "rollback_check": rollback_check,
        "rollback_probe_join": rollback_join,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
        "scope": {
            "candidate_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "production_default_changed": False,
        },
        "config": dict(config),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    paths = [args.preflight_report, args.observation_report, args.regression_report, args.route_baseline, args.rollback_log, args.router_access_log]
    report = evaluate_decision(
        preflight_report=load_json(args.preflight_report),
        observation_report=load_json(args.observation_report),
        regression_report=load_json(args.regression_report),
        route_baseline=load_json(args.route_baseline),
        rollback_log=load_json(args.rollback_log),
        router_rows=load_jsonl(args.router_access_log),
        redaction_scan=scan_artifacts([path for path in paths if path.exists()]),
    )
    report["inputs"] = {name: input_artifact(path) for name, path in {
        "preflight_report": args.preflight_report,
        "observation_report": args.observation_report,
        "regression_report": args.regression_report,
        "route_baseline": args.route_baseline,
        "rollback_log": args.rollback_log,
        "router_access_log": args.router_access_log,
    }.items()}
    return report


def package_manifest(report: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "campaign": CAMPAIGN,
        "decision": report["decision"],
        "default_promotion_ready": report["decision"] == DECISION_DEFAULT_READY,
        "gradual_rollout_observed_pass": report["decision"] == DECISION_ROLLOUT_PASS,
        "candidate": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "control": RETRIEVER_BM25_SAFE_ROUTER,
        "rollback": RETRIEVER_BM25_SAFE_ROUTER,
        "production_default_changed": False,
        "notes": [
            "RF5 evidence is bounded gradual-rollout evidence only.",
            "Exact and validity traffic remain protected on bm25_validity_location_locked_candidate.",
            "Production default promotion is outside RF5 scope.",
        ],
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "report.json", report)
    write_json(out_dir / "decision_report.json", report)
    write_json(out_dir / "metrics.json", report["metrics"])
    write_json(out_dir / "input_artifacts.json", report.get("inputs", {}))
    write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    write_json(out_dir / "rollback_check.json", report["rollback_check"])
    write_json(out_dir / "default_readiness_manifest.json", package_manifest(report))
    write_jsonl(out_dir / "decision_failures.jsonl", report["failures"])
    lines = ["# RF5 Default Readiness Decision", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "decision_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_DEFAULT_READY: "RF5 evidence is ready for a separate explicit default-promotion action. Production default was not changed.",
        DECISION_ROLLOUT_PASS: "Gradual rollout evidence is clean, but default-readiness is incomplete.",
        DECISION_KEEP: "RF5 evidence is safe but incomplete; keep controlled canary.",
        DECISION_BLOCKED: "A safety-critical RF5 check failed; do not expand rollout traffic.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF5 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--preflight-report", type=Path, default=DEFAULT_PREFLIGHT_REPORT)
    parser.add_argument("--observation-report", type=Path, default=DEFAULT_OBSERVATION_REPORT)
    parser.add_argument("--regression-report", type=Path, default=DEFAULT_REGRESSION_REPORT)
    parser.add_argument("--route-baseline", type=Path, default=DEFAULT_ROUTE_BASELINE)
    parser.add_argument("--rollback-log", type=Path, default=DEFAULT_ROLLBACK_LOG)
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_ROUTER_ACCESS_LOG)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-default-promotion-ready", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    combined = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "scanned_files": int(report["redaction_scan"].get("scanned_files") or 0) + int(output_scan.get("scanned_files") or 0),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["redaction_scan"] = combined
    report["checks"]["redaction_scan_pass"] = combined["passed"]
    report["metrics"]["redaction_scan_violation_count"] = len(combined.get("failures") or [])
    if not combined["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    if args.require_default_promotion_ready and report["decision"] != DECISION_DEFAULT_READY:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

