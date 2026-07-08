"""RF4 controlled-canary observation gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_eval.gates.rf4_preflight_gate import (
    DECISION_PASS as PREFLIGHT_PASS,
    input_artifact,
    load_json,
    write_json,
    write_jsonl,
)
from traffic_rag.runtime.framework_controlled_canary import (
    CAMPAIGN,
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
    scan_artifacts,
    validate_observation_rows,
    validate_router_access_join,
    validate_router_access_rows,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_PREFLIGHT_REPORT = Path("data/laws/eval/rf4/preflight/preflight_report.json")
DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf4/canary_capture/live_observation_log.jsonl")
DEFAULT_ROUTER_ACCESS_LOG = Path("data/laws/eval/rf4/canary_capture/router_access_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf4/observation")

DECISION_PASS = "rf4_observation_pass"
DECISION_KEEP = "rf4_observation_keep_shadow"
DECISION_BLOCKED = "rf4_observation_blocked"

SAFETY_CRITICAL_CHECKS = {
    "preflight_pass",
    "observation_schema_valid",
    "router_access_schema_valid",
    "router_access_join_pass",
    "route_policy_pass",
    "served_retriever_match_pass",
    "config_fingerprint_match_pass",
    "protected_route_bypass_pass",
    "safety_counters_zero",
    "redaction_scan_pass",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def route_audit_rows(observation_rows: list[dict[str, Any]], router_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    router_by_id = {str(row.get("request_id")): row for row in router_rows}
    rows: list[dict[str, Any]] = []
    for row in observation_rows:
        request_id = str(row.get("request_id") or "")
        router = router_by_id.get(request_id, {})
        query_type = row.get("query_type")
        served_route = row.get("served_route")
        candidate_assigned = row.get("candidate_assigned") is True
        protected_bypass = router.get("protected_route_bypass") is True
        matched = False
        reason = "unmatched_policy"
        if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
            matched = (
                served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
                and candidate_assigned is False
                and protected_bypass is True
            )
            reason = "protected_bypass" if matched else "protected_route_mismatch"
        elif query_type == QUERY_TYPE_SCENARIO:
            matched = (candidate_assigned and served_route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE) or (
                not candidate_assigned and served_route == RETRIEVER_BM25_SAFE_ROUTER
            )
            reason = "scenario_policy" if matched else "scenario_route_mismatch"
        elif query_type == QUERY_TYPE_AMBIGUOUS:
            matched = served_route == RETRIEVER_BM25_SAFE_ROUTER and candidate_assigned is False
            reason = "ambiguous_fallback" if matched else "ambiguous_route_mismatch"
        rows.append(
            {
                "request_id": request_id,
                "query_type": query_type,
                "route_decision": router.get("route_decision"),
                "served_route": served_route,
                "served_retriever": row.get("served_retriever"),
                "candidate_assigned": candidate_assigned,
                "protected_route_bypass": protected_bypass,
                "matched": matched,
                "reason": reason,
            }
        )
    return rows


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"check": key, "metric_value": metrics.get(key), "code": "rf4_observation_check_failed"}
        for key, value in sorted(checks.items())
        if value is not True
    ]


def evaluate_observation(
    *,
    preflight_report: Mapping[str, Any],
    observation_rows: list[dict[str, Any]],
    router_rows: list[dict[str, Any]],
    redaction_scan: Mapping[str, Any],
    latency_budget_ms: float,
) -> dict[str, Any]:
    config = preflight_report.get("config") if isinstance(preflight_report.get("config"), Mapping) else {}
    fingerprint = str(config.get("fingerprint") or "")
    window_id = str(config.get("window_id") or "")
    bounded = preflight_report.get("owner_approval", {}).get("checks") if isinstance(preflight_report.get("owner_approval"), Mapping) else {}
    min_candidate = int(preflight_report.get("metrics", {}).get("min_candidate_observations") or 1)
    min_control = int(preflight_report.get("metrics", {}).get("min_control_observations") or 1)

    observation_schema = validate_observation_rows(observation_rows, config_fingerprint=fingerprint, window_id=window_id)
    router_schema = validate_router_access_rows(router_rows, config_fingerprint=fingerprint, window_id=window_id)
    join = validate_router_access_join(observation_rows, router_rows)
    route_audit = route_audit_rows(observation_rows, router_rows)
    route_mismatches = [row for row in route_audit if row.get("matched") is not True]
    candidate_count = sum(1 for row in observation_rows if row.get("candidate_assigned") is True and row.get("query_type") == QUERY_TYPE_SCENARIO)
    control_count = sum(1 for row in observation_rows if row.get("control_assigned") is True and row.get("query_type") == QUERY_TYPE_SCENARIO)
    safety_counts = {
        key: sum(int(row.get(key) or 0) for row in observation_rows)
        for key in (
            "unsupported_issue_answer_count",
            "cross_issue_citation_count",
            "hard_reject_violation_count",
            "validity_case_failure_count",
            "exact_citation_set_mismatch_count",
        )
    }
    latencies = [float(row.get("latency_ms") or 0.0) for row in observation_rows]
    latency_p95 = percentile(latencies, 0.95)
    latency_p99 = percentile(latencies, 0.99)
    protected_bad = [
        row for row in observation_rows
        if row.get("query_type") in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}
        and (row.get("candidate_assigned") is True or row.get("served_route") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE)
    ]
    checks = {
        "preflight_pass": preflight_report.get("decision") == PREFLIGHT_PASS,
        "live_logs_exist": bool(observation_rows) and bool(router_rows),
        "live_evidence_count_gt_zero": len(observation_rows) > 0 and len(router_rows) > 0,
        "live_runtime_capture_mode_pass": observation_schema.get("valid") is True and router_schema.get("valid") is True,
        "candidate_observation_count_min_pass": candidate_count >= min_candidate,
        "control_observation_count_min_pass": control_count >= min_control,
        "observation_schema_valid": observation_schema.get("valid") is True,
        "router_access_schema_valid": router_schema.get("valid") is True,
        "router_access_join_pass": join.get("valid") is True and join.get("joined_count") == len(observation_rows) == len(router_rows) and len(observation_rows) > 0,
        "route_policy_pass": len(route_mismatches) == 0,
        "served_retriever_match_pass": all(row.get("served_route") == row.get("served_retriever") for row in observation_rows + router_rows),
        "config_fingerprint_match_pass": all(row.get("config_fingerprint") == fingerprint for row in observation_rows + router_rows),
        "protected_route_bypass_pass": not protected_bad,
        "safety_counters_zero": sum(safety_counts.values()) == 0,
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "latency_budget_pass": latency_p95 <= latency_budget_ms,
    }
    metrics = {
        "observation_row_count": len(observation_rows),
        "router_access_row_count": len(router_rows),
        "candidate_observation_count": candidate_count,
        "control_observation_count": control_count,
        "min_candidate_observations": min_candidate,
        "min_control_observations": min_control,
        "route_mismatch_count": len(route_mismatches),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "latency_p95_ms": latency_p95,
        "latency_p99_ms": latency_p99,
        "latency_budget_ms": latency_budget_ms,
        **safety_counts,
        "owner_bounded_checks_present": bool(bounded),
    }
    if all(checks.values()):
        decision = DECISION_PASS
    elif any(checks.get(key) is not True for key in SAFETY_CRITICAL_CHECKS):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    return {
        "campaign": CAMPAIGN,
        "gate": "rf4_controlled_canary_observation",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "observation_schema": observation_schema,
        "router_access_schema": router_schema,
        "router_access_join": join,
        "route_audit": route_audit,
        "route_mismatches": route_mismatches,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
        "config": dict(config),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    observation_rows = load_jsonl(args.observation_log)
    router_rows = load_jsonl(args.router_access_log)
    report = evaluate_observation(
        preflight_report=load_json(args.preflight_report),
        observation_rows=observation_rows,
        router_rows=router_rows,
        redaction_scan=scan_artifacts([path for path in [args.preflight_report, args.observation_log, args.router_access_log] if path.exists()]),
        latency_budget_ms=args.latency_budget_ms,
    )
    report["inputs"] = {name: input_artifact(path) for name, path in {
        "preflight_report": args.preflight_report,
        "observation_log": args.observation_log,
        "router_access_log": args.router_access_log,
    }.items()}
    return report


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "observation_report.json", {key: value for key, value in report.items() if key not in {"route_audit", "route_mismatches"}})
    write_json(out_dir / "metrics.json", report["metrics"])
    write_json(out_dir / "input_artifacts.json", report.get("inputs", {}))
    write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    write_jsonl(out_dir / "observation_failures.jsonl", report["failures"])
    write_jsonl(out_dir / "route_audit.jsonl", report["route_audit"])
    write_jsonl(out_dir / "route_mismatches.jsonl", report["route_mismatches"])
    lines = ["# RF4 Controlled Canary Observation Gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "observation_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--preflight-report", type=Path, default=DEFAULT_PREFLIGHT_REPORT)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_ROUTER_ACCESS_LOG)
    parser.add_argument("--latency-budget-ms", type=float, default=500.0)
    parser.add_argument("--ci", action="store_true")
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
