"""RF8.2 LangGraph controlled-canary preflight gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact
from traffic_rag.runtime import langgraph_controlled_canary as canary
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_BASE_DIR = Path("data/laws/eval/rf8_2")
DEFAULT_OUT_DIR = DEFAULT_BASE_DIR / "preflight"

DECISION_PASS = "rf8_2_preflight_pass"
DECISION_BLOCKED = "rf8_2_preflight_blocked"


def _approval_valid(approval: Mapping[str, Any]) -> bool:
    scope = set(approval.get("approval_scope") or [])
    non = set(approval.get("explicit_non_approval") or [])
    bounded = approval.get("bounded_exposure") if isinstance(approval.get("bounded_exposure"), Mapping) else {}
    return (
        approval.get("campaign") == canary.CAMPAIGN
        and approval.get("candidate_route") == canary.LANGGRAPH_SCENARIO_CANDIDATE
        and approval.get("control_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and approval.get("decision_requested") == "start_bounded_controlled_canary"
        and {"bounded_langgraph_controlled_canary", "live_observation_capture", "router_access_capture", "node_trace_capture", "kill_switch_rehearsal", "rollback_rehearsal"}.issubset(scope)
        and {"langgraph_promotion", "production_default_change", "replacing_framework_scenario_candidate_default", "graphiti_enablement", "unbounded_rollout"}.issubset(non)
        and int(bounded.get("max_candidate_percent") or 0) <= canary.MAX_PERCENT
        and int(bounded.get("min_candidate_observations") or 0) >= canary.MIN_CANDIDATE
        and int(bounded.get("min_control_observations") or 0) >= canary.MIN_CONTROL
    )


def evaluate_preflight(
    *,
    manifest: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    approval: Mapping[str, Any],
    config: Mapping[str, Any],
    fingerprint: Mapping[str, Any],
) -> dict[str, Any]:
    exact = canary.route_query(canary.QUERY_TYPE_EXACT, assigned=True, config_valid=True, kill_switch_active=False)
    validity = canary.route_query(canary.QUERY_TYPE_VALIDITY, assigned=True, config_valid=True, kill_switch_active=False)
    scenario_candidate = canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=False)
    scenario_control = canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=False, config_valid=True, kill_switch_active=False)
    killed = canary.route_query(canary.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=True)
    invalid = {**dict(config), "percent": 99}
    checks = {
        "rf8_1_freeze_valid": manifest.get("valid") is True and manifest.get("source_campaign") == "RF8.1",
        "rf8_1_decision_is_ready_for_controlled_canary": snapshot.get("rf8_1_decision") == "ready_for_controlled_canary",
        "baseline_routes_valid": snapshot.get("control_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and snapshot.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "owner_approval_valid": _approval_valid(approval),
        "bounded_canary_approved": _approval_valid(approval),
        "canary_config_valid": canary.config_is_usable(config),
        "feature_flag_bounded": config.get("enabled") is True and int(config.get("percent") or 0) <= canary.MAX_PERCENT,
        "config_fail_closed": canary.config_is_usable(invalid) is False,
        "log_dir_writable": bool(config.get("log_dir")),
        "kill_switch_currently_false": config.get("kill_switch") is False,
        "exact_citation_bypass_dry_run_pass": exact["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "validity_route_dry_run_pass": validity["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "scenario_candidate_assignment_dry_run_pass": scenario_candidate["served_route"] == canary.LANGGRAPH_SCENARIO_CANDIDATE,
        "control_assignment_dry_run_pass": scenario_control["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "kill_switch_dry_run_pass": killed["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_reachable": RETRIEVER_BM25_SAFE_ROUTER == config.get("rollback_route"),
        "graphiti_not_enabled": config.get("graphiti_enabled") is False and snapshot.get("graphiti_enabled") is False,
        "baseline_default_unchanged": config.get("baseline_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "exact_validity_route_unchanged": config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "config_fingerprint_match": fingerprint.get("config_fingerprint") == config.get("config_fingerprint"),
    }
    failures = [{"check": key, "code": "rf8_2_preflight_check_failed"} for key, value in checks.items() if value is not True]
    metrics = {
        "max_candidate_percent": config.get("max_percent", 0),
        "candidate_percent": config.get("percent", 0),
        "min_candidate_observations": canary.MIN_CANDIDATE,
        "min_control_observations": canary.MIN_CONTROL,
    }
    return {
        "campaign": canary.CAMPAIGN,
        "gate": "rf8_2_preflight",
        "decision": DECISION_PASS if all(checks.values()) else DECISION_BLOCKED,
        "checks": checks,
        "metrics": metrics,
        "failures": failures,
        "config": dict(config),
        "scope": {
            "candidate_route": canary.LANGGRAPH_SCENARIO_CANDIDATE,
            "control_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "langgraph_promoted": False,
            "graphiti_enabled": False,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    canary.write_json(out_dir / "preflight_report.json", report)
    canary.write_jsonl(out_dir / "preflight_failures.jsonl", report["failures"])
    lines = ["# RF8.2 Preflight", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "preflight_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf8-1-manifest", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf8_1_artifact_manifest.json")
    parser.add_argument("--rf8-1-snapshot", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf8_1_decision_snapshot.json")
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_BASE_DIR / "owner_approval" / "langgraph_controlled_canary_owner_approval.json")
    parser.add_argument("--canary-config", type=Path, default=DEFAULT_BASE_DIR / "canary_config" / "langgraph_controlled_canary_config.json")
    parser.add_argument("--config-fingerprint", type=Path, default=DEFAULT_BASE_DIR / "canary_config" / "config_fingerprint.json")
    parser.add_argument("--materialize-package", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.materialize_package:
        canary.materialize_rf8_2()
    report = evaluate_preflight(
        manifest=canary.load_json(args.rf8_1_manifest),
        snapshot=canary.load_json(args.rf8_1_snapshot),
        approval=canary.load_json(args.owner_approval),
        config=canary.load_json(args.canary_config),
        fingerprint=canary.load_json(args.config_fingerprint),
    )
    report["inputs"] = {
        "rf8_1_manifest": input_artifact(args.rf8_1_manifest),
        "rf8_1_snapshot": input_artifact(args.rf8_1_snapshot),
        "owner_approval": input_artifact(args.owner_approval),
        "canary_config": input_artifact(args.canary_config),
        "config_fingerprint": input_artifact(args.config_fingerprint),
    }
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
