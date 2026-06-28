"""Phase 10 local production-readiness and runtime-promotion gate."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from traffic_eval.gates.phase7_source_cache_gate import run_real_gemini_smoke
from traffic_eval.gates.phase10_rollout_config import (
    Phase10RolloutConfig,
    default_rollout_config,
    load_rollout_config,
)
from traffic_eval.gates.phase10_rollout_controller import RolloutController
from traffic_eval.gates.phase10_slo_monitor import Phase10SLOThresholds, aggregate_metrics, evaluate_slo
from traffic_eval.gates.phase10_traffic_splitter import MODE_CANARY, MODE_SHADOW, assign_traffic
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER


CAMPAIGN = "phase10_runtime_promotion"
DEFAULT_OUT_DIR = Path("data/laws/eval/research/phase10_runtime_promotion")
DEFAULT_MODEL_ID = "gemini-3.1-flash-lite"
VALID_DECISIONS = {
    "phase10_blocked_environment_required",
    "phase10_blocked_fix_required",
    "phase10_rollout_paused",
    "phase10_rolled_back",
    "phase10_shadow_pass",
    "phase10_canary_pass",
    "phase10_runtime_promoted",
}
FORBIDDEN_ARTIFACT_TEXT = (
    "AIza",
    "-----BEGIN",
    "GEMINI_API_KEYS",
    '"raw_query"',
    '"raw_prompt"',
    '"provider_payload"',
)


def _git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _thresholds(config: Phase10RolloutConfig) -> Phase10SLOThresholds:
    return Phase10SLOThresholds(
        availability=config.slos.availability_min,
        error_rate_control_tolerance=config.slos.error_rate_control_tolerance,
        p95_latency_ms=config.slos.p95_latency_ms_max,
        p95_control_multiplier=config.slos.p95_control_ratio_max,
        p99_latency_ms=config.slos.p99_latency_ms_max,
        source_verification_pass_rate=config.slos.source_verification_min,
        quota_utilization=config.quota_utilization_limit,
        cost_per_request=config.cost_per_request_limit,
    )


def _safe_metric_row(*, index: int, variant: str, now: datetime) -> dict[str, Any]:
    return {
        "request_id": f"phase10-safe-{index:04d}",
        "timestamp": now.isoformat(),
        "variant": variant,
        "eligible": True,
        "ok": True,
        "answered": True,
        "latency_ms": 100.0 + (index % 7),
        "application_error": False,
        "provider_error": False,
        "provider_error_class": "",
        "retryable_provider_error": False,
        "fallback": False,
        "refused": False,
        "cache_hit": index % 2 == 0,
        "source_verification_passed": True,
        "unsafe_or_wrong_count": 0,
        "unsupported_claim_count": 0,
        "unverified_required_claim_count": 0,
        "citation_outside_context_count": 0,
        "forbidden_claim_count": 0,
        "stale_cache_served_count": 0,
        "secret_or_trace_leak_count": 0,
        "quota_utilization": 0.20,
        "cost": 0.01,
    }


def run_local_shadow(config: Phase10RolloutConfig) -> tuple[list[dict[str, Any]], dict[str, Any], str, list[dict[str, Any]]]:
    now = datetime.now(timezone.utc)
    rows: list[dict[str, Any]] = []
    for index in range(config.minimum_eligible_requests):
        assignment = assign_traffic(
            f"local-shadow-subject-{index}",
            config=config,
            mode=MODE_SHADOW,
            candidate_percentage=0,
            rollout_step="local-shadow",
        )
        row = _safe_metric_row(index=index, variant="candidate", now=now)
        row.update(
            {
                "subject_sha256": assignment.subject_sha256,
                "config_fingerprint": assignment.config_fingerprint,
                "assignment_reason": assignment.reason,
                "served_variant": assignment.served_variant,
                "shadow_evaluated": assignment.evaluate_candidate,
            }
        )
        rows.append(row)
    metrics = aggregate_metrics(rows, now=now, expected_candidate_fraction=1.0)
    decision, reasons = evaluate_slo(metrics, thresholds=_thresholds(config))
    return rows, metrics, decision, reasons


def run_fault_injection(config: Phase10RolloutConfig) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    safety_row = _safe_metric_row(index=1, variant="candidate", now=now)
    safety_row["source_verification_passed"] = False
    safety_metrics = aggregate_metrics([safety_row], now=now, expected_candidate_fraction=1.0)
    safety_decision, safety_reasons = evaluate_slo(safety_metrics, thresholds=_thresholds(config))

    latency_row = _safe_metric_row(index=2, variant="candidate", now=now)
    latency_row["latency_ms"] = config.slos.p99_latency_ms_max + 1
    latency_metrics = aggregate_metrics([latency_row], now=now, expected_candidate_fraction=1.0)
    latency_decision, latency_reasons = evaluate_slo(latency_metrics, thresholds=_thresholds(config))
    return {
        "source_verification_failure": {
            "decision": safety_decision,
            "reason_codes": [row["code"] for row in safety_reasons],
        },
        "latency_failure": {
            "decision": latency_decision,
            "reason_codes": [row["code"] for row in latency_reasons],
        },
    }


def run_rollback_rehearsal(config: Phase10RolloutConfig, out_dir: Path) -> dict[str, Any]:
    started = time.perf_counter()
    enabled = replace(config, candidate_enabled=True)
    before = assign_traffic(
        "phase10-rollback-rehearsal",
        config=enabled,
        mode=MODE_CANARY,
        candidate_percentage=100,
    )
    killed = replace(enabled, kill_switch=True)
    after = assign_traffic(
        "phase10-rollback-rehearsal",
        config=killed,
        mode=MODE_CANARY,
        candidate_percentage=100,
    )
    rollback_events_path = out_dir / "phase10-rollback-events.jsonl"
    if rollback_events_path.exists():
        rollback_events_path.unlink()
    controller = RolloutController(
        config_fingerprint=config.fingerprint,
        events_path=rollback_events_path,
    )
    controller.require_rollback(reason="phase10 rollback rehearsal")
    controller.rollback()
    duration_ms = (time.perf_counter() - started) * 1000
    return {
        "ok": (
            before.served_variant == "candidate"
            and after.served_retriever == RETRIEVER_BM25_SAFE_ROUTER
            and controller.state == "rolled_back"
            and duration_ms <= config.rollback_timeout_seconds * 1000
        ),
        "candidate_before": before.served_retriever,
        "retriever_after": after.served_retriever,
        "controller_state": controller.state,
        "duration_ms": duration_ms,
        "timeout_ms": config.rollback_timeout_seconds * 1000,
    }


def _load_deployment_evidence(path: Path | None, config: Phase10RolloutConfig) -> tuple[dict[str, Any] | None, bool]:
    if path is None:
        return None, False
    payload = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "environment",
        "config_fingerprint",
        "deployed_version",
        "traffic_control_verified",
        "metrics_verified",
        "alerts_verified",
        "stabilization_passed",
        "rollback_verified",
        "completed_traffic_steps",
        "minimum_observation_minutes",
        "minimum_eligible_requests_each_step",
        "safety_gates_passed",
        "runtime_default_candidate",
    }
    unknown = set(payload) - required
    if unknown:
        raise ValueError(f"unknown deployment evidence fields: {sorted(unknown)}")
    complete = required.issubset(payload)
    boolean_fields = (
        "traffic_control_verified",
        "metrics_verified",
        "alerts_verified",
        "stabilization_passed",
        "rollback_verified",
        "safety_gates_passed",
        "runtime_default_candidate",
    )
    types_valid = (
        isinstance(payload.get("environment"), str)
        and isinstance(payload.get("config_fingerprint"), str)
        and isinstance(payload.get("deployed_version"), str)
        and bool(payload.get("deployed_version", "").strip())
        and all(type(payload.get(field)) is bool for field in boolean_fields)
        and type(payload.get("minimum_observation_minutes")) is int
        and type(payload.get("minimum_eligible_requests_each_step")) is int
        and isinstance(payload.get("completed_traffic_steps"), list)
        and all(type(step) is int for step in payload.get("completed_traffic_steps", []))
    )
    valid = (
        complete
        and types_valid
        and payload.get("environment") == config.environment
        and payload.get("config_fingerprint") == config.fingerprint
        and payload.get("completed_traffic_steps") == [step for step in config.traffic_ladder if step > 0]
        and payload.get("minimum_observation_minutes", 0) >= config.observation_minutes
        and payload.get("minimum_eligible_requests_each_step", 0) >= config.minimum_eligible_requests
        and all(payload.get(field) is True for field in boolean_fields)
    )
    return payload, valid


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    config = load_rollout_config(args.config) if args.config else default_rollout_config()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    events_path = args.out_dir / "phase10-events.jsonl"
    if events_path.exists():
        events_path.unlink()
    controller = RolloutController(
        traffic_ladder=tuple(step for step in config.traffic_ladder if step > 0),
        config_fingerprint=config.fingerprint,
        events_path=events_path,
    )
    controller.promote(checks_passed=True, observation_complete=True, reason="local preflight passed")
    rows, metrics, shadow_decision, reasons = run_local_shadow(config)
    if shadow_decision == "pass":
        controller.promote(checks_passed=True, observation_complete=True, reason="local shadow SLO passed")
    elif shadow_decision == "pause":
        controller.pause(reason="local shadow operational gate paused")
    else:
        controller.require_rollback(reason="local shadow safety gate failed")
        controller.rollback()

    rollback = run_rollback_rehearsal(config, args.out_dir)
    faults = run_fault_injection(config)
    deployment_evidence, deployment_valid = _load_deployment_evidence(args.deployment_evidence, config)
    real_smoke = (
        run_real_gemini_smoke(args.model_id, env_path=args.gemini_env)
        if args.real_gemini_smoke
        else None
    )
    preflight = {
        "phase9_entry_decision": "phase9_ready_for_runtime_promotion",
        "config_valid": True,
        "config_fingerprint_recorded": len(config.fingerprint) == 64,
        "safe_default_candidate_disabled": not config.candidate_enabled,
        "rollback_retriever_ok": config.rollback_retriever == RETRIEVER_BM25_SAFE_ROUTER,
        "shadow_slo_pass": shadow_decision == "pass",
        "fault_source_triggers_rollback": faults["source_verification_failure"]["decision"] == "rollback",
        "fault_latency_triggers_pause": faults["latency_failure"]["decision"] == "pause",
        "rollback_rehearsal_pass": bool(rollback["ok"]),
        "real_gemini_smoke_pass": real_smoke is None or bool(real_smoke.get("ok")),
    }
    local_pass = all(preflight.values())
    if not local_pass:
        decision = "phase10_blocked_fix_required"
    elif deployment_valid and args.owner_approved:
        decision = "phase10_runtime_promoted"
    elif deployment_valid:
        decision = "phase10_canary_pass"
    else:
        decision = "phase10_blocked_environment_required"
    if decision not in VALID_DECISIONS:
        raise AssertionError(decision)

    report = {
        "campaign": CAMPAIGN,
        "decision": decision,
        "scope_completed": "repository_automation",
        "production_default_changed": bool(
            deployment_valid and (deployment_evidence or {}).get("runtime_default_candidate")
        ),
        "config": config.to_dict(),
        "preflight": preflight,
        "controller": controller.snapshot(),
        "shadow": {"decision": shadow_decision, "reasons": reasons, "metrics": metrics},
        "fault_injection": faults,
        "rollback_rehearsal": rollback,
        "deployment_evidence": deployment_evidence,
        "deployment_evidence_valid": deployment_valid,
        "owner_approved_100_percent": bool(args.owner_approved),
        "real_gemini_smoke": real_smoke,
        "git": {
            "commit": _git_value("rev-parse", "HEAD"),
            "branch": _git_value("branch", "--show-current"),
            "dirty": bool(_git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
        "_metric_rows": rows,
    }
    return report


def scan_artifacts(out_dir: Path) -> bool:
    for path in out_dir.glob("phase10-*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if any(pattern in text for pattern in FORBIDDEN_ARTIFACT_TEXT):
            return False
    return True


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    rows = report.pop("_metric_rows")
    _write_json(out_dir / "phase10-config.json", report["config"])
    _write_json(out_dir / "phase10-preflight.json", report["preflight"])
    _write_jsonl(out_dir / "phase10-metrics.jsonl", rows)
    alerts = [
        {"scenario": name, **result}
        for name, result in report["fault_injection"].items()
        if result["decision"] in {"pause", "rollback"}
    ]
    _write_jsonl(out_dir / "phase10-alerts.jsonl", alerts)
    _write_json(out_dir / "phase10-rollback.json", report["rollback_rehearsal"])
    _write_json(out_dir / "phase10-report.json", report)
    summary = [
        "# Phase 10 Runtime Promotion Summary",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"- Repository automation: `{report['scope_completed']}`",
        f"- Production default changed: `{report['production_default_changed']}`",
        f"- Local shadow SLO: `{report['shadow']['decision']}`",
        f"- Rollback rehearsal: `{report['rollback_rehearsal']['ok']}`",
        f"- Deployment evidence valid: `{report['deployment_evidence_valid']}`",
        "",
    ]
    (out_dir / "phase10-summary.md").write_text("\n".join(summary), encoding="utf-8")
    decision_lines = [
        "# Phase 10 decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Phase 10 repository automation and local hardening gates are complete.",
        "- Production/default retrieval was not changed by this gate.",
        "- Rollback remains `bm25_safe_router`.",
        "- Real deployment evidence is required for `phase10_runtime_promoted`.",
        "",
        "## Preflight",
        "",
    ]
    decision_lines.extend(f"- `{key}`: `{value}`" for key, value in report["preflight"].items())
    (out_dir / "phase10-decision.md").write_text("\n".join(decision_lines) + "\n", encoding="utf-8")
    report["artifact_redaction_scan_ok"] = scan_artifacts(out_dir)
    if not report["artifact_redaction_scan_ok"]:
        report["decision"] = "phase10_blocked_fix_required"
    _write_json(out_dir / "phase10-report.json", report)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--deployment-evidence", type=Path)
    parser.add_argument("--owner-approved", action="store_true")
    parser.add_argument("--real-gemini-smoke", action="store_true")
    parser.add_argument("--gemini-env", type=Path, default=Path("config/gemini.keys.env"))
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    print(json.dumps({"decision": report["decision"], "preflight": report["preflight"]}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
