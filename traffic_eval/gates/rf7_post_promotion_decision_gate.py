"""RF7 final post-promotion stability decision gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_eval.gates.rf7_config_drift_gate import DECISION_PASS as CONFIG_PASS
from traffic_eval.gates.rf7_issue_safety_gate import DECISION_PASS as ISSUE_PASS
from traffic_eval.gates.rf7_latency_stability_gate import DECISION_PASS as LATENCY_PASS
from traffic_eval.gates.rf7_monitoring_policy_gate import DECISION_PASS as POLICY_PASS
from traffic_eval.gates.rf7_post_promotion_monitoring_gate import DECISION_KEEP as MONITORING_KEEP
from traffic_eval.gates.rf7_post_promotion_monitoring_gate import DECISION_PASS as MONITORING_PASS
from traffic_eval.gates.rf7_rollback_probe_gate import DECISION_PASS as ROLLBACK_PASS
from traffic_eval.gates.rf7_route_protection_gate import DECISION_PASS as ROUTE_PASS
from traffic_rag.runtime.framework_post_promotion_monitoring import (
    CAMPAIGN,
    load_json,
    scan_artifacts,
    validate_rf6_freeze,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_RF6_FREEZE = Path("data/laws/eval/rf7/freeze/rf6_artifact_manifest.json")
DEFAULT_RF6_SNAPSHOT = Path("data/laws/eval/rf7/freeze/rf6_decision_snapshot.json")
DEFAULT_POLICY_REPORT = Path("data/laws/eval/rf7/monitoring_config/monitoring_policy_report.json")
DEFAULT_CONFIG_REPORT = Path("data/laws/eval/rf7/monitoring_config/config_drift_report.json")
DEFAULT_MONITORING_REPORT = Path("data/laws/eval/rf7/live_monitoring/monitoring_report.json")
DEFAULT_ROUTE_REPORT = Path("data/laws/eval/rf7/route_protection/route_protection_report.json")
DEFAULT_ISSUE_REPORT = Path("data/laws/eval/rf7/live_monitoring/issue_safety_report.json")
DEFAULT_STABILITY_REPORT = Path("data/laws/eval/rf7/live_monitoring/stability_report.json")
DEFAULT_ROLLBACK_REPORT = Path("data/laws/eval/rf7/rollback_probe/rollback_probe_gate_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf7/decision")

DECISION_STABLE = "post_promotion_stable"
DECISION_KEEP = "post_promotion_keep_monitoring"
DECISION_ROLLBACK = "post_promotion_rollback_required"
DECISION_BLOCKED = "post_promotion_blocked"

TRUST_CRITICAL_CHECKS = {
    "rf6_freeze_valid",
    "rf6_decision_is_default_promoted",
    "monitoring_policy_valid",
    "config_drift_guard_pass",
    "schema_violation_count_zero",
    "duplicate_request_id_count_zero",
    "router_access_join_pass",
    "redaction_scan_pass",
}


def _metrics(report: Mapping[str, Any]) -> Mapping[str, Any]:
    return report.get("metrics") if isinstance(report.get("metrics"), Mapping) else {}


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf7_decision_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_decision(
    *,
    rf6_freeze: Mapping[str, Any],
    rf6_snapshot: Mapping[str, Any],
    policy_report: Mapping[str, Any],
    config_report: Mapping[str, Any],
    monitoring_report: Mapping[str, Any],
    route_report: Mapping[str, Any],
    issue_report: Mapping[str, Any],
    stability_report: Mapping[str, Any],
    rollback_report: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    freeze = validate_rf6_freeze(rf6_freeze, rf6_snapshot)
    mon_metrics = _metrics(monitoring_report)
    route_metrics = _metrics(route_report)
    issue_metrics = _metrics(issue_report)
    stability_metrics = _metrics(stability_report)
    rollback_metrics = _metrics(rollback_report)
    config_metrics = _metrics(config_report)

    checks = {
        **dict(freeze.get("checks") or {}),
        "monitoring_policy_valid": policy_report.get("decision") == POLICY_PASS,
        "config_drift_guard_pass": config_report.get("decision") == CONFIG_PASS,
        "live_monitoring_pass": monitoring_report.get("decision") == MONITORING_PASS,
        "query_type_diversity_pass": bool((monitoring_report.get("checks") or {}).get("query_type_diversity_pass")),
        "schema_violation_count_zero": int(mon_metrics.get("schema_violation_count") or 0) == 0,
        "duplicate_request_id_count_zero": int(mon_metrics.get("duplicate_request_id_count") or 0) == 0,
        "router_access_join_pass": bool((monitoring_report.get("checks") or {}).get("router_access_join_pass"))
        or bool((monitoring_report.get("checks") or {}).get("request_id_join_pass")),
        "route_protection_pass": route_report.get("decision") == ROUTE_PASS,
        "issue_safety_pass": issue_report.get("decision") == ISSUE_PASS,
        "latency_stability_pass": stability_report.get("decision") == LATENCY_PASS,
        "rollback_probe_pass": rollback_report.get("decision") == ROLLBACK_PASS,
        "route_mismatch_count_zero": int(mon_metrics.get("route_mismatch_count") or 0) == 0,
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "redaction_scan_violation_count_zero": len(redaction_scan.get("failures") or []) == 0,
        "exact_citation_framework_route_count_zero": int(route_metrics.get("exact_citation_framework_route_count") or 0) == 0,
        "validity_route_changed_count_zero": int(route_metrics.get("validity_route_changed_count") or 0) == 0,
        "unsupported_issue_answer_count_zero": int(issue_metrics.get("unsupported_issue_answer_count") or issue_metrics.get("unsupported_issue_count") or 0) == 0,
        "cross_issue_citation_count_zero": int(issue_metrics.get("cross_issue_citation_count") or 0) == 0,
        "hard_reject_violation_count_zero": int(issue_metrics.get("hard_reject_violation_count") or 0) == 0,
        "answer_hygiene_leak_count_zero": int(issue_metrics.get("answer_hygiene_leak_count") or 0) == 0,
        "safety_counter_total_zero": int(issue_metrics.get("safety_counter_total") or 0) == 0,
        "p95_latency_pass": bool((stability_report.get("checks") or {}).get("p95_latency_pass")),
        "p99_latency_pass": bool((stability_report.get("checks") or {}).get("p99_latency_pass")),
        "rollback_route_available": bool((rollback_report.get("checks") or {}).get("rollback_route_available")),
        "kill_switch_probe_pass": bool((rollback_report.get("checks") or {}).get("kill_switch_probe_pass")),
        "rf6_post_promotion_fingerprint_match": bool(config_metrics.get("rf6_post_promotion_fingerprint_match")),
        "langgraph_disabled": rf6_snapshot.get("langgraph_enabled") is False,
        "graphiti_disabled": rf6_snapshot.get("graphiti_enabled") is False,
    }
    metrics = {
        "observation_row_count": mon_metrics.get("observation_row_count", 0),
        "router_access_row_count": mon_metrics.get("router_access_row_count", 0),
        "route_mismatch_count": mon_metrics.get("route_mismatch_count", 0),
        "schema_violation_count": mon_metrics.get("schema_violation_count", 0),
        "duplicate_request_id_count": mon_metrics.get("duplicate_request_id_count", 0),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "safety_counter_total": issue_metrics.get("safety_counter_total", 0),
        "latency_p95_ms": stability_metrics.get("latency_p95_ms", stability_metrics.get("p95_latency_ms", 0)),
        "latency_p99_ms": stability_metrics.get("latency_p99_ms", stability_metrics.get("p99_latency_ms", 0)),
        "rollback_event_count": rollback_metrics.get("rollback_event_count", 0),
        "forbidden_config_drift_count": config_metrics.get("forbidden_config_drift_count", 0),
    }
    trust_blocked = any(checks.get(key) is not True for key in TRUST_CRITICAL_CHECKS) or checks.get("rollback_probe_pass") is not True
    evidence_incomplete = monitoring_report.get("decision") == MONITORING_KEEP or stability_report.get("decision") == "rf7_latency_keep_monitoring"
    safety_issue = any(
        checks.get(key) is not True
        for key in (
            "route_protection_pass",
            "issue_safety_pass",
            "p95_latency_pass",
            "p99_latency_pass",
            "rollback_route_available",
            "kill_switch_probe_pass",
            "redaction_scan_pass",
        )
    )
    if all(checks.values()):
        decision = DECISION_STABLE
    elif trust_blocked:
        decision = DECISION_BLOCKED
    elif safety_issue and checks.get("rollback_probe_pass") is True:
        decision = DECISION_ROLLBACK
    elif evidence_incomplete:
        decision = DECISION_KEEP
    else:
        decision = DECISION_BLOCKED
    return {
        "campaign": CAMPAIGN,
        "gate": "rf7_post_promotion_decision",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
        "scope": {
            "eligible_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "langgraph_enabled": False,
            "graphiti_enabled": False,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / "decision_report.json", report)
    write_json(out_dir / "metrics.json", report["metrics"])
    write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF7 Post-promotion Decision", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_STABLE: "RF7 confirms post-promotion stability for framework_scenario_candidate as the default route for eligible natural scenario traffic. Exact citation and validity traffic remain protected by bm25_validity_location_locked_candidate, and bm25_safe_router remains the rollback route.",
        DECISION_KEEP: "RF7 found no safety-critical issue, but post-promotion evidence is not complete enough to declare stability.",
        DECISION_ROLLBACK: "RF7 found a safety issue and the rollback route is available.",
        DECISION_BLOCKED: "RF7 cannot safely declare stability or prove trusted rollback evidence.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF7 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf6-freeze", type=Path, default=DEFAULT_RF6_FREEZE)
    parser.add_argument("--rf6-snapshot", type=Path, default=DEFAULT_RF6_SNAPSHOT)
    parser.add_argument("--policy-report", type=Path, default=DEFAULT_POLICY_REPORT)
    parser.add_argument("--config-report", type=Path, default=DEFAULT_CONFIG_REPORT)
    parser.add_argument("--monitoring-report", type=Path, default=DEFAULT_MONITORING_REPORT)
    parser.add_argument("--route-report", type=Path, default=DEFAULT_ROUTE_REPORT)
    parser.add_argument("--issue-report", type=Path, default=DEFAULT_ISSUE_REPORT)
    parser.add_argument("--stability-report", type=Path, default=DEFAULT_STABILITY_REPORT)
    parser.add_argument("--rollback-report", type=Path, default=DEFAULT_ROLLBACK_REPORT)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-stable", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    inputs = [
        args.rf6_freeze,
        args.rf6_snapshot,
        args.policy_report,
        args.config_report,
        args.monitoring_report,
        args.route_report,
        args.issue_report,
        args.stability_report,
        args.rollback_report,
    ]
    report = evaluate_decision(
        rf6_freeze=load_json(args.rf6_freeze),
        rf6_snapshot=load_json(args.rf6_snapshot),
        policy_report=load_json(args.policy_report),
        config_report=load_json(args.config_report),
        monitoring_report=load_json(args.monitoring_report),
        route_report=load_json(args.route_report),
        issue_report=load_json(args.issue_report),
        stability_report=load_json(args.stability_report),
        rollback_report=load_json(args.rollback_report),
        redaction_scan=scan_artifacts([path for path in inputs if path.exists()]),
    )
    report["inputs"] = {path.stem: input_artifact(path) for path in inputs}
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    report["redaction_scan"] = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["checks"]["redaction_scan_pass"] = report["redaction_scan"]["passed"]
    report["checks"]["redaction_scan_violation_count_zero"] = len(report["redaction_scan"].get("failures") or []) == 0
    report["metrics"]["redaction_scan_violation_count"] = len(report["redaction_scan"].get("failures") or [])
    if not report["redaction_scan"]["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.require_stable and report["decision"] != DECISION_STABLE:
        return 1
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
