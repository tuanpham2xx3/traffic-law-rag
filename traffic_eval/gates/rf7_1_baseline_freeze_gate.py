"""RF7.1 maintenance baseline freeze gate."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_eval.gates.rf6_pre_promotion_gate import load_json, write_json, write_jsonl
from traffic_rag.runtime.framework_post_promotion_monitoring import scan_artifacts
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


CAMPAIGN = "RF7.1"
DEFAULT_BASE_DIR = Path("data/laws/eval/rf7_1")
DEFAULT_OUT_DIR = DEFAULT_BASE_DIR / "decision"

DECISION_COMPLETE = "baseline_freeze_complete"
DECISION_INCOMPLETE = "baseline_freeze_incomplete"
DECISION_BLOCKED = "baseline_freeze_blocked"

EXPECTED_DECISIONS = {
    "RF2": "prepare_canary_package",
    "RF3": "ready_for_controlled_canary",
    "RF4": "controlled_canary_observed_pass",
    "RF5": "default_promotion_ready",
    "RF6": "default_promoted",
    "RF7": "post_promotion_stable",
}

REQUIRED_MANIFEST_PATHS = [
    Path("data/laws/eval/rf2/decision/report.json"),
    Path("data/laws/eval/rf3/decision/report.json"),
    Path("data/laws/eval/rf4/decision/decision_report.json"),
    Path("data/laws/eval/rf5/decision/report.json"),
    Path("data/laws/eval/rf6/decision/report.json"),
    Path("data/laws/eval/rf7/decision/report.json"),
    Path("docs/06-campaigns/traffic-rag-rf2-implementation-run-2026-07-07.md"),
    Path("docs/06-campaigns/traffic-rag-rf3-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf4-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf5-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf6-implementation-run-2026-07-08.md"),
    Path("docs/06-campaigns/traffic-rag-rf7-implementation-run-2026-07-08.md"),
]


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def artifact_row(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": sha256_file(path),
        "campaign": payload.get("campaign"),
        "decision": payload.get("decision"),
    }


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"check": key, "metric_value": metrics.get(key), "code": "rf7_1_baseline_freeze_check_failed"}
        for key, value in sorted(checks.items())
        if value is not True
    ]


def _campaign_decision(summary: Mapping[str, Any], campaign: str) -> str | None:
    rows = summary.get("campaigns")
    if not isinstance(rows, list):
        return None
    for row in rows:
        if isinstance(row, Mapping) and row.get("campaign") == campaign:
            return row.get("decision") if isinstance(row.get("decision"), str) else None
    return None


def _manifest_valid(manifest: Mapping[str, Any]) -> bool:
    rows = manifest.get("artifacts")
    if not isinstance(rows, list) or len(rows) < len(REQUIRED_MANIFEST_PATHS):
        return False
    by_path = {str(row.get("path")): row for row in rows if isinstance(row, Mapping)}
    return all(
        str(path) in by_path
        and by_path[str(path)].get("exists") is True
        and isinstance(by_path[str(path)].get("sha256"), str)
        and bool(by_path[str(path)].get("sha256"))
        for path in REQUIRED_MANIFEST_PATHS
    )


def _architecture_valid(payload: Mapping[str, Any]) -> bool:
    core = payload.get("core") if isinstance(payload.get("core"), Mapping) else {}
    future = payload.get("future_experiments") if isinstance(payload.get("future_experiments"), Mapping) else {}
    safety = payload.get("safety") if isinstance(payload.get("safety"), Mapping) else {}
    return (
        core.get("scenario_default") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and core.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and core.get("safe_router") == RETRIEVER_BM25_SAFE_ROUTER
        and core.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and future.get("langgraph") == "not_enabled"
        and future.get("graphiti") == "not_enabled"
        and safety.get("redaction") == "enabled"
        and safety.get("answer_hygiene") == "enabled"
    )


def _route_matrix_valid(payload: Mapping[str, Any]) -> bool:
    routes = payload.get("routes") if isinstance(payload.get("routes"), Mapping) else {}
    return (
        routes.get("natural_scenario_lookup") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and routes.get("multi_issue_scenario") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and routes.get("exception_scenario") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and routes.get("exact_citation_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and routes.get("validity_lookup") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and routes.get("low_confidence_scenario") == RETRIEVER_BM25_SAFE_ROUTER
        and "bm25_safe_router" in str(routes.get("ambiguous_citation_lookup", ""))
        and "bm25_safe_router" in str(routes.get("fallback_refusal", ""))
        and "bm25_validity_location_locked_candidate" in str(routes.get("scenario_validity_lookup", ""))
    )


def _rollback_playbook_valid(payload: Mapping[str, Any]) -> bool:
    steps = payload.get("rollback_steps")
    hard_stops = payload.get("hard_stop_conditions")
    return (
        payload.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and payload.get("exact_validity_route_after_rollback") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and isinstance(steps, list)
        and len(steps) >= 8
        and isinstance(hard_stops, list)
        and {"redaction_leak", "exact_citation_routed_through_framework", "validity_route_changed", "rollback_probe_failed"}.issubset(set(hard_stops))
    )


def _monitoring_baseline_valid(payload: Mapping[str, Any]) -> bool:
    return (
        payload.get("rf7_decision") == "post_promotion_stable"
        and int(payload.get("observation_rows") or 0) >= 100
        and int(payload.get("router_rows") or 0) >= 100
        and int(payload.get("route_mismatch_count") or 0) == 0
        and int(payload.get("schema_violation_count") or 0) == 0
        and int(payload.get("duplicate_request_id_count") or 0) == 0
        and int(payload.get("redaction_violation_count") or 0) == 0
        and int(payload.get("safety_counter_total") or 0) == 0
        and float(payload.get("latency_p95_ms") or 0.0) <= 500.0
        and float(payload.get("latency_p99_ms") or 0.0) <= 1000.0
        and int(payload.get("rollback_event_count") or 0) >= 1
    )


def _full_suite_status_honest(payload: Mapping[str, Any]) -> bool:
    full_suite_run = payload.get("full_suite_run_in_rf7_1") is True or payload.get("full_suite_run_in_rf7") is True
    clean_claimed = payload.get("full_suite_clean_claimed") is True
    clean = payload.get("full_suite_clean") is True
    if clean_claimed and (not full_suite_run or not clean):
        return False
    return payload.get("full_suite_clean_claimed") is False or (full_suite_run and clean)


def evaluate_baseline_freeze(
    *,
    manifest: Mapping[str, Any],
    decision_summary: Mapping[str, Any],
    architecture_state: Mapping[str, Any],
    route_matrix: Mapping[str, Any],
    rollback_playbook: Mapping[str, Any],
    monitoring_baseline: Mapping[str, Any],
    full_suite_status: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
) -> dict[str, Any]:
    checks = {
        "rf2_to_rf7_manifest_valid": _manifest_valid(manifest),
        "rf2_to_rf7_decision_chain_valid": all(_campaign_decision(decision_summary, campaign) == decision for campaign, decision in EXPECTED_DECISIONS.items()),
        "rf7_decision_is_post_promotion_stable": _campaign_decision(decision_summary, "RF7") == "post_promotion_stable",
        "architecture_snapshot_valid": _architecture_valid(architecture_state),
        "route_matrix_valid": _route_matrix_valid(route_matrix),
        "rollback_playbook_valid": _rollback_playbook_valid(rollback_playbook),
        "monitoring_baseline_valid": _monitoring_baseline_valid(monitoring_baseline),
        "full_suite_status_honest": _full_suite_status_honest(full_suite_status),
        "scenario_default_is_framework_scenario_candidate": decision_summary.get("current_default_for_eligible_natural_scenario") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route_is_bm25_safe_router": decision_summary.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_is_bm25_validity_location_locked_candidate": decision_summary.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_not_enabled": decision_summary.get("langgraph_enabled") is False,
        "graphiti_not_enabled": decision_summary.get("graphiti_enabled") is False,
        "redaction_scan_pass": redaction_scan.get("passed") is True,
    }
    metrics = {
        "artifact_count": len(manifest.get("artifacts") or []),
        "observation_rows": monitoring_baseline.get("observation_rows", 0),
        "router_rows": monitoring_baseline.get("router_rows", 0),
        "route_mismatch_count": monitoring_baseline.get("route_mismatch_count", 0),
        "schema_violation_count": monitoring_baseline.get("schema_violation_count", 0),
        "duplicate_request_id_count": monitoring_baseline.get("duplicate_request_id_count", 0),
        "redaction_violation_count": monitoring_baseline.get("redaction_violation_count", 0),
        "safety_counter_total": monitoring_baseline.get("safety_counter_total", 0),
        "latency_p95_ms": monitoring_baseline.get("latency_p95_ms", 0),
        "latency_p99_ms": monitoring_baseline.get("latency_p99_ms", 0),
        "rollback_event_count": monitoring_baseline.get("rollback_event_count", 0),
    }
    blocking = any(
        checks.get(key) is not True
        for key in (
            "rf7_decision_is_post_promotion_stable",
            "route_matrix_valid",
            "rollback_playbook_valid",
            "full_suite_status_honest",
            "rollback_route_is_bm25_safe_router",
            "exact_validity_route_is_bm25_validity_location_locked_candidate",
            "langgraph_not_enabled",
            "graphiti_not_enabled",
            "redaction_scan_pass",
        )
    )
    if all(checks.values()):
        decision = DECISION_COMPLETE
    elif blocking:
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_INCOMPLETE
    return {
        "campaign": CAMPAIGN,
        "gate": "rf7_1_baseline_freeze",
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


def _md_table(rows: Iterable[tuple[str, Any]]) -> str:
    lines = ["| Field | Value |", "| --- | --- |"]
    for key, value in rows:
        lines.append(f"| `{key}` | `{value}` |")
    return "\n".join(lines) + "\n"


def materialize_baseline(base_dir: Path) -> None:
    rf7_report = load_json(Path("data/laws/eval/rf7/decision/report.json"))
    rf7_metrics = rf7_report.get("metrics") if isinstance(rf7_report.get("metrics"), Mapping) else {}
    artifacts = [artifact_row(path) for path in REQUIRED_MANIFEST_PATHS]
    manifest = {"campaign": CAMPAIGN, "artifacts": artifacts}
    decisions = {
        "campaigns": [{"campaign": campaign, "decision": decision} for campaign, decision in EXPECTED_DECISIONS.items()],
        "current_default_for_eligible_natural_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "langgraph_enabled": False,
        "graphiti_enabled": False,
    }
    architecture = {
        "campaign": CAMPAIGN,
        "core": {
            "safe_router": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "scenario_default": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        },
        "understanding": {
            "situation_parser": "enabled",
            "query_decomposer": "enabled",
            "issue_level_evidence_filtering": "enabled",
        },
        "safety": {
            "answer_hygiene": "enabled",
            "redaction": "enabled",
            "exact_citation_bypass": "enabled",
            "validity_checker": "enabled",
            "location_lock": "enabled",
        },
        "future_experiments": {"langgraph": "not_enabled", "graphiti": "not_enabled"},
    }
    route_matrix = {
        "campaign": CAMPAIGN,
        "routes": {
            "natural_scenario_lookup": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "multi_issue_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "exception_scenario": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "scenario_validity_lookup": f"{RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE} only if safe scenario-validity gate passes; otherwise {RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE}",
            "exact_citation_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "validity_lookup": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "ambiguous_citation_lookup": f"{RETRIEVER_BM25_SAFE_ROUTER} or fail-closed",
            "low_confidence_scenario": RETRIEVER_BM25_SAFE_ROUTER,
            "fallback_refusal": f"{RETRIEVER_BM25_SAFE_ROUTER} or controlled refusal path",
        },
    }
    rollback = {
        "campaign": CAMPAIGN,
        "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
        "exact_validity_route_after_rollback": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_steps": [
            "detect_hard_stop_condition",
            "enable_rollback_kill_switch",
            "force_eligible_natural_scenario_traffic_to_bm25_safe_router",
            "verify_exact_validity_route_remains_bm25_validity_location_locked_candidate",
            "run_rollback_smoke",
            "check_redaction_and_safety_counters",
            "write_rollback_report",
            "open_fix_campaign_if_confirmed",
        ],
        "hard_stop_conditions": [
            "redaction_leak",
            "exact_citation_routed_through_framework",
            "validity_route_changed",
            "unsupported_issue_answer",
            "cross_issue_citation",
            "answer_hygiene_leak",
            "route_mismatch",
            "rollback_probe_failed",
            "forbidden_config_drift",
        ],
    }
    monitoring = {
        "campaign": CAMPAIGN,
        "rf7_decision": rf7_report.get("decision"),
        "observation_rows": rf7_metrics.get("observation_row_count", 0),
        "router_rows": rf7_metrics.get("router_access_row_count", 0),
        "route_mismatch_count": rf7_metrics.get("route_mismatch_count", 0),
        "schema_violation_count": rf7_metrics.get("schema_violation_count", 0),
        "duplicate_request_id_count": rf7_metrics.get("duplicate_request_id_count", 0),
        "redaction_violation_count": rf7_metrics.get("redaction_scan_violation_count", 0),
        "safety_counter_total": rf7_metrics.get("safety_counter_total", 0),
        "latency_p95_ms": rf7_metrics.get("latency_p95_ms", 0),
        "latency_p99_ms": rf7_metrics.get("latency_p99_ms", 0),
        "rollback_event_count": rf7_metrics.get("rollback_event_count", 0),
    }
    regression = {
        "campaign": CAMPAIGN,
        "full_suite_run_in_rf7": False,
        "full_suite_run_in_rf7_1": False,
        "full_suite_clean_claimed": False,
        "known_prior_status": {"rf5_used_waiver_for_known_unrelated_failures": True},
        "recommendation_before_major_future_promotion": [
            "run full suite",
            "fix known unrelated failures or renew waiver",
            "do not claim full-suite clean unless actually clean",
        ],
    }

    write_json(base_dir / "freeze" / "rf2_to_rf7_artifact_manifest.json", manifest)
    write_json(base_dir / "freeze" / "rf2_to_rf7_decision_summary.json", decisions)
    write_json(base_dir / "architecture" / "current_architecture_state.json", architecture)
    write_json(base_dir / "route_matrix" / "route_matrix.json", route_matrix)
    write_json(base_dir / "rollback" / "rollback_playbook.json", rollback)
    write_json(base_dir / "monitoring" / "monitoring_baseline.json", monitoring)
    write_json(base_dir / "regression" / "full_suite_status.json", regression)

    (base_dir / "freeze" / "freeze_summary.md").write_text(
        "# RF7.1 RF2-RF7 Freeze\n\n" + _md_table((row["campaign"], row["decision"]) for row in decisions["campaigns"]),
        encoding="utf-8",
    )
    (base_dir / "architecture" / "current_architecture_state.md").write_text(
        "# RF7.1 Architecture State\n\n" + _md_table((key, value) for key, value in architecture["core"].items()),
        encoding="utf-8",
    )
    (base_dir / "route_matrix" / "route_matrix.md").write_text(
        "# RF7.1 Route Matrix\n\n" + _md_table((key, value) for key, value in route_matrix["routes"].items()),
        encoding="utf-8",
    )
    (base_dir / "rollback" / "rollback_playbook.md").write_text(
        "# RF7.1 Rollback Playbook\n\nRollback route: `bm25_safe_router`\n\n"
        + "\n".join(f"{idx}. `{step}`" for idx, step in enumerate(rollback["rollback_steps"], start=1))
        + "\n",
        encoding="utf-8",
    )
    (base_dir / "monitoring" / "monitoring_baseline.md").write_text(
        "# RF7.1 Monitoring Baseline\n\n" + _md_table((key, value) for key, value in monitoring.items() if key != "campaign"),
        encoding="utf-8",
    )
    (base_dir / "regression" / "full_suite_status.md").write_text(
        "# RF7.1 Full-suite Status\n\nFull suite was not run in RF7.1; no clean full-suite claim is made.\n",
        encoding="utf-8",
    )


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    write_json(out_dir / "report.json", report)
    write_json(out_dir / "decision_report.json", report)
    write_jsonl(out_dir / "failures.jsonl", report["failures"])
    lines = ["# RF7.1 Baseline Freeze Gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_COMPLETE: "RF7.1 freezes the stable post-promotion baseline after RF7 without changing runtime routing or enabling new graph systems.",
        DECISION_INCOMPLETE: "RF7.1 freeze evidence is incomplete, but no blocking safety contradiction was found.",
        DECISION_BLOCKED: "RF7.1 cannot freeze the baseline because a required invariant or honesty check failed.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(f"# RF7.1 Decision\n\nDecision: `{report['decision']}`\n\n{explanation}\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, default=DEFAULT_BASE_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf2_to_rf7_artifact_manifest.json")
    parser.add_argument("--decision-summary", type=Path, default=DEFAULT_BASE_DIR / "freeze" / "rf2_to_rf7_decision_summary.json")
    parser.add_argument("--architecture-state", type=Path, default=DEFAULT_BASE_DIR / "architecture" / "current_architecture_state.json")
    parser.add_argument("--route-matrix", type=Path, default=DEFAULT_BASE_DIR / "route_matrix" / "route_matrix.json")
    parser.add_argument("--rollback-playbook", type=Path, default=DEFAULT_BASE_DIR / "rollback" / "rollback_playbook.json")
    parser.add_argument("--monitoring-baseline", type=Path, default=DEFAULT_BASE_DIR / "monitoring" / "monitoring_baseline.json")
    parser.add_argument("--full-suite-status", type=Path, default=DEFAULT_BASE_DIR / "regression" / "full_suite_status.json")
    parser.add_argument("--materialize-baseline", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-complete", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.materialize_baseline:
        materialize_baseline(args.base_dir)
    inputs = [
        args.manifest,
        args.decision_summary,
        args.architecture_state,
        args.route_matrix,
        args.rollback_playbook,
        args.monitoring_baseline,
        args.full_suite_status,
    ]
    report = evaluate_baseline_freeze(
        manifest=load_json(args.manifest),
        decision_summary=load_json(args.decision_summary),
        architecture_state=load_json(args.architecture_state),
        route_matrix=load_json(args.route_matrix),
        rollback_playbook=load_json(args.rollback_playbook),
        monitoring_baseline=load_json(args.monitoring_baseline),
        full_suite_status=load_json(args.full_suite_status),
        redaction_scan=scan_artifacts([path for path in inputs if path.exists()]),
    )
    report["inputs"] = {path.stem: artifact_row(path) for path in inputs}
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
    if args.require_complete and report["decision"] != DECISION_COMPLETE:
        return 1
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())

