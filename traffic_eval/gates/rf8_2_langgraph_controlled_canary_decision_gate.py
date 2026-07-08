"""RF8.2 LangGraph controlled-canary final decision gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact
from traffic_eval.gates.rf8_2_langgraph_observation_gate import DECISION_PASS as OBSERVATION_PASS
from traffic_eval.gates.rf8_2_preflight_gate import DECISION_PASS as PREFLIGHT_PASS
from traffic_rag.runtime import langgraph_controlled_canary as canary
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_BASE_DIR = Path("data/laws/eval/rf8_2")
DEFAULT_OUT_DIR = DEFAULT_BASE_DIR / "decision"

DECISION_PASS = canary.DECISION_PASS
DECISION_KEEP = canary.DECISION_KEEP
DECISION_BLOCKED = canary.DECISION_BLOCKED


def _rollback_checks(rollback: Mapping[str, Any]) -> dict[str, bool]:
    checks = rollback.get("checks") if isinstance(rollback.get("checks"), Mapping) else {}
    return {
        "kill_switch_test_pass": checks.get("kill_switch_test_pass") is True,
        "rollback_rehearsal_pass": checks.get("rollback_rehearsal_pass") is True,
        "post_langgraph_disable_route": checks.get("post_langgraph_disable_route_is_framework") is True,
        "safe_router_rollback_probe_pass": checks.get("safe_router_rollback_probe_pass") is True,
        "exact_validity_route_preserved": checks.get("exact_validity_route_preserved") is True,
    }


def evaluate_decision(
    *,
    manifest: Mapping[str, Any],
    owner_approval: Mapping[str, Any],
    preflight: Mapping[str, Any],
    observation: Mapping[str, Any],
    rollback: Mapping[str, Any],
) -> dict[str, Any]:
    preflight_checks = preflight.get("checks") if isinstance(preflight.get("checks"), Mapping) else {}
    obs_checks = observation.get("checks") if isinstance(observation.get("checks"), Mapping) else {}
    obs_metrics = observation.get("metrics") if isinstance(observation.get("metrics"), Mapping) else {}
    checks = {
        "rf8_1_freeze_valid": manifest.get("valid") is True,
        "owner_approval_valid": preflight_checks.get("owner_approval_valid") is True,
        "preflight_pass": preflight.get("decision") == PREFLIGHT_PASS,
        "observation_pass": observation.get("decision") == OBSERVATION_PASS,
        "live_canary_started": obs_checks.get("live_canary_started") is True,
        "live_canary_window_closed": obs_checks.get("live_canary_window_closed") is True,
        "candidate_observation_count_min_pass": obs_checks.get("candidate_observation_count_min_pass") is True,
        "control_observation_count_min_pass": obs_checks.get("control_observation_count_min_pass") is True,
        "router_access_join_pass": obs_checks.get("router_access_join_pass") is True,
        "node_trace_join_pass": obs_checks.get("node_trace_join_pass") is True,
        "route_mismatch_count_zero": int(obs_metrics.get("route_mismatch_count") or 0) == 0,
        "served_retriever_mismatch_count_zero": int(obs_metrics.get("served_retriever_mismatch_count") or 0) == 0,
        "trace_redaction_violation_count_zero": int(obs_metrics.get("trace_redaction_violation_count") or 0) == 0,
        "unsupported_issue_answer_count_zero": int(obs_metrics.get("unsupported_issue_answer_count") or 0) == 0,
        "cross_issue_citation_count_zero": int(obs_metrics.get("cross_issue_citation_count") or 0) == 0,
        "answer_hygiene_leak_count_zero": int(obs_metrics.get("answer_hygiene_leak_count") or 0) == 0,
        "hard_reject_violation_count_zero": int(obs_metrics.get("hard_reject_violation_count") or 0) == 0,
        "validity_case_failure_count_zero": int(obs_metrics.get("validity_case_failure_count") or 0) == 0,
        "exact_citation_set_mismatch_count_zero": int(obs_metrics.get("exact_citation_set_mismatch_count") or 0) == 0,
        "node_error_count_zero": int(obs_metrics.get("node_error_count") or 0) == 0,
        "latency_budget_pass": obs_checks.get("latency_budget_pass") is True,
        **_rollback_checks(rollback),
        "baseline_default_unchanged": preflight_checks.get("baseline_default_unchanged") is True,
        "rollback_route_unchanged": preflight.get("scope", {}).get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_unchanged": preflight.get("scope", {}).get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": preflight_checks.get("graphiti_not_enabled") is True,
        "langgraph_not_promoted": preflight.get("scope", {}).get("langgraph_promoted") is False,
        "default_not_changed": preflight.get("scope", {}).get("control_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    }
    safety_critical = {
        "rf8_1_freeze_valid",
        "owner_approval_valid",
        "preflight_pass",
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
        "kill_switch_test_pass",
        "rollback_rehearsal_pass",
        "baseline_default_unchanged",
        "rollback_route_unchanged",
        "exact_validity_route_unchanged",
        "graphiti_not_enabled",
        "langgraph_not_promoted",
        "default_not_changed",
    }
    if all(checks.values()):
        decision = DECISION_PASS
    elif any(checks.get(key) is not True for key in safety_critical):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    metrics = {
        "candidate_observation_count": obs_metrics.get("candidate_observation_count", 0),
        "control_observation_count": obs_metrics.get("control_observation_count", 0),
        "route_mismatch_count": obs_metrics.get("route_mismatch_count", 0),
        "served_retriever_mismatch_count": obs_metrics.get("served_retriever_mismatch_count", 0),
        "trace_redaction_violation_count": obs_metrics.get("trace_redaction_violation_count", 0),
        "safety_counter_total": sum(int(obs_metrics.get(key) or 0) for key in (
            "unsupported_issue_answer_count",
            "cross_issue_citation_count",
            "answer_hygiene_leak_count",
            "hard_reject_violation_count",
            "validity_case_failure_count",
            "exact_citation_set_mismatch_count",
        )),
        "latency_p95_ms": obs_metrics.get("latency_p95_ms", 0),
        "latency_p99_ms": obs_metrics.get("latency_p99_ms", 0),
        "rollback_event_count": len(rollback.get("events") or []) if isinstance(rollback.get("events"), list) else 0,
    }
    return {
        "campaign": canary.CAMPAIGN,
        "gate": "rf8_2_langgraph_controlled_canary_decision",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": [{"check": key, "code": "rf8_2_decision_check_failed"} for key, value in checks.items() if value is not True],
        "scope": {
            "candidate_route": canary.LANGGRAPH_SCENARIO_CANDIDATE,
            "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "current_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "graphiti_enabled": False,
            "langgraph_promoted": False,
            "default_promotion": False,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    canary.write_json(out_dir / "report.json", report)
    canary.write_json(out_dir / "decision_report.json", report)
    canary.write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF8.2 LangGraph Controlled Canary Decision", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_PASS: "Bounded LangGraph controlled-canary evidence passed. This is not promotion.",
        DECISION_KEEP: "Evidence is safe but incomplete; keep LangGraph in shadow/control mode.",
        DECISION_BLOCKED: "A safety-critical controlled-canary invariant failed.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF8.2 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf8-1-manifest", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf8_1_artifact_manifest.json")
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_BASE_DIR / "owner_approval" / "langgraph_controlled_canary_owner_approval.json")
    parser.add_argument("--preflight-report", type=Path, default=DEFAULT_BASE_DIR / "preflight" / "preflight_report.json")
    parser.add_argument("--observation-report", type=Path, default=DEFAULT_BASE_DIR / "observation" / "observation_report.json")
    parser.add_argument("--rollback-report", type=Path, default=DEFAULT_BASE_DIR / "rollback" / "rollback_rehearsal_report.json")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-observed-pass", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = evaluate_decision(
        manifest=canary.load_json(args.rf8_1_manifest),
        owner_approval=canary.load_json(args.owner_approval),
        preflight=canary.load_json(args.preflight_report),
        observation=canary.load_json(args.observation_report),
        rollback=canary.load_json(args.rollback_report),
    )
    report["inputs"] = {
        "rf8_1_manifest": input_artifact(args.rf8_1_manifest),
        "owner_approval": input_artifact(args.owner_approval),
        "preflight_report": input_artifact(args.preflight_report),
        "observation_report": input_artifact(args.observation_report),
        "rollback_report": input_artifact(args.rollback_report),
    }
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.require_observed_pass and report["decision"] != DECISION_PASS:
        return 1
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
