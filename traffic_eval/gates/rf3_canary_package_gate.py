"""RF3 canary-package readiness gate for framework_scenario_candidate."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import fields
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.framework_canary import (
    CAMPAIGN,
    CAPTURE_MODE_LOCAL_REHEARSAL,
    QUERY_TYPE_AMBIGUOUS,
    QUERY_TYPE_EXACT,
    QUERY_TYPE_SCENARIO,
    QUERY_TYPE_VALIDITY,
    FrameworkScenarioCanaryConfig,
    config_from_env,
    default_canary_config,
    scan_artifacts,
    validate_observation_rows,
    validate_owner_approval,
    validate_rollback_log,
    validate_router_access_join,
    validate_router_access_rows,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_RF2_FREEZE = Path("data/laws/eval/rf3/freeze/rf2_artifact_manifest.json")
DEFAULT_RF2_DECISION = Path("data/laws/eval/rf3/freeze/rf2_decision_snapshot.json")
DEFAULT_ROUTE_BASELINE = Path("data/laws/eval/rf3/freeze/route_baseline.json")
DEFAULT_OWNER_APPROVAL = Path("data/laws/eval/rf3/owner_approval/framework_scenario_canary_owner_approval.json")
DEFAULT_CANARY_CONFIG = Path("data/laws/eval/rf3/canary_capture/canary_config.json")
DEFAULT_OBSERVATION_LOG = Path("data/laws/eval/rf3/canary_capture/observation_log.jsonl")
DEFAULT_ROUTER_ACCESS_LOG = Path("data/laws/eval/rf3/canary_capture/router_access_log.jsonl")
DEFAULT_ROLLBACK_LOG = Path("data/laws/eval/rf3/canary_capture/rollback_log.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf3/decision")

DECISION_READY = "ready_for_controlled_canary"
DECISION_KEEP = "keep_prepare_canary_package"
DECISION_BLOCKED = "blocked"
VALID_DECISIONS = {DECISION_READY, DECISION_KEEP, DECISION_BLOCKED}

REQUIRED_CHECKS = (
    "rf2_freeze_valid",
    "rf2_decision_prepare_canary_package",
    "canary_config_exists",
    "canary_config_fingerprint_valid",
    "owner_approval_valid",
    "feature_flag_default_off",
    "config_fail_closed",
    "exact_citation_bypass_pass",
    "validity_route_preserved",
    "scenario_candidate_assignment_pass",
    "low_confidence_fallback_pass",
    "observation_schema_valid",
    "router_access_schema_valid",
    "router_access_join_pass",
    "redaction_scan_pass",
    "kill_switch_test_pass",
    "rollback_rehearsal_pass",
    "latency_budget_pass",
    "no_default_route_change",
    "capture_mode_local_rehearsal",
    "live_canary_not_started",
    "production_default_not_promoted",
)
SAFETY_CRITICAL_CHECKS = {
    "owner_approval_valid",
    "canary_config_exists",
    "canary_config_fingerprint_valid",
    "config_fail_closed",
    "exact_citation_bypass_pass",
    "validity_route_preserved",
    "redaction_scan_pass",
    "kill_switch_test_pass",
    "rollback_rehearsal_pass",
    "no_default_route_change",
    "live_canary_not_started",
    "production_default_not_promoted",
}


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _input_artifact(path: Path) -> dict[str, Any]:
    payload = _load_json(path) if path.suffix.casefold() == ".json" else {}
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": _sha256_file(path),
        "campaign": payload.get("campaign"),
        "decision": payload.get("decision"),
    }


def _config_from_file(path: Path) -> FrameworkScenarioCanaryConfig:
    payload = _load_json(path)
    allowed = {field.name for field in fields(FrameworkScenarioCanaryConfig)}
    values = {key: value for key, value in payload.items() if key in allowed and key != "config_error"}
    if not values:
        return default_canary_config()
    return FrameworkScenarioCanaryConfig(**values)


def _config_fingerprint_valid(payload: Mapping[str, Any], config: FrameworkScenarioCanaryConfig) -> bool:
    return isinstance(payload.get("fingerprint"), str) and payload.get("fingerprint") == config.fingerprint


def _rf2_freeze_valid(payload: Mapping[str, Any]) -> bool:
    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        return False
    return all(isinstance(row, Mapping) and row.get("exists") is True and isinstance(row.get("sha256"), str) and row.get("sha256") for row in artifacts)


def _route_baseline_valid(payload: Mapping[str, Any]) -> bool:
    return (
        payload.get("production_default") == RETRIEVER_BM25_SAFE_ROUTER
        and payload.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and payload.get("exact_validity_candidate") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and payload.get("scenario_candidate") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and payload.get("production_default_changed") is False
        and payload.get("live_canary_started") is False
    )


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def _fail_closed_check(config: FrameworkScenarioCanaryConfig) -> bool:
    invalid = config_from_env(
        {
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT": "10",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_LOG_DIR": "data/laws/eval/rf3/canary_capture",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_CONFIG_FINGERPRINT": config.fingerprint,
        }
    )
    missing = config_from_env({"TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true"})
    killed = FrameworkScenarioCanaryConfig(canary_enabled=True, percent=5.0, log_dir="x", kill_switch=True)
    return invalid.config_error is not None and missing.config_error is not None and killed.kill_switch is True


def _route_audit_rows(observation_rows: list[dict[str, Any]], router_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    router_by_id = {str(row.get("request_id")): row for row in router_rows}
    rows: list[dict[str, Any]] = []
    for row in observation_rows:
        request_id = str(row.get("request_id") or "")
        router = router_by_id.get(request_id, {})
        query_type = row.get("query_type")
        served_route = row.get("served_route")
        candidate_assigned = row.get("candidate_assigned") is True
        matched = False
        reason = "unmatched_policy"
        if query_type in {QUERY_TYPE_EXACT, QUERY_TYPE_VALIDITY}:
            matched = served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE and not candidate_assigned
            reason = "protected_bypass" if matched else "protected_route_mismatch"
        elif query_type == QUERY_TYPE_SCENARIO:
            matched = (candidate_assigned and served_route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE) or (
                not candidate_assigned and served_route == RETRIEVER_BM25_SAFE_ROUTER
            )
            reason = "scenario_policy" if matched else "scenario_route_mismatch"
        elif query_type == QUERY_TYPE_AMBIGUOUS:
            matched = served_route == RETRIEVER_BM25_SAFE_ROUTER and not candidate_assigned
            reason = "ambiguous_fallback" if matched else "ambiguous_route_mismatch"
        rows.append(
            {
                "request_id": request_id,
                "query_type": query_type,
                "route_decision": router.get("route_decision"),
                "served_route": served_route,
                "candidate_assigned": candidate_assigned,
                "config_fingerprint": row.get("config_fingerprint"),
                "matched": matched,
                "reason": reason,
            }
        )
    return rows


def _failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"check": key, "metric_value": metrics.get(key), "code": "rf3_canary_package_check_failed"}
        for key, value in sorted(checks.items())
        if value is not True
    ]


def evaluate_package(
    *,
    rf2_freeze: dict[str, Any],
    rf2_decision: dict[str, Any],
    route_baseline: dict[str, Any],
    owner_approval_payload: dict[str, Any],
    config: FrameworkScenarioCanaryConfig,
    observation_rows: list[dict[str, Any]],
    router_access_rows: list[dict[str, Any]],
    rollback_log: dict[str, Any],
    redaction_scan: dict[str, Any],
    canary_config_payload: dict[str, Any] | None = None,
    canary_config_exists: bool = True,
    latency_budget_ms: float = 500.0,
) -> dict[str, Any]:
    owner_approval = validate_owner_approval(owner_approval_payload, config=config)
    observation_schema = validate_observation_rows(observation_rows, config_fingerprint=config.fingerprint)
    router_schema = validate_router_access_rows(router_access_rows, config_fingerprint=config.fingerprint)
    router_join = validate_router_access_join(observation_rows, router_access_rows)
    rollback_check = validate_rollback_log(rollback_log, config_fingerprint=config.fingerprint)
    route_audit = _route_audit_rows(observation_rows, router_access_rows)
    route_mismatches = [row for row in route_audit if row.get("matched") is not True]
    latencies = [float(row.get("latency_ms") or 0.0) for row in observation_rows]
    latency_p95 = _percentile(latencies, 0.95)
    live_evidence_count = sum(1 for row in observation_rows + router_access_rows if row.get("capture_mode") != CAPTURE_MODE_LOCAL_REHEARSAL)
    route_baseline_ok = _route_baseline_valid(route_baseline)
    exact_rows = [row for row in route_audit if row.get("query_type") == QUERY_TYPE_EXACT]
    validity_rows = [row for row in route_audit if row.get("query_type") == QUERY_TYPE_VALIDITY]
    scenario_rows = [row for row in route_audit if row.get("query_type") == QUERY_TYPE_SCENARIO]
    ambiguous_rows = [row for row in route_audit if row.get("query_type") == QUERY_TYPE_AMBIGUOUS]
    canary_config_payload = canary_config_payload or {}

    metrics = {
        "observation_row_count": len(observation_rows),
        "router_access_row_count": len(router_access_rows),
        "router_access_joined_count": router_join["joined_count"],
        "canary_config_exists": canary_config_exists,
        "route_mismatch_count": len(route_mismatches),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
        "latency_p95_ms": latency_p95,
        "latency_budget_ms": latency_budget_ms,
        "live_canary_evidence_count": live_evidence_count,
        "exact_route_rows": len(exact_rows),
        "validity_route_rows": len(validity_rows),
        "scenario_route_rows": len(scenario_rows),
        "ambiguous_route_rows": len(ambiguous_rows),
    }
    checks = {
        "rf2_freeze_valid": _rf2_freeze_valid(rf2_freeze),
        "rf2_decision_prepare_canary_package": rf2_decision.get("decision") == "prepare_canary_package",
        "canary_config_exists": canary_config_exists,
        "canary_config_fingerprint_valid": _config_fingerprint_valid(canary_config_payload, config),
        "owner_approval_valid": owner_approval.get("valid") is True,
        "feature_flag_default_off": default_canary_config().canary_enabled is False and default_canary_config().percent == 0.0,
        "config_fail_closed": _fail_closed_check(config),
        "exact_citation_bypass_pass": bool(exact_rows) and all(row.get("matched") for row in exact_rows),
        "validity_route_preserved": bool(validity_rows) and all(row.get("matched") for row in validity_rows),
        "scenario_candidate_assignment_pass": any(row.get("candidate_assigned") and row.get("served_route") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE for row in scenario_rows),
        "low_confidence_fallback_pass": bool(ambiguous_rows) and all(row.get("matched") for row in ambiguous_rows),
        "observation_schema_valid": observation_schema.get("valid") is True and len(observation_rows) > 0,
        "router_access_schema_valid": router_schema.get("valid") is True and len(router_access_rows) > 0,
        "router_access_join_pass": router_join.get("valid") is True
        and router_join.get("joined_count") == len(observation_rows) == len(router_access_rows)
        and len(observation_rows) > 0,
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "kill_switch_test_pass": (rollback_check.get("checks") or {}).get("event_sequence") is True,
        "rollback_rehearsal_pass": rollback_check.get("valid") is True,
        "latency_budget_pass": latency_p95 <= latency_budget_ms,
        "no_default_route_change": route_baseline_ok,
        "capture_mode_local_rehearsal": live_evidence_count == 0 and rollback_log.get("capture_mode") == CAPTURE_MODE_LOCAL_REHEARSAL,
        "live_canary_not_started": live_evidence_count == 0 and route_baseline.get("live_canary_started") is False,
        "production_default_not_promoted": route_baseline_ok and "production_default_promotion" in set(owner_approval_payload.get("explicit_non_approval") or []),
    }
    if all(checks.values()):
        decision = DECISION_READY
    elif any(checks.get(key) is not True for key in SAFETY_CRITICAL_CHECKS):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "owner_approval": owner_approval,
        "observation_schema": observation_schema,
        "router_access_schema": router_schema,
        "router_access_join": router_join,
        "rollback_check": rollback_check,
        "redaction_scan": redaction_scan,
        "route_audit": route_audit,
        "route_mismatches": route_mismatches,
        "failures": _failure_rows(checks, metrics),
        "scope": {
            "candidate_route": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
            "default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_route": RETRIEVER_BM25_SAFE_ROUTER,
            "exact_validity_route": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "live_canary_started": False,
            "production_default_changed": False,
        },
        "config": config.to_dict(),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    config = _config_from_file(args.canary_config)
    canary_config_payload = _load_json(args.canary_config)
    paths = [
        args.rf2_freeze,
        args.rf2_decision,
        args.route_baseline,
        args.owner_approval,
        args.canary_config,
        args.observation_log,
        args.router_access_log,
        args.rollback_log,
    ]
    report = evaluate_package(
        rf2_freeze=_load_json(args.rf2_freeze),
        rf2_decision=_load_json(args.rf2_decision),
        route_baseline=_load_json(args.route_baseline),
        owner_approval_payload=_load_json(args.owner_approval),
        config=config,
        canary_config_payload=canary_config_payload,
        observation_rows=_load_jsonl(args.observation_log),
        router_access_rows=_load_jsonl(args.router_access_log),
        rollback_log=_load_json(args.rollback_log),
        redaction_scan=scan_artifacts([path for path in paths if path.exists()]),
        canary_config_exists=args.canary_config.is_file(),
        latency_budget_ms=args.latency_budget_ms,
    )
    report["inputs"] = {name: _input_artifact(path) for name, path in {
        "rf2_freeze": args.rf2_freeze,
        "rf2_decision": args.rf2_decision,
        "route_baseline": args.route_baseline,
        "owner_approval": args.owner_approval,
        "canary_config": args.canary_config,
        "observation_log": args.observation_log,
        "router_access_log": args.router_access_log,
        "rollback_log": args.rollback_log,
    }.items()}
    return report


def _package_manifest(report: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "decision": report["decision"],
        "candidate": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "control": RETRIEVER_BM25_SAFE_ROUTER,
        "rollback": RETRIEVER_BM25_SAFE_ROUTER,
        "ready_for_controlled_canary": report["decision"] == DECISION_READY,
        "live_canary_started": False,
        "production_default_changed": False,
        "required_next_campaign": "separate controlled-canary launch campaign before any live traffic",
        "safety_notes": [
            "Exact and validity traffic must bypass framework canary assignment.",
            "RF3 local rehearsal logs are not live canary evidence.",
            "Rollback remains bm25_safe_router.",
        ],
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", {key: value for key, value in report.items() if key not in {"route_audit", "route_mismatches"}})
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_json(out_dir / "input_artifacts.json", report.get("inputs", {}))
    _write_json(out_dir / "canary_package_manifest.json", _package_manifest(report))
    _write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    _write_json(out_dir / "canary_config.json", report["config"])
    _write_json(out_dir / "rollback_check.json", report["rollback_check"])
    _write_jsonl(out_dir / "failures.jsonl", report["failures"])
    _write_jsonl(out_dir / "route_audit.jsonl", report["route_audit"])
    _write_jsonl(out_dir / "route_mismatches.jsonl", report["route_mismatches"])
    lines = [
        "# RF3 Canary Package Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "RF3 prepares the framework_scenario_candidate for a future controlled canary. It does not start canary traffic and does not change the production default router.",
        "",
        "## Scope",
        "",
        "- Production default remains `bm25_safe_router`.",
        "- Rollback remains `bm25_safe_router`.",
        "- Exact/validity route remains `bm25_validity_location_locked_candidate`.",
        "- Live canary is not started by RF3.",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    explanation = {
        DECISION_READY: "RF3 package evidence is ready for a future controlled canary campaign.",
        DECISION_KEEP: "RF3 implementation exists, but required evidence is incomplete.",
        DECISION_BLOCKED: "RF3 has a safety-critical failure that must be fixed before canary readiness.",
    }[report["decision"]]
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# RF3 Canary Package Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                explanation,
                "",
                "This decision does not enable production traffic, canary traffic, or default promotion.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf2-freeze", type=Path, default=DEFAULT_RF2_FREEZE)
    parser.add_argument("--rf2-decision", type=Path, default=DEFAULT_RF2_DECISION)
    parser.add_argument("--route-baseline", type=Path, default=DEFAULT_ROUTE_BASELINE)
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_OWNER_APPROVAL)
    parser.add_argument("--canary-config", type=Path, default=DEFAULT_CANARY_CONFIG)
    parser.add_argument("--observation-log", type=Path, default=DEFAULT_OBSERVATION_LOG)
    parser.add_argument("--router-access-log", type=Path, default=DEFAULT_ROUTER_ACCESS_LOG)
    parser.add_argument("--rollback-log", type=Path, default=DEFAULT_ROLLBACK_LOG)
    parser.add_argument("--latency-budget-ms", type=float, default=500.0)
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--require-ready-for-controlled-canary", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    combined_scan = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "scanned_files": int(report["redaction_scan"].get("scanned_files") or 0) + int(output_scan.get("scanned_files") or 0),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["redaction_scan"] = combined_scan
    report["checks"]["redaction_scan_pass"] = combined_scan["passed"]
    report["metrics"]["redaction_scan_violation_count"] = len(combined_scan.get("failures") or [])
    if not combined_scan["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = _failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "checks": report["checks"], "out_dir": str(args.out_dir)}, ensure_ascii=False, indent=2, sort_keys=True))
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid RF3 decision: {report['decision']}")
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    if args.require_ready_for_controlled_canary and report["decision"] != DECISION_READY:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
