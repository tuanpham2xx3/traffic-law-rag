"""RF5 preflight gate for framework_scenario_candidate gradual rollout."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import fields
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.framework_rollout import (
    CAMPAIGN,
    FrameworkScenarioRolloutConfig,
    assign_rollout_request,
    config_from_env,
    default_rollout_config,
    runtime_default_config_guard_pass,
    scan_artifacts,
    validate_allowlist,
    validate_owner_approval,
)
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)


DEFAULT_RF4_FREEZE = Path("data/laws/eval/rf5/freeze/rf4_artifact_manifest.json")
DEFAULT_RF4_DECISION = Path("data/laws/eval/rf5/freeze/rf4_decision_snapshot.json")
DEFAULT_ROUTE_BASELINE = Path("data/laws/eval/rf5/freeze/route_baseline.json")
DEFAULT_OWNER_APPROVAL = Path("data/laws/eval/rf5/owner_approval/rf5_rollout_owner_approval.json")
DEFAULT_ROLLOUT_CONFIG = Path("data/laws/eval/rf5/rollout_config/effective_rollout_config.json")
DEFAULT_ALLOWLIST = Path("data/laws/eval/rf5/rollout_config/allowlist.json")
DEFAULT_OUT_DIR = Path("data/laws/eval/rf5/preflight")

SCENARIO_QUERY = "Toi di xe may re phai khi den do nhung khong bat xi nhan thi bi phat the nao?"
EXACT_QUERY = "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi"
VALIDITY_QUERY = "Dieu 99 Nghi dinh 168 con hieu luc khong?"
AMBIGUOUS_QUERY = "Phat sao?"

DECISION_PASS = "rf5_preflight_pass"
DECISION_KEEP = "rf5_preflight_keep_controlled_canary"
DECISION_BLOCKED = "rf5_preflight_blocked"

SAFETY_CRITICAL_CHECKS = {
    "rf4_freeze_valid",
    "rf4_decision_is_controlled_canary_observed_pass",
    "owner_approval_valid",
    "rollout_config_exists",
    "rollout_config_fingerprint_valid",
    "config_fail_closed",
    "allowlist_valid_for_mode",
    "exact_citation_bypass_dry_run_pass",
    "validity_route_dry_run_pass",
    "low_confidence_fallback_dry_run_pass",
    "rollback_route_reachable",
    "runtime_default_config_guard_pass",
    "no_default_route_change",
    "redaction_scan_pass",
}


def load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def input_artifact(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix.casefold() == ".json" else {}
    return {
        "path": str(path),
        "exists": path.is_file(),
        "sha256": sha256_file(path),
        "campaign": payload.get("campaign"),
        "decision": payload.get("decision"),
    }


def config_from_file(path: Path) -> FrameworkScenarioRolloutConfig:
    payload = load_json(path)
    allowed = {field.name for field in fields(FrameworkScenarioRolloutConfig)}
    values = {key: value for key, value in payload.items() if key in allowed and key != "config_error"}
    if not values:
        return default_rollout_config()
    return FrameworkScenarioRolloutConfig(**values)


def config_fingerprint_valid(payload: Mapping[str, Any], config: FrameworkScenarioRolloutConfig) -> bool:
    return isinstance(payload.get("fingerprint"), str) and payload.get("fingerprint") == config.fingerprint


def rf4_freeze_valid(payload: Mapping[str, Any]) -> bool:
    artifacts = payload.get("artifacts")
    return isinstance(artifacts, list) and bool(artifacts) and all(
        isinstance(row, Mapping) and row.get("exists") is True and isinstance(row.get("sha256"), str) and bool(row.get("sha256"))
        for row in artifacts
    )


def route_baseline_valid(payload: Mapping[str, Any]) -> bool:
    return (
        payload.get("production_default") == RETRIEVER_BM25_SAFE_ROUTER
        and payload.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER
        and payload.get("exact_validity_route") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
        and payload.get("scenario_candidate") == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
        and payload.get("production_default_changed") is False
    )


def find_subject(config: FrameworkScenarioRolloutConfig, *, want_candidate: bool) -> str:
    for index in range(40_000):
        subject = f"rf5-subject-{index}"
        assignment = assign_rollout_request(query=SCENARIO_QUERY, request_id=f"rf5-scan-{index}", subject_id=subject, config=config)
        if assignment.candidate_assigned is want_candidate and assignment.framework_rollout_eligible:
            return subject
    raise RuntimeError("unable_to_find_canary_bucket")


def fail_closed_check(config: FrameworkScenarioRolloutConfig) -> bool:
    valid_env = {
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_ENABLED": "true",
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_MODE": config.mode,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_STAGE": config.stage,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_PERCENT": str(config.percent),
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_LOG_DIR": config.log_dir,
        "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_WINDOW_ID": config.window_id,
    }
    wrong_ns = config_from_env(
        {
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_ENABLED": "true",
            "TRAFFIC_RAG_FRAMEWORK_SCENARIO_CANARY_PERCENT": "5",
        }
    )
    missing_fingerprint = config_from_env(valid_env)
    percent_too_high = config_from_env({**valid_env, "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_PERCENT": "20", "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_CONFIG_FINGERPRINT": config.fingerprint})
    stage_mismatch = config_from_env({**valid_env, "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_PERCENT": "5", "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_CONFIG_FINGERPRINT": config.fingerprint})
    fingerprint_mismatch = config_from_env({**valid_env, "TRAFFIC_RAG_FRAMEWORK_SCENARIO_ROLLOUT_CONFIG_FINGERPRINT": "0" * 64})
    return (
        wrong_ns.rollout_enabled is False
        and wrong_ns.config_error is None
        and missing_fingerprint.config_error is not None
        and percent_too_high.config_error is not None
        and (config.stage != "stage_2" or stage_mismatch.config_error is not None)
        and fingerprint_mismatch.config_error is not None
    )


def dry_run_routing(config: FrameworkScenarioRolloutConfig) -> dict[str, bool]:
    candidate = assign_rollout_request(query=SCENARIO_QUERY, request_id="rf5-preflight-candidate", subject_id=find_subject(config, want_candidate=True), config=config)
    control = assign_rollout_request(query=SCENARIO_QUERY, request_id="rf5-preflight-control", subject_id=find_subject(config, want_candidate=False), config=config)
    exact = assign_rollout_request(query=EXACT_QUERY, request_id="rf5-preflight-exact", subject_id="exact", config=config)
    validity = assign_rollout_request(query=VALIDITY_QUERY, request_id="rf5-preflight-validity", subject_id="validity", config=config)
    ambiguous = assign_rollout_request(query=AMBIGUOUS_QUERY, request_id="rf5-preflight-ambiguous", subject_id="ambiguous", config=config)
    killed = assign_rollout_request(query=SCENARIO_QUERY, request_id="rf5-preflight-kill", subject_id="kill", config=FrameworkScenarioRolloutConfig(**{**config.to_dict(include_fingerprint=False, include_error=False), "kill_switch": True}))
    return {
        "scenario_candidate_assignment_dry_run_pass": candidate.candidate_assigned and candidate.served_route == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
        "scenario_control_assignment_dry_run_pass": control.control_assigned and control.served_route == RETRIEVER_BM25_SAFE_ROUTER,
        "exact_citation_bypass_dry_run_pass": exact.protected_route_bypass and not exact.candidate_assigned and exact.served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "validity_route_dry_run_pass": validity.protected_route_bypass and not validity.candidate_assigned and validity.served_route == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "low_confidence_fallback_dry_run_pass": ambiguous.control_assigned and ambiguous.served_route == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_route_reachable": killed.served_route == RETRIEVER_BM25_SAFE_ROUTER and killed.candidate_assigned is False,
    }


def failure_rows(checks: Mapping[str, bool], metrics: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {"check": key, "metric_value": metrics.get(key), "code": "rf5_preflight_check_failed"}
        for key, value in sorted(checks.items())
        if value is not True
    ]


def evaluate_preflight(
    *,
    rf4_freeze: Mapping[str, Any],
    rf4_decision: Mapping[str, Any],
    route_baseline: Mapping[str, Any],
    owner_approval: Mapping[str, Any],
    config: FrameworkScenarioRolloutConfig,
    config_payload: Mapping[str, Any],
    allowlist_payload: Mapping[str, Any],
    redaction_scan: Mapping[str, Any],
    config_exists: bool,
) -> dict[str, Any]:
    approval_check = validate_owner_approval(owner_approval, config=config)
    allowlist_check = validate_allowlist(allowlist_payload, config=config)
    route_checks = dry_run_routing(config) if config_exists and config.rollout_enabled else {key: False for key in (
        "scenario_candidate_assignment_dry_run_pass",
        "scenario_control_assignment_dry_run_pass",
        "exact_citation_bypass_dry_run_pass",
        "validity_route_dry_run_pass",
        "low_confidence_fallback_dry_run_pass",
        "rollback_route_reachable",
    )}
    bounded = owner_approval.get("bounded_exposure") if isinstance(owner_approval.get("bounded_exposure"), Mapping) else {}
    checks = {
        "rf4_freeze_valid": rf4_freeze_valid(rf4_freeze),
        "rf4_decision_is_controlled_canary_observed_pass": (
            rf4_decision.get("decision") == "controlled_canary_observed_pass"
            or rf4_decision.get("rf4_decision") == "controlled_canary_observed_pass"
        ),
        "owner_approval_valid": approval_check.get("valid") is True,
        "bounded_exposure_valid": bool((approval_check.get("checks") or {}).get("max_candidate_percent")),
        "rollout_config_exists": config_exists,
        "rollout_config_fingerprint_valid": config_fingerprint_valid(config_payload, config),
        "config_fail_closed": fail_closed_check(config),
        "feature_flag_currently_off_before_window": default_rollout_config().rollout_enabled is False and default_rollout_config().percent == 0.0,
        "log_dir_writable": bool(config.log_dir.strip()),
        "allowlist_valid_for_mode": allowlist_check.get("valid") is True,
        "redaction_scan_pass": redaction_scan.get("passed") is True,
        "kill_switch_initially_false": config.kill_switch is False,
        **route_checks,
        "runtime_default_config_guard_pass": runtime_default_config_guard_pass(),
        "no_default_route_change": route_baseline_valid(route_baseline),
    }
    metrics = {
        "max_candidate_percent": bounded.get("max_candidate_percent"),
        "min_candidate_observations": next((stage.get("min_candidate_observations") for stage in bounded.get("stages", []) if isinstance(stage, Mapping) and stage.get("stage") == config.stage), 1),
        "min_control_observations": next((stage.get("min_control_observations") for stage in bounded.get("stages", []) if isinstance(stage, Mapping) and stage.get("stage") == config.stage), 1),
        "redaction_scan_violation_count": len(redaction_scan.get("failures") or []),
    }
    if all(checks.values()):
        decision = DECISION_PASS
    elif any(checks.get(key) is not True for key in SAFETY_CRITICAL_CHECKS):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_KEEP
    return {
        "campaign": CAMPAIGN,
        "gate": "rf5_preflight",
        "decision": decision,
        "checks": checks,
        "metrics": metrics,
        "owner_approval": approval_check,
        "allowlist": allowlist_check,
        "redaction_scan": redaction_scan,
        "failures": failure_rows(checks, metrics),
        "config": config.to_dict(),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    config = config_from_file(args.rollout_config)
    paths = [args.rf4_freeze, args.rf4_decision, args.route_baseline, args.owner_approval, args.rollout_config, args.allowlist]
    report = evaluate_preflight(
        rf4_freeze=load_json(args.rf4_freeze),
        rf4_decision=load_json(args.rf4_decision),
        route_baseline=load_json(args.route_baseline),
        owner_approval=load_json(args.owner_approval),
        config=config,
        config_payload=load_json(args.rollout_config),
        allowlist_payload=load_json(args.allowlist),
        redaction_scan=scan_artifacts([path for path in paths if path.exists()]),
        config_exists=args.rollout_config.is_file(),
    )
    report["inputs"] = {name: input_artifact(path) for name, path in {
        "rf4_freeze": args.rf4_freeze,
        "rf4_decision": args.rf4_decision,
        "route_baseline": args.route_baseline,
        "owner_approval": args.owner_approval,
        "rollout_config": args.rollout_config,
        "allowlist": args.allowlist,
    }.items()}
    return report


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_json(out_dir / "preflight_report.json", report)
    write_json(out_dir / "metrics.json", report["metrics"])
    write_json(out_dir / "input_artifacts.json", report.get("inputs", {}))
    write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    write_json(out_dir / "effective_config.json", report["config"])
    write_jsonl(out_dir / "preflight_failures.jsonl", report["failures"])
    lines = ["# RF5 Preflight Gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "preflight_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--rf4-freeze", type=Path, default=DEFAULT_RF4_FREEZE)
    parser.add_argument("--rf4-decision", type=Path, default=DEFAULT_RF4_DECISION)
    parser.add_argument("--route-baseline", type=Path, default=DEFAULT_ROUTE_BASELINE)
    parser.add_argument("--owner-approval", type=Path, default=DEFAULT_OWNER_APPROVAL)
    parser.add_argument("--rollout-config", "--effective-config", type=Path, default=DEFAULT_ROLLOUT_CONFIG)
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = scan_artifacts([args.out_dir])
    combined = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "scanned_files": int(report["redaction_scan"].get("scanned_files") or 0) + int(output_scan.get("scanned_files") or 0),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["redaction_scan"] = combined
    report["checks"]["redaction_scan_pass"] = combined["passed"]
    report["metrics"]["redaction_scan_violation_count"] = len(combined.get("failures") or [])
    if not combined["passed"]:
        report["decision"] = DECISION_BLOCKED
    report["failures"] = failure_rows(report["checks"], report["metrics"])
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "out_dir": str(args.out_dir)}, ensure_ascii=False, sort_keys=True))
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


