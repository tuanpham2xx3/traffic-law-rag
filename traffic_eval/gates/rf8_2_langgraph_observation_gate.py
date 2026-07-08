"""RF8.2 LangGraph controlled-canary observation gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact
from traffic_eval.gates.rf8_2_preflight_gate import DECISION_PASS as PREFLIGHT_PASS
from traffic_rag.runtime import langgraph_controlled_canary as canary
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_BASE_DIR = Path("data/laws/eval/rf8_2")
DEFAULT_OUT_DIR = DEFAULT_BASE_DIR / "observation"

DECISION_PASS = "rf8_2_observation_pass"
DECISION_KEEP = "rf8_2_observation_keep_shadow"
DECISION_BLOCKED = "rf8_2_observation_blocked"


def _route_mismatches(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for row in rows:
        query_type = row.get("query_type")
        route = row.get("served_route")
        candidate = row.get("candidate_assigned") is True
        control = row.get("control_assigned") is True
        ok = True
        if query_type == canary.QUERY_TYPE_SCENARIO:
            ok = (candidate and route == canary.LANGGRAPH_SCENARIO_CANDIDATE) or (control and route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE)
        elif query_type in {canary.QUERY_TYPE_EXACT, canary.QUERY_TYPE_VALIDITY, canary.QUERY_TYPE_SCENARIO_VALIDITY}:
            ok = route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE and not candidate
        elif query_type in {canary.QUERY_TYPE_AMBIGUOUS, canary.QUERY_TYPE_LOW_CONFIDENCE}:
            ok = route == RETRIEVER_BM25_SAFE_ROUTER and not candidate
        if not ok:
            failures.append({"request_id": row.get("request_id"), "query_type": query_type, "served_route": route, "reason": "route_policy_mismatch"})
    return failures


def _sum(rows: list[dict[str, Any]], field: str) -> int:
    return sum(int(row.get(field) or 0) for row in rows)


def evaluate_observation(
    *,
    preflight_report: Mapping[str, Any],
    observations: list[dict[str, Any]],
    routers: list[dict[str, Any]],
    node_traces: list[dict[str, Any]],
) -> dict[str, Any]:
    config = preflight_report.get("config") if isinstance(preflight_report.get("config"), Mapping) else {}
    validation = canary.validate_live_capture(observations, routers, node_traces, config=config)
    route_mismatches = _route_mismatches(observations)
    candidate_count = sum(1 for row in observations if row.get("candidate_assigned") is True and row.get("query_type") == canary.QUERY_TYPE_SCENARIO)
    control_count = sum(1 for row in observations if row.get("control_assigned") is True and row.get("query_type") == canary.QUERY_TYPE_SCENARIO)
    served_retriever_mismatch_count = sum(1 for row in observations + routers if row.get("served_route") != row.get("served_retriever"))
    latencies = [float(row.get("latency_ms") or 0.0) for row in observations]
    latency_p95 = canary.percentile(latencies, 0.95)
    latency_p99 = canary.percentile(latencies, 0.99)
    safety = {
        "unsupported_issue_answer_count": _sum(observations, "unsupported_issue_answer_count"),
        "cross_issue_citation_count": _sum(observations, "cross_issue_citation_count"),
        "answer_hygiene_leak_count": _sum(observations, "answer_hygiene_leak_count"),
        "hard_reject_violation_count": _sum(observations, "hard_reject_violation_count"),
        "validity_case_failure_count": _sum(observations, "validity_case_failure_count"),
        "exact_citation_set_mismatch_count": _sum(observations, "exact_citation_set_mismatch_count"),
        "node_error_count": _sum(observations, "node_error_count"),
    }
    checks = {
        "preflight_pass": preflight_report.get("decision") == PREFLIGHT_PASS,
        "live_logs_exist": bool(observations) and bool(routers) and bool(node_traces),
        "live_evidence_count_gt_zero": len(observations) > 0,
        "live_canary_started": preflight_report.get("decision") == PREFLIGHT_PASS and bool(observations),
        "live_canary_window_closed": bool(observations),
        "candidate_observation_count_min_pass": candidate_count >= int(preflight_report.get("metrics", {}).get("min_candidate_observations") or canary.MIN_CANDIDATE),
        "control_observation_count_min_pass": control_count >= int(preflight_report.get("metrics", {}).get("min_control_observations") or canary.MIN_CONTROL),
        "live_capture_schema_valid": validation["checks"]["live_capture_schema_valid"],
        "router_access_join_pass": validation["checks"]["router_access_join_pass"],
        "node_trace_join_pass": validation["checks"]["node_trace_join_pass"],
        "route_mismatch_count_zero": len(route_mismatches) == 0,
        "served_retriever_mismatch_count_zero": served_retriever_mismatch_count == 0,
        "config_fingerprint_match": validation["metrics"]["schema_violation_count"] == 0,
        "trace_redaction_violation_count_zero": validation["checks"]["trace_redaction_violation_count_zero"],
        "unsupported_issue_answer_count_zero": safety["unsupported_issue_answer_count"] == 0,
        "cross_issue_citation_count_zero": safety["cross_issue_citation_count"] == 0,
        "answer_hygiene_leak_count_zero": safety["answer_hygiene_leak_count"] == 0,
        "hard_reject_violation_count_zero": safety["hard_reject_violation_count"] == 0,
        "validity_case_failure_count_zero": safety["validity_case_failure_count"] == 0,
        "exact_citation_set_mismatch_count_zero": safety["exact_citation_set_mismatch_count"] == 0,
        "node_error_count_zero": safety["node_error_count"] == 0,
        "latency_budget_pass": latency_p95 <= 500.0 and latency_p99 <= 1000.0,
    }
    safety_critical = {
        "preflight_pass",
        "live_capture_schema_valid",
        "router_access_join_pass",
        "node_trace_join_pass",
        "route_mismatch_count_zero",
        "served_retriever_mismatch_count_zero",
        "trace_redaction_violation_count_zero",
        "unsupported_issue_answer_count_zero",
        "cross_issue_citation_count_zero",
        "answer_hygiene_leak_count_zero",
        "hard_reject_violation_count_zero",
        "validity_case_failure_count_zero",
        "exact_citation_set_mismatch_count_zero",
        "node_error_count_zero",
    }
    if all(checks.values()):
        decision = DECISION_PASS
    elif any(checks.get(key) is not True for key in safety_critical):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    metrics = {
        "observation_row_count": len(observations),
        "router_access_row_count": len(routers),
        "node_trace_row_count": len(node_traces),
        "candidate_observation_count": candidate_count,
        "control_observation_count": control_count,
        "route_mismatch_count": len(route_mismatches),
        "served_retriever_mismatch_count": served_retriever_mismatch_count,
        "latency_p95_ms": latency_p95,
        "latency_p99_ms": latency_p99,
        **safety,
        **validation["metrics"],
    }
    return {
        "campaign": canary.CAMPAIGN,
        "gate": "rf8_2_langgraph_observation",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": [{"check": key, "code": "rf8_2_observation_check_failed"} for key, value in checks.items() if value is not True],
        "route_mismatches": route_mismatches,
        "schema_failures": validation["schema_failures"],
        "join_failures": validation["join_failures"],
        "node_trace_failures": validation["node_trace_failures"],
        "config": dict(config),
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    public = {key: value for key, value in report.items() if key not in {"route_mismatches"}}
    canary.write_json(out_dir / "observation_report.json", public)
    canary.write_jsonl(out_dir / "observation_failures.jsonl", report["failures"])
    canary.write_jsonl(out_dir / "route_mismatches.jsonl", report["route_mismatches"])
    lines = ["# RF8.2 Observation", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "observation_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_BASE_DIR / "live_capture" / "live_observation_log.jsonl")
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_BASE_DIR / "live_capture" / "router_access_log.jsonl")
    parser.add_argument("--node-trace-log", type=Path, default=DEFAULT_BASE_DIR / "live_capture" / "node_trace_log.jsonl")
    parser.add_argument("--preflight-report", type=Path, default=DEFAULT_BASE_DIR / "preflight" / "preflight_report.json")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_observation(
        preflight_report=canary.load_json(args.preflight_report),
        observations=canary.load_jsonl(args.observation_log),
        routers=canary.load_jsonl(args.router_access_log),
        node_traces=canary.load_jsonl(args.node_trace_log),
    )
    report["inputs"] = {
        "preflight_report": input_artifact(args.preflight_report),
        "observation_log": input_artifact(args.observation_log),
        "router_access_log": input_artifact(args.router_access_log),
        "node_trace_log": input_artifact(args.node_trace_log),
    }
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
