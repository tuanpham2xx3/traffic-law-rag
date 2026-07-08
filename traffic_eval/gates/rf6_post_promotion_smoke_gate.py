"""RF6 post-promotion smoke gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_rag.runtime.framework_default_promotion import (
    CAMPAIGN,
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
    post_promotion_state,
    scan_artifacts,
    validate_smoke_rows,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf6/post_promotion/post_promotion_observation_log.jsonl")
DEFAULT_ROUTER_ACCESS_LOG = Path("data/laws/eval/rf6/post_promotion/post_promotion_router_access_log.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf6/post_promotion")

DECISION_PASS = "rf6_post_promotion_smoke_pass"
DECISION_BLOCKED = "rf6_post_promotion_smoke_blocked"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))]


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf6_smoke_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_smoke(*, observation_rows: list[dict[str, Any]], router_rows: list[dict[str, Any]], redaction_scan: Mapping[str, Any]) -> dict[str, Any]:
    state = post_promotion_state()
    join = validate_smoke_rows(observation_rows, router_rows, config_fingerprint=state.fingerprint)
    scenario_rows = [row for row in observation_rows if row.get("query_type") == QUERY_TYPE_SCENARIO]
    exact_rows = [row for row in observation_rows if row.get("query_type") == QUERY_TYPE_EXACT]
    validity_rows = [row for row in observation_rows if row.get("query_type") == QUERY_TYPE_VALIDITY]
    ambiguous_rows = [row for row in observation_rows if row.get("query_type") == QUERY_TYPE_AMBIGUOUS]
    safety_total = sum(
        int(row.get(key) or 0)
        for row in observation_rows
        for key in ("unsupported_issue_answer_count", "cross_issue_citation_count", "hard_reject_violation_count", "validity_case_failure_count", "exact_citation_set_mismatch_count")
    )
    latencies = [float(row.get("latency_ms") or 0.0) for row in observation_rows]
    metrics = {
        "observation_row_count": len(observation_rows),
        "router_access_row_count": len(router_rows),
        "route_mismatch_count": len(join.get("failures") or []),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "safety_counter_total": safety_total,
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_p99_ms": percentile(latencies, 0.99),
        "scenario_row_count": len(scenario_rows),
        "exact_row_count": len(exact_rows),
        "validity_row_count": len(validity_rows),
        "ambiguous_row_count": len(ambiguous_rows),
    }
    checks = {
        "live_logs_exist": bool(observation_rows) and bool(router_rows),
        "router_access_join_pass": join.get("valid") is True and join.get("joined_count") == len(observation_rows) == len(router_rows),
        "scenario_default_route_used": bool(scenario_rows) and all(row.get("served_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE for row in scenario_rows),
        "exact_validity_route_preserved": bool(exact_rows) and bool(validity_rows)
        and all(row.get("served_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE for row in exact_rows + validity_rows),
        "ambiguous_fail_closed": bool(ambiguous_rows) and all(row.get("served_route") == RETRIEVER_BM25_SAFE_ROUTER for row in ambiguous_rows),
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "safety_counters_zero": safety_total == 0,
        "latency_budget_pass": metrics["latency_p95_ms"] <= 500 and metrics["latency_p99_ms"] <= 1000,
    }
    decision = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    return {
        "campaign": CAMPAIGN,
        "gate": "rf6_post_promotion_smoke",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "router_access_join": join,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "post_promotion_smoke_report.json", report)
    write_jsonl(out_dir / "post_promotion_smoke_failures.jsonl", report["failures"])
    lines = ["# RF6 Post-promotion Smoke", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "post_promotion_smoke_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_ROUTER_ACCESS_LOG)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rows = load_jsonl(args.observation_log)
    routers = load_jsonl(args.router_access_log)
    report = evaluate_smoke(
        observation_rows=rows,
        router_rows=routers,
        redaction_scan=scan_artifacts([path for path in [args.observation_log, args.router_access_log] if path.exists()]),
    )
    report["inputs"] = {"observation_log": input_artifact(args.observation_log), "router_access_log": input_artifact(args.router_access_log)}
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["checks"]["redaction_scan_pass"] = report["redaction_scan"]["passed"]
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
