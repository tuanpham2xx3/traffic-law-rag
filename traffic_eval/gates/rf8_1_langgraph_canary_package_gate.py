"""RF8.1 LangGraph controlled-canary package gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import input_artifact
from traffic_rag.runtime import langgraph_canary_package as package
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_BASE_DIR = Path("data/laws/eval/rf8_1")
DEFAULT_OUT_DIR = DEFAULT_BASE_DIR / "decision"

DECISION_READY = package.DECISION_READY
DECISION_KEEP = package.DECISION_KEEP
DECISION_BLOCKED = package.DECISION_BLOCKED


def _rows(payload: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    rows = payload.get(key)
    return [row for row in rows if isinstance(row, Mapping)] if isinstance(rows, list) else []


def _manifest_valid(manifest: Mapping[str, Any]) -> bool:
    rows = _rows(manifest, "artifacts")
    return (
        manifest.get("campaign") == package.CAMPAIGN
        and manifest.get("source_campaign") == "RF8"
        and manifest.get("valid") is True
        and bool(rows)
        and all(row.get("exists") is True and bool(row.get("sha256")) for row in rows)
    )


def _approval_checks(approval: Mapping[str, Any]) -> dict[str, bool]:
    scope = set(approval.get("approval_scope") or [])
    non_approval = set(approval.get("explicit_non_approval") or [])
    constraints = set(approval.get("constraints") or [])
    return {
        "campaign": approval.get("campaign") == package.CAMPAIGN,
        "candidate_route": approval.get("candidate_route") == package.LANGGRAPH_SCENARIO_CANDIDATE,
        "decision_requested": approval.get("decision_requested") == DECISION_READY,
        "approval_scope_is_package_only": {
            "langgraph_canary_package_preparation",
            "observability",
            "trace_redaction",
            "kill_switch",
            "rollback_rehearsal",
        }.issubset(scope),
        "controlled_canary_start_excluded": "controlled_canary_start" in non_approval,
        "default_promotion_excluded": "production_default_promotion" in non_approval,
        "framework_replacement_excluded": "replacing_framework_scenario_candidate_default" in non_approval,
        "graphiti_enablement_excluded": "graphiti_enablement" in non_approval,
        "required_constraints_present": {
            "exact_citation_must_bypass_langgraph",
            "validity_query_must_bypass_langgraph_unless_safe_scenario_validity",
            "ambiguous_citation_must_fail_closed",
            "bm25_safe_router_must_remain_rollback",
            "framework_scenario_candidate_must_remain_current_default",
        }.issubset(constraints),
    }


def _config_checks(config: Mapping[str, Any], fingerprint: Mapping[str, Any]) -> dict[str, bool]:
    staging = {**dict(config), "enabled": True, "percent": 5, "mode": "staging"}
    killed = {**staging, "kill_switch": True}
    invalid_percent = {**staging, "percent": 10}
    return {
        "langgraph_canary_default_off": config.get("enabled") is False and int(config.get("percent") or 0) == 0,
        "langgraph_canary_config_fail_closed": package.config_is_usable(config) is False
        and package.config_is_usable(invalid_percent) is False,
        "kill_switch_disables_langgraph": package.config_is_usable(killed) is False,
        "config_fingerprint_valid": bool(config.get("config_fingerprint"))
        and fingerprint.get("config_fingerprint") == config.get("config_fingerprint"),
        "canary_route_valid": config.get("route") == package.LANGGRAPH_SCENARIO_CANDIDATE,
        "max_percent_limited": float(config.get("max_percent") or 0) <= 5.0,
    }


def _route_checks(policy: Mapping[str, Any]) -> dict[str, bool]:
    valid_staging = {**package.canary_config(), "enabled": True, "percent": 5, "mode": "staging"}
    valid_staging["config_fingerprint"] = package.fingerprint_payload(valid_staging)
    exact = package.route_query(package.QUERY_TYPE_EXACT, assigned=True, config_valid=True, kill_switch_active=False)
    validity = package.route_query(package.QUERY_TYPE_VALIDITY, assigned=True, config_valid=True, kill_switch_active=False)
    ambiguous = package.route_query(package.QUERY_TYPE_AMBIGUOUS, assigned=True, config_valid=True, kill_switch_active=False)
    low_confidence = package.route_query(package.QUERY_TYPE_LOW_CONFIDENCE, assigned=True, config_valid=True, kill_switch_active=False)
    killed = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=True, config_valid=True, kill_switch_active=True)
    invalid = package.route_query(package.QUERY_TYPE_SCENARIO, assigned=True, config_valid=False, kill_switch_active=False)
    return {
        "route_policy_valid": policy.get("campaign") == package.CAMPAIGN
        and policy.get("canary_only") is True
        and policy.get("live_canary_started") is False,
        "exact_citation_bypass_pass": exact["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "validity_route_preserved": validity["served_route"] == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "ambiguous_citation_bypass_pass": ambiguous["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "low_confidence_fallback_pass": low_confidence["served_route"] == RETRIEVER_BM25_SAFE_ROUTER,
        "kill_switch_routes_to_framework": killed["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "invalid_config_routes_to_framework": invalid["served_route"] == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    }


def _schema_checks(
    observation: Mapping[str, Any],
    router: Mapping[str, Any],
    node: Mapping[str, Any],
    redaction: Mapping[str, Any],
) -> dict[str, bool]:
    checks = redaction.get("checks") if isinstance(redaction.get("checks"), Mapping) else {}
    metrics = redaction.get("metrics") if isinstance(redaction.get("metrics"), Mapping) else {}
    return {
        "observation_schema_valid": observation.get("schema") == "langgraph_observation_schema_v1"
        and checks.get("observation_schema_valid") is True,
        "router_access_schema_valid": router.get("schema") == "langgraph_router_access_schema_v1"
        and checks.get("router_access_schema_valid") is True,
        "node_trace_schema_valid": node.get("schema") == "langgraph_node_trace_schema_v1"
        and checks.get("node_trace_schema_valid") is True,
        "trace_redaction_violation_count_zero": int(metrics.get("trace_redaction_violation_count") or 0) == 0
        and checks.get("trace_redaction_violation_count_zero") is True,
        "no_raw_query_in_trace": checks.get("no_raw_query_in_trace") is True,
        "no_raw_chunk_text_in_trace": checks.get("no_raw_chunk_text_in_trace") is True,
    }


def _rollback_checks(rollback: Mapping[str, Any]) -> dict[str, bool]:
    checks = rollback.get("checks") if isinstance(rollback.get("checks"), Mapping) else {}
    return {
        "rollback_rehearsal_pass": checks.get("rollback_rehearsal_pass") is True,
        "post_langgraph_disable_route": checks.get("post_langgraph_disable_route_is_framework") is True,
        "safe_router_rollback_probe_pass": checks.get("safe_router_rollback_probe_pass") is True,
        "exact_validity_route_preserved": checks.get("exact_validity_route_preserved") is True,
    }


def _failure_rows(checks: Mapping[str, bool]) -> list[dict[str, str]]:
    return [{"check": key, "code": "rf8_1_canary_package_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_canary_package(
    *,
    manifest: Mapping[str, Any],
    snapshot: Mapping[str, Any],
    approval: Mapping[str, Any],
    config: Mapping[str, Any],
    fingerprint: Mapping[str, Any],
    policy: Mapping[str, Any],
    observation_schema: Mapping[str, Any],
    router_schema: Mapping[str, Any],
    node_schema: Mapping[str, Any],
    redaction: Mapping[str, Any],
    rollback: Mapping[str, Any],
) -> dict[str, Any]:
    checks = {
        "rf8_freeze_valid": _manifest_valid(manifest),
        "rf8_decision_is_langgraph_experimental_pass": snapshot.get("rf8_decision") == "langgraph_experimental_pass",
        "owner_approval_valid": all(_approval_checks(approval).values()),
        **_approval_checks(approval),
        **_config_checks(config, fingerprint),
        **_route_checks(policy),
        **_schema_checks(observation_schema, router_schema, node_schema, redaction),
        **_rollback_checks(rollback),
        "baseline_default_unchanged": snapshot.get("current_natural_scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and config.get("baseline_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and policy.get("baseline_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_unchanged": snapshot.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and config.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and policy.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_unchanged": snapshot.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and policy.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "graphiti_not_enabled": snapshot.get("graphiti_enabled") is False
        and config.get("graphiti_enabled") is False
        and policy.get("graphiti_enabled") is False,
        "langgraph_not_promoted": snapshot.get("langgraph_promoted") is False,
        "live_canary_not_started": snapshot.get("live_canary_started") is False,
    }
    safety_critical = {
        "rf8_decision_is_langgraph_experimental_pass",
        "owner_approval_valid",
        "approval_scope_is_package_only",
        "langgraph_canary_default_off",
        "kill_switch_disables_langgraph",
        "exact_citation_bypass_pass",
        "validity_route_preserved",
        "trace_redaction_violation_count_zero",
        "rollback_rehearsal_pass",
        "post_langgraph_disable_route",
        "safe_router_rollback_probe_pass",
        "baseline_default_unchanged",
        "rollback_route_unchanged",
        "exact_validity_route_unchanged",
        "graphiti_not_enabled",
        "langgraph_not_promoted",
        "live_canary_not_started",
    }
    if all(checks.values()):
        decision = DECISION_READY
    elif any(checks.get(key) is not True for key in safety_critical):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    metrics = {
        "artifact_count": len(_rows(manifest, "artifacts")),
        "trace_redaction_violation_count": int((redaction.get("metrics") or {}).get("trace_redaction_violation_count") or 0),
        "rollback_event_count": len(_rows(rollback, "events")),
        "max_canary_percent": config.get("max_percent", 0),
    }
    return {
        "campaign": package.CAMPAIGN,
        "gate": "rf8_1_langgraph_canary_package",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "failures": _failure_rows(checks),
        "scope": {
            "langgraph_scenario_candidate": "controlled_canary_package_only",
            "current_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "graphiti_enabled": False,
            "live_canary_started": False,
            "default_promotion": False,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    package.write_json(out_dir / "report.json", report)
    package.write_json(out_dir / "decision_report.json", report)
    package.write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF8.1 LangGraph Canary Package", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_READY: "RF8.1 prepared the LangGraph controlled-canary package without starting canary traffic or changing defaults.",
        DECISION_KEEP: "RF8.1 keeps LangGraph experimental because non-critical package evidence is incomplete.",
        DECISION_BLOCKED: "RF8.1 is blocked by a safety-critical canary-package invariant.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF8.1 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=DEFAULT_BASE_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf8_artifact_manifest.json")
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf8_decision_snapshot.json")
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_BASE_DIR / "owner_approval" / "langgraph_canary_owner_approval.json")
    parser.add_argument("--canary-config", type=Path, default=DEFAULT_BASE_DIR / "canary_config" / "langgraph_canary_config.json")
    parser.add_argument("--config-fingerprint", type=Path, default=DEFAULT_BASE_DIR / "canary_config" / "config_fingerprint.json")
    parser.add_argument("--route-policy", type=Path, default=DEFAULT_BASE_DIR / "route_policy" / "langgraph_canary_route_policy.json")
    parser.add_argument("--observation-schema", type=Path, default=DEFAULT_BASE_DIR / "observability" / "langgraph_observation_schema.json")
    parser.add_argument("--router-schema", type=Path, default=DEFAULT_BASE_DIR / "observability" / "langgraph_router_access_schema.json")
    parser.add_argument("--node-schema", type=Path, default=DEFAULT_BASE_DIR / "observability" / "langgraph_node_trace_schema.json")
    parser.add_argument("--trace-redaction-report", type=Path, default=DEFAULT_BASE_DIR / "observability" / "langgraph_trace_redaction_report.json")
    parser.add_argument("--rollback-report", type=Path, default=DEFAULT_BASE_DIR / "rollback" / "rollback_rehearsal_report.json")
    parser.add_argument("--materialize-package", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-ready", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.materialize_package:
        package.materialize_rf8_1(args.base_dir)
    report = evaluate_canary_package(
        manifest=package.load_json(args.manifest),
        snapshot=package.load_json(args.snapshot),
        approval=package.load_json(args.owner_approval),
        config=package.load_json(args.canary_config),
        fingerprint=package.load_json(args.config_fingerprint),
        policy=package.load_json(args.route_policy),
        observation_schema=package.load_json(args.observation_schema),
        router_schema=package.load_json(args.router_schema),
        node_schema=package.load_json(args.node_schema),
        redaction=package.load_json(args.trace_redaction_report),
        rollback=package.load_json(args.rollback_report),
    )
    inputs = [
        args.manifest,
        args.snapshot,
        args.owner_approval,
        args.canary_config,
        args.config_fingerprint,
        args.route_policy,
        args.observation_schema,
        args.router_schema,
        args.node_schema,
        args.trace_redaction_report,
        args.rollback_report,
    ]
    report["inputs"] = {path.stem: input_artifact(path) for path in inputs}
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.require_ready and report["decision"] != DECISION_READY:
        return 1
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
