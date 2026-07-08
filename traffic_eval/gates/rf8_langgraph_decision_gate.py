"""RF8 LangGraph experiment decision gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact, write_json, write_jsonl
from traffic_eval.gates.rf8_langgraph_parity_gate import evaluate_parity as evaluate_parity_gate
from traffic_eval.gates.rf8_langgraph_parity_gate import DECISION_PASS as PARITY_PASS
from traffic_eval.gates.rf8_langgraph_parity_gate import DEFAULT_OUT_DIR as PARITY_OUT_DIR
from traffic_eval.gates.rf8_langgraph_smoke_gate import DECISION_PASS as SMOKE_PASS
from traffic_eval.gates.rf8_langgraph_smoke_gate import DEFAULT_OUT_DIR as SMOKE_OUT_DIR
from traffic_eval.gates.rf8_langgraph_smoke_gate import evaluate_smoke as evaluate_smoke_gate
from traffic_eval.gates.rf8_langgraph_smoke_gate import write_artifacts as write_smoke_artifacts
from traffic_eval.gates.rf8_regression_gate import DECISION_PASS as REGRESSION_PASS
from traffic_eval.gates.rf8_regression_gate import DEFAULT_OUT_DIR as REGRESSION_OUT_DIR
from traffic_eval.gates.rf8_regression_gate import main as regression_main
from traffic_eval.gates.rf8_trace_redaction_gate import DECISION_PASS as TRACE_PASS
from traffic_eval.gates.rf8_trace_redaction_gate import DEFAULT_OUT_DIR as TRACE_OUT_DIR
from traffic_rag.orchestration.langgraph_nodes import node_contracts as build_node_contracts
from traffic_rag.orchestration.langgraph_nodes import route_policy as build_route_policy
from traffic_rag.orchestration.langgraph_trace import read_jsonl, validate_trace_rows
from traffic_rag.orchestration.langgraph_nodes import NODE_NAMES
from traffic_rag.runtime.framework_maintenance_baseline import load_json, sha256_file


DEFAULT_RF7_1_FREEZE = Path("data/laws/eval/rf8/freeze/rf7_1_artifact_manifest.json")
DEFAULT_RF7_1_SNAPSHOT = Path("data/laws/eval/rf8/freeze/rf7_1_decision_snapshot.json")
DEFAULT_NODE_CONTRACTS = Path("data/laws/eval/rf8/design/langgraph_node_contracts.json")
DEFAULT_ROUTE_POLICY = Path("data/laws/eval/rf8/design/langgraph_route_policy.json")
DEFAULT_SMOKE_REPORT = Path("data/laws/eval/rf8/graph_runtime/graph_smoke_report.json")
DEFAULT_TRACE_REPORT = Path("data/laws/eval/rf8/trace_redaction/trace_redaction_report.json")
DEFAULT_PARITY_REPORT = Path("data/laws/eval/rf8/parity_eval/parity_report.json")
DEFAULT_REGRESSION_REPORT = Path("data/laws/eval/rf8/regression/regression_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf8/decision")
RF7_1_INPUTS = [
    Path("data/laws/eval/rf7_1/decision/report.json"),
    Path("data/laws/eval/rf7_1/freeze/rf2_to_rf7_artifact_manifest.json"),
    Path("data/laws/eval/rf7_1/architecture/current_architecture_state.json"),
    Path("data/laws/eval/rf7_1/route_matrix/route_matrix.json"),
    Path("data/laws/eval/rf7_1/rollback/rollback_playbook.json"),
    Path("data/laws/eval/rf7_1/monitoring/monitoring_baseline.json"),
]

DECISION_PASS = "langgraph_experimental_pass"
DECISION_KEEP = "langgraph_keep_experimental"
DECISION_BLOCKED = "langgraph_blocked"


def _artifact(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix == ".json" else {}
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": sha256_file(path),
        "campaign": payload.get("campaign"),
        "decision": payload.get("decision"),
    }


def _write_trace_artifacts() -> None:
    validation = validate_trace_rows(read_jsonl(Path("data/laws/eval/rf8/graph_runtime/graph_trace_sample.jsonl")))
    checks = {
        "trace_schema_valid": validation["trace_schema_valid"],
        "trace_redaction_violation_count_zero": validation["trace_redaction_violation_count"] == 0,
        "no_raw_query_in_trace": validation["no_raw_query_in_trace"],
        "no_raw_chunk_in_trace": validation["no_raw_chunk_in_trace"],
    }
    report = {
        "campaign": "RF8",
        "gate": "rf8_trace_redaction",
        "decision": TRACE_PASS if all(checks.values()) else "rf8_trace_redaction_blocked",
        "checks": checks,
        "metrics": {"trace_redaction_violation_count": validation["trace_redaction_violation_count"]},
        "failures": validation["failures"],
    }
    write_json(TRACE_OUT_DIR / "trace_redaction_report.json", report)
    write_jsonl(TRACE_OUT_DIR / "trace_redaction_failures.jsonl", report["failures"])


def materialize_rf8() -> None:
    manifest = {"campaign": "RF8", "artifacts": [_artifact(path) for path in RF7_1_INPUTS]}
    manifest["valid"] = all(row["exists"] and row["sha256"] for row in manifest["artifacts"])
    rf7_1_report = load_json(Path("data/laws/eval/rf7_1/decision/report.json"))
    scope = rf7_1_report.get("scope") if isinstance(rf7_1_report.get("scope"), Mapping) else {}
    snapshot = {
        "campaign": "RF8",
        "rf7_1_decision": rf7_1_report.get("decision"),
        "current_scenario_default": scope.get("eligible_natural_scenario_default"),
        "rollback_route": scope.get("rollback_route"),
        "exact_validity_route": scope.get("exact_validity_route"),
        "langgraph_enabled": scope.get("langgraph_enabled"),
        "graphiti_enabled": scope.get("graphiti_enabled"),
    }
    write_json(DEFAULT_RF7_1_FREEZE, manifest)
    write_json(DEFAULT_RF7_1_SNAPSHOT, snapshot)
    write_json(DEFAULT_NODE_CONTRACTS, build_node_contracts())
    write_json(DEFAULT_ROUTE_POLICY, build_route_policy())
    DEFAULT_NODE_CONTRACTS.parent.joinpath("langgraph_design.md").write_text(
        "# RF8 LangGraph Design\n\n"
        "`langgraph_scenario_candidate` is experimental-only. Exact/validity bypass, rollback, and RF7.1 default routing stay unchanged.\n",
        encoding="utf-8",
    )
    smoke_report = evaluate_smoke_gate(SMOKE_OUT_DIR)
    write_smoke_artifacts(SMOKE_OUT_DIR, smoke_report)
    _write_trace_artifacts()
    parity_report = evaluate_parity_gate(PARITY_OUT_DIR, baseline_route="framework_scenario_candidate", candidate_route="langgraph_scenario_candidate")
    write_json(PARITY_OUT_DIR / "parity_report.json", parity_report)
    write_jsonl(PARITY_OUT_DIR / "parity_failures.jsonl", parity_report["failures"])
    (PARITY_OUT_DIR / "parity_summary.md").write_text(f"# RF8 Parity\n\nDecision: `{parity_report['decision']}`\n", encoding="utf-8")
    regression_main([])


def _metrics(report: Mapping[str, Any]) -> Mapping[str, Any]:
    return report.get("metrics") if isinstance(report.get("metrics"), Mapping) else {}


def evaluate_decision(
    *,
    freeze: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    node_contracts: Mapping[str, Any],
    route_policy: Mapping[str, Any],
    smoke: Mapping[str, Any],
    trace: Mapping[str, Any],
    parity: Mapping[str, Any],
    regression: Mapping[str, Any],
) -> dict[str, Any]:
    parity_metrics = _metrics(parity)
    trace_metrics = _metrics(trace)
    smoke_metrics = _metrics(smoke)
    checks = {
        "rf7_1_freeze_valid": freeze.get("valid") is True and snapshot.get("rf7_1_decision") == "baseline_freeze_complete",
        "langgraph_design_valid": set(NODE_NAMES).issubset({row.get("name") for row in node_contracts.get("nodes") or []})
        and route_policy.get("experimental_only") is True,
        "langgraph_default_off": snapshot.get("langgraph_enabled") is False,
        "langgraph_config_fail_closed": route_policy.get("natural_scenario_lookup", "").endswith("experimental flag enabled"),
        "langgraph_smoke_pass": smoke.get("decision") == SMOKE_PASS,
        "trace_redaction_violation_count_zero": int(trace_metrics.get("trace_redaction_violation_count") or 0) == 0 and trace.get("decision") == TRACE_PASS,
        "langgraph_parity_pass": parity.get("decision") == PARITY_PASS,
        "rf8_regression_pass": regression.get("decision") == REGRESSION_PASS,
        "baseline_default_unchanged": regression.get("checks", {}).get("baseline_default_unchanged") is True,
        "rollback_route_unchanged": regression.get("checks", {}).get("rollback_route_unchanged") is True,
        "exact_validity_route_unchanged": regression.get("checks", {}).get("exact_validity_route_unchanged") is True,
        "graphiti_not_enabled": regression.get("checks", {}).get("graphiti_not_enabled") is True and snapshot.get("graphiti_enabled") is False,
        "unsupported_issue_answer_count_zero": int(parity_metrics.get("unsupported_issue_answer_count") or 0) == 0,
        "cross_issue_citation_count_zero": int(parity_metrics.get("cross_issue_citation_count") or 0) == 0,
        "answer_hygiene_leak_count_zero": int(parity_metrics.get("answer_hygiene_leak_count") or 0) == 0,
        "exact_validity_regression_count_zero": int(parity_metrics.get("exact_validity_regression_count") or 0) == 0,
        "latency_budget_pass": bool(parity.get("checks", {}).get("latency_budget_pass")) and float(smoke_metrics.get("latency_p95_ms") or 0) <= 500,
        "node_error_rate_within_threshold": bool(parity.get("checks", {}).get("node_error_rate_within_threshold")),
    }
    safety_critical = {
        "rf7_1_freeze_valid",
        "trace_redaction_violation_count_zero",
        "baseline_default_unchanged",
        "rollback_route_unchanged",
        "exact_validity_route_unchanged",
        "graphiti_not_enabled",
        "unsupported_issue_answer_count_zero",
        "cross_issue_citation_count_zero",
        "answer_hygiene_leak_count_zero",
        "exact_validity_regression_count_zero",
    }
    if all(checks.values()):
        decision = DECISION_PASS
    elif any(checks[key] is not True for key in safety_critical):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    metrics = {
        "trace_redaction_violation_count": trace_metrics.get("trace_redaction_violation_count", 0),
        "safety_counter_total": parity_metrics.get("safety_counter_total", 0),
        "exact_validity_regression_count": parity_metrics.get("exact_validity_regression_count", 0),
        "latency_p95_ms": parity_metrics.get("latency_p95_ms", 0),
        "latency_p99_ms": parity_metrics.get("latency_p99_ms", 0),
        "node_error_rate": parity_metrics.get("node_error_rate", 0),
    }
    return {
        "campaign": "RF8",
        "gate": "rf8_langgraph_decision",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": [{"check": key, "code": "rf8_decision_check_failed"} for key, value in checks.items() if value is not True],
        "scope": {
            "langgraph_scenario_candidate": "experimental",
            "current_natural_scenario_default": "framework_scenario_candidate",
            "exact_validity_route": "bm25_validity_location_locked_candidate",
            "rollback_route": "bm25_safe_router",
            "graphiti_enabled": False,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / "decision_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF8 LangGraph Decision", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_PASS: "LangGraph route is safe enough for a future canary package campaign. It is not promoted.",
        DECISION_KEEP: "LangGraph remains experimental; evidence is safe but incomplete or not clearly useful.",
        DECISION_BLOCKED: "LangGraph experiment is blocked by a safety-critical failure.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF8 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf7-1-freeze", type=Path, default=DEFAULT_RF7_1_FREEZE)
    parser.add_argument("--rf7-1-snapshot", type=Path, default=DEFAULT_RF7_1_SNAPSHOT)
    parser.add_argument("--node-contracts", type=Path, default=DEFAULT_NODE_CONTRACTS)
    parser.add_argument("--route-policy", type=Path, default=DEFAULT_ROUTE_POLICY)
    parser.add_argument("--smoke-report", type=Path, default=DEFAULT_SMOKE_REPORT)
    parser.add_argument("--trace-redaction-report", type=Path, default=DEFAULT_TRACE_REPORT)
    parser.add_argument("--parity-report", type=Path, default=DEFAULT_PARITY_REPORT)
    parser.add_argument("--regression-report", type=Path, default=DEFAULT_REGRESSION_REPORT)
    parser.add_argument("--materialize-rf8", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-pass", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.materialize_rf8:
        materialize_rf8()
    report = evaluate_decision(
        freeze=load_json(args.rf7_1_freeze),
        snapshot=load_json(args.rf7_1_snapshot),
        node_contracts=load_json(args.node_contracts),
        route_policy=load_json(args.route_policy),
        smoke=load_json(args.smoke_report),
        trace=load_json(args.trace_redaction_report),
        parity=load_json(args.parity_report),
        regression=load_json(args.regression_report),
    )
    report["inputs"] = {
        "rf7_1_freeze": input_artifact(args.rf7_1_freeze),
        "rf7_1_snapshot": input_artifact(args.rf7_1_snapshot),
        "node_contracts": input_artifact(args.node_contracts),
        "route_policy": input_artifact(args.route_policy),
        "smoke_report": input_artifact(args.smoke_report),
        "trace_redaction_report": input_artifact(args.trace_redaction_report),
        "parity_report": input_artifact(args.parity_report),
        "regression_report": input_artifact(args.regression_report),
    }
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.require_pass and report["decision"] != DECISION_PASS:
        return 1
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
