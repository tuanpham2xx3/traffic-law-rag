"""RF6 explicit default-promotion decision gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import (
    DECISION_PASS as PREFLIGHT_PASS,
    input_artifact,
    load_json,
    rf5_freeze_valid,
    write_json,
    write_jsonl,
)
from traffic_eval.gates.rf6_post_promotion_smoke_gate import DECISION_PASS as SMOKE_PASS
from traffic_rag.runtime.framework_default_promotion import (
    CAMPAIGN,
    post_promotion_state,
    scan_artifacts,
    validate_owner_approval,
    validate_rollback_report,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_RF5_FREEZE = Path("data/laws/eval/rf6/freeze/rf5_artifact_manifest.json")
DEFAULT_RF5_DECISION = Path("data/laws/eval/rf6/freeze/rf5_decision_snapshot.json")
DEFAULT_OWNER_APPROVAL = Path("data/laws/eval/rf6/owner_approval/rf6_default_promotion_owner_approval.json")
DEFAULT_PREFLIGHT_REPORT = Path("data/laws/eval/rf6/preflight/preflight_report.json")
DEFAULT_PRE_CONFIG = Path("data/laws/eval/rf6/promotion_config/pre_promotion_config_snapshot.json")
DEFAULT_PROMOTION_DIFF = Path("data/laws/eval/rf6/promotion_config/promotion_config_diff.json")
DEFAULT_POST_CONFIG = Path("data/laws/eval/rf6/promotion_config/post_promotion_config_snapshot.json")
DEFAULT_PROMOTION_ACTION = Path("data/laws/eval/rf6/promotion_action/promotion_action_report.json")
DEFAULT_POST_SMOKE_REPORT = Path("data/laws/eval/rf6/post_promotion/post_promotion_smoke_report.json")
DEFAULT_ROLLBACK_REPORT = Path("data/laws/eval/rf6/rollback/rollback_rehearsal_report.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf6/decision")

DECISION_PROMOTED = "default_promoted"
DECISION_ABORTED = "default_promotion_aborted"
DECISION_BLOCKED = "default_promotion_blocked"
DECISION_ROLLBACK = "rollback_executed"

SAFETY_CRITICAL_CHECKS = {
    "rf5_freeze_valid",
    "rf5_decision_is_default_promotion_ready",
    "rf6_owner_approval_valid",
    "promotion_diff_valid",
    "forbidden_config_change_count_zero",
    "promotion_action_applied",
    "post_promotion_config_valid",
    "scenario_default_after_framework",
    "rollback_route_after_safe",
    "exact_validity_route_after_preserved",
    "post_promotion_smoke_pass",
    "redaction_scan_pass",
    "safety_counter_total_zero",
    "rollback_rehearsal_pass",
    "langgraph_disabled",
    "graphiti_disabled",
}


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [{"check": key, "metric_value": metrics.get(key), "code": "rf6_decision_check_failed"} for key, value in sorted(checks.items()) if value is not True]


def evaluate_decision(
    *,
    rf5_freeze: Mapping[str, Any],
    rf5_decision: Mapping[str, Any],
    owner_approval: Mapping[str, Any],
    preflight_report: Mapping[str, Any],
    promotion_diff: Mapping[str, Any],
    post_config: Mapping[str, Any],
    promotion_action: Mapping[str, Any],
    post_smoke_report: Mapping[str, Any],
    rollback_report: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    owner = validate_owner_approval(owner_approval)
    rollback = validate_rollback_report(rollback_report)
    state = post_promotion_state()
    smoke_metrics = post_smoke_report.get("metrics") if isinstance(post_smoke_report.get("metrics"), Mapping) else {}
    checks = {
        "rf5_freeze_valid": rf5_freeze_valid(rf5_freeze),
        "rf5_decision_is_default_promotion_ready": rf5_decision.get("decision") == "default_promotion_ready" or rf5_decision.get("rf5_decision") == "default_promotion_ready",
        "rf6_owner_approval_valid": owner.get("valid") is True,
        "rf6_preflight_pass": preflight_report.get("decision") == PREFLIGHT_PASS,
        "promotion_diff_valid": promotion_diff.get("promotion_diff_valid") is True,
        "forbidden_config_change_count_zero": int(promotion_diff.get("forbidden_config_change_count") or 0) == 0,
        "promotion_action_applied": promotion_action.get("status") == "applied" and promotion_action.get("action") == "explicit_default_promotion",
        "post_promotion_config_valid": post_config.get("config_fingerprint") == state.fingerprint,
        "scenario_default_after_framework": promotion_action.get("eligible_scenario_default_after") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and post_config.get("eligible_scenario_default_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_after_safe": promotion_action.get("rollback_route_after") == RETRIEVER_BM25_SAFE_ROUTER and post_config.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_after_preserved": promotion_action.get("exact_validity_route_after") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and post_config.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "post_promotion_smoke_pass": post_smoke_report.get("decision") == SMOKE_PASS,
        "route_mismatch_count_zero": int(smoke_metrics.get("route_mismatch_count") or 0) == 0,
        "redaction_scan_pass": redaction_scan.get("passed") is True and int(smoke_metrics.get("redaction_scan_violation_count") or 0) == 0,
        "safety_counter_total_zero": int(smoke_metrics.get("safety_counter_total") or 0) == 0,
        "latency_budget_pass": bool((post_smoke_report.get("checks") or {}).get("latency_budget_pass")),
        "rollback_rehearsal_pass": rollback.get("valid") is True,
        "langgraph_disabled": promotion_action.get("langgraph_enabled") is False and post_config.get("langgraph_enabled") is False,
        "graphiti_disabled": promotion_action.get("graphiti_enabled") is False and post_config.get("graphiti_enabled") is False,
    }
    metrics = {
        "route_mismatch_count": smoke_metrics.get("route_mismatch_count", 0),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "safety_counter_total": smoke_metrics.get("safety_counter_total", 0),
        "latency_p95_ms": smoke_metrics.get("latency_p95_ms", 0),
        "latency_p99_ms": smoke_metrics.get("latency_p99_ms", 0),
        "rollback_event_count": rollback.get("event_count", 0),
    }
    if all(checks.values()):
        decision = DECISION_PROMOTED
    elif promotion_action.get("status") == "applied" and post_smoke_report.get("decision") != SMOKE_PASS and rollback.get("valid") is True:
        decision = DECISION_ROLLBACK
    elif preflight_report.get("decision") != PREFLIGHT_PASS and not any(checks.get(key) is not True for key in SAFETY_CRITICAL_CHECKS - {"rf6_preflight_pass"}):
        decision = DECISION_ABORTED
    else:
        decision = DECISION_BLOCKED
    return {
        "campaign": CAMPAIGN,
        "gate": "rf6_default_promotion",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "owner_approval": owner,
        "rollback_check": rollback,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
        "scope": {
            "eligible_natural_scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE if decision == DECISION_PROMOTED else RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "langgraph_enabled": False,
            "graphiti_enabled": False,
        },
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    paths = [
        args.rf5_freeze,
        args.rf5_decision,
        args.owner_approval,
        args.preflight_report,
        args.pre_config,
        args.promotion_diff,
        args.post_config,
        args.promotion_action,
        args.post_smoke_report,
        args.rollback_report,
    ]
    report = evaluate_decision(
        rf5_freeze=load_json(args.rf5_freeze),
        rf5_decision=load_json(args.rf5_decision),
        owner_approval=load_json(args.owner_approval),
        preflight_report=load_json(args.preflight_report),
        promotion_diff=load_json(args.promotion_diff),
        post_config=load_json(args.post_config),
        promotion_action=load_json(args.promotion_action),
        post_smoke_report=load_json(args.post_smoke_report),
        rollback_report=load_json(args.rollback_report),
        redaction_scan=scan_artifacts([path for path in paths if path.exists()]),
    )
    report["inputs"] = {name: input_artifact(path) for name, path in {
        "rf5_freeze": args.rf5_freeze,
        "rf5_decision": args.rf5_decision,
        "owner_approval": args.owner_approval,
        "preflight_report": args.preflight_report,
        "pre_config": args.pre_config,
        "promotion_diff": args.promotion_diff,
        "post_config": args.post_config,
        "promotion_action": args.promotion_action,
        "post_smoke_report": args.post_smoke_report,
        "rollback_report": args.rollback_report,
    }.items()}
    return report


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "report.json", report)
    write_json(out_dir / "decision_report.json", report)
    write_json(out_dir / "metrics.json", report["metrics"])
    write_json(out_dir / "input_artifacts.json", report.get("inputs", {}))
    write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF6 Default Promotion Decision", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_PROMOTED: "RF6 promotes framework_scenario_candidate as the default route for eligible natural scenario traffic only. Exact citation and validity traffic remain protected by bm25_validity_location_locked_candidate, and bm25_safe_router remains the rollback route.",
        DECISION_ABORTED: "RF6 preflight did not allow promotion, so no promotion action should be used.",
        DECISION_BLOCKED: "RF6 found a safety-critical promotion failure.",
        DECISION_ROLLBACK: "RF6 attempted promotion but executed rollback to bm25_safe_router after post-promotion checks failed.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF6 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf5-freeze", type=Path, default=DEFAULT_RF5_FREEZE)
    parser.add_argument("--rf5-decision", type=Path, default=DEFAULT_RF5_DECISION)
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_OWNER_APPROVAL)
    parser.add_argument("--preflight-report", type=Path, default=DEFAULT_PREFLIGHT_REPORT)
    parser.add_argument("--pre-config", type=Path, default=DEFAULT_PRE_CONFIG)
    parser.add_argument("--promotion-diff", type=Path, default=DEFAULT_PROMOTION_DIFF)
    parser.add_argument("--post-config", type=Path, default=DEFAULT_POST_CONFIG)
    parser.add_argument("--promotion-action", type=Path, default=DEFAULT_PROMOTION_ACTION)
    parser.add_argument("--post-smoke-report", type=Path, default=DEFAULT_POST_SMOKE_REPORT)
    parser.add_argument("--rollback-report", type=Path, default=DEFAULT_ROLLBACK_REPORT)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-default-promoted", "--require-default-promotion-action-pass", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args)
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
    report["metrics"]["redaction_scan_violation_count"] = len(report["redaction_scan"].get("failures") or [])
    report["failures"] = failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] in {DECISION_BLOCKED, DECISION_ROLLBACK}:
        return 1
    if args.require_default_promoted and report["decision"] != DECISION_PROMOTED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
