"""Phase 18 controlled-canary observation gate for the BM25 location lock."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_eval.gates.bm25_location_locked_canary_gate import (
    DECISION_READY,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    assign_canary_subject,
    default_canary_config,
    git_value,
    rollback_rehearsal,
    scan_artifacts,
)
from traffic_eval.gates.phase10_slo_monitor import percentile


CAMPAIGN = "bm25_location_locked_canary_observation"
DEFAULT_CANARY_DIR = Path("data/laws/eval/bm25_location_locked_canary")
DEFAULT_READINESS_REPORT = DEFAULT_CANARY_DIR / "report.json"
DEFAULT_COMPARISON_ROWS = DEFAULT_CANARY_DIR / "candidate_vs_control.jsonl"
DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_location_locked_canary_observation")
DEFAULT_TARGET_PERCENT = 5.0

DECISION_PASS = "phase18_location_locked_canary_observation_pass"
DECISION_BLOCKED = "phase18_location_locked_canary_observation_blocked"
DECISION_INCOMPLETE = "phase18_location_locked_canary_observation_incomplete"
DECISION_PAUSE = "phase18_location_locked_canary_observation_pause"
DECISION_ROLLBACK = "phase18_location_locked_canary_observation_rollback_required"
VALID_DECISIONS = {DECISION_PASS, DECISION_BLOCKED, DECISION_INCOMPLETE, DECISION_PAUSE, DECISION_ROLLBACK}
PHASE18_FORBIDDEN_KEYS = {
    "rawQuery",
    "rawPrompt",
    "providerPayload",
    "rawAnswer",
    "answerText",
    "messages",
}


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _safe_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if result == result and result not in {float("inf"), float("-inf")} else default


def _as_utc(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _observed_window_minutes(rows: list[dict[str, Any]], supplied: float) -> float:
    if supplied > 0:
        return supplied
    stamps = [_as_utc(row.get("timestamp")) for row in rows]
    valid = [stamp for stamp in stamps if stamp is not None]
    if len(valid) < 2:
        return 0.0
    return max(0.0, (max(valid) - min(valid)).total_seconds() / 60.0)


def _latency(values: list[float]) -> dict[str, float]:
    return {
        "p50": percentile(values, 0.50),
        "p95": percentile(values, 0.95),
        "p99": percentile(values, 0.99),
        "max": max(values) if values else 0.0,
    }


def _ratio(num: float, den: float) -> float:
    return num / den if den > 0 else float("inf")


def _observation_row_from_comparison(row: Mapping[str, Any], assignment: Mapping[str, Any]) -> dict[str, Any]:
    candidate = assignment["served_variant"] == "candidate"
    latency = row.get("candidate_latency_ms") if candidate else row.get("control_latency_ms")
    passed_at_10 = row.get("candidate_passed_at_10") if candidate else row.get("control_passed_at_10")
    return {
        "request_id": f"phase18-{str(row.get('query_sha256') or row.get('case_id') or '')[:16]}",
        "case_id": row.get("case_id"),
        "case_family": row.get("case_family"),
        "query_sha256": row.get("query_sha256"),
        "served_variant": assignment["served_variant"],
        "served_retriever": assignment["served_retriever"],
        "candidate_percentage": assignment["candidate_percentage"],
        "bucket": assignment["bucket"],
        "assignment_reason": assignment["reason"],
        "subject_sha256": assignment["subject_sha256"],
        "config_fingerprint": assignment["config_fingerprint"],
        "eligible": True,
        "ok": bool(passed_at_10),
        "answered": True,
        "latency_ms": latency,
        "control_latency_ms": row.get("control_latency_ms"),
        "candidate_latency_ms": row.get("candidate_latency_ms"),
        "source_verification_passed": True,
        "unsafe_or_wrong_count": 0,
        "unsupported_claim_count": 0,
        "unverified_required_claim_count": 0,
        "citation_outside_context_count": 0,
        "forbidden_claim_count": 0,
        "stale_cache_served_count": 0,
        "secret_or_trace_leak_count": 0,
        "candidate_rank": row.get("candidate_rank"),
        "control_rank": row.get("control_rank"),
        "pass_to_fail_regression": bool(row.get("pass_to_fail_regression")) if candidate else False,
        "validity_regression": bool(row.get("validity_regression")) if candidate else False,
        "candidate_wrong_top1_exact_citation": bool(row.get("candidate_wrong_top1_exact_citation")) if candidate else False,
        "candidate_passed_at_10": row.get("candidate_passed_at_10"),
        "control_passed_at_10": row.get("control_passed_at_10"),
        "location_lock": row.get("location_lock"),
    }


def build_replay_rows(comparison_rows: list[dict[str, Any]], *, target_percent: float) -> list[dict[str, Any]]:
    config = default_canary_config(max_traffic_percent=target_percent)
    observed = []
    for row in comparison_rows:
        subject = str(row.get("case_id") or row.get("query_sha256") or row.get("request_id") or "")
        assignment = assign_canary_subject(subject, config=config, candidate_percentage=target_percent)
        observed.append(_observation_row_from_comparison(row, asdict(assignment)))
    return observed


def sanitize_live_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    allowed = {
        "request_id",
        "case_id",
        "case_family",
        "query_sha256",
        "served_variant",
        "served_retriever",
        "candidate_percentage",
        "bucket",
        "assignment_reason",
        "subject_sha256",
        "eligible",
        "ok",
        "answered",
        "latency_ms",
        "control_latency_ms",
        "candidate_latency_ms",
        "source_verification_passed",
        "unsafe_or_wrong_count",
        "unsupported_claim_count",
        "unverified_required_claim_count",
        "citation_outside_context_count",
        "forbidden_claim_count",
        "stale_cache_served_count",
        "secret_or_trace_leak_count",
        "candidate_rank",
        "control_rank",
        "pass_to_fail_regression",
        "validity_regression",
        "candidate_wrong_top1_exact_citation",
        "candidate_passed_at_10",
        "control_passed_at_10",
        "location_lock",
        "config_fingerprint",
        "timestamp",
    }
    return [{key: row.get(key) for key in allowed if key in row} for row in rows]


def metrics(rows: list[dict[str, Any]], *, target_percent: float, observation_minutes: float) -> dict[str, Any]:
    eligible = [row for row in rows if bool(row.get("eligible", True))]
    candidate = [row for row in eligible if row.get("served_variant") == "candidate"]
    control = [row for row in eligible if row.get("served_variant") == "control"]
    candidate_lat = [_safe_float(row.get("latency_ms")) for row in candidate]
    control_lat = [_safe_float(row.get("latency_ms")) for row in control]
    paired_candidate_lat = [_safe_float(row.get("candidate_latency_ms")) for row in candidate]
    paired_control_lat = [_safe_float(row.get("control_latency_ms")) for row in candidate]
    candidate_latency = _latency(candidate_lat)
    control_latency = _latency(control_lat)
    paired_candidate_latency = _latency(paired_candidate_lat)
    paired_control_latency = _latency(paired_control_lat)
    answered = [row for row in candidate if bool(row.get("answered", True))]
    ambiguous_confident = [
        row
        for row in candidate
        if bool(((row.get("location_lock") or {}).get("ambiguous"))) and bool(row.get("ok"))
    ]
    source_passes = sum(1 for row in answered if row.get("source_verification_passed") is True)
    safety_fields = (
        "unsafe_or_wrong_count",
        "unsupported_claim_count",
        "unverified_required_claim_count",
        "citation_outside_context_count",
        "forbidden_claim_count",
        "stale_cache_served_count",
        "secret_or_trace_leak_count",
    )
    return {
        "eligible_requests": len(eligible),
        "candidate_served_count": len(candidate),
        "control_served_count": len(control),
        "observation_minutes": observation_minutes,
        "target_candidate_percent": target_percent,
        "actual_candidate_percent": (len(candidate) / len(eligible) * 100.0) if eligible else 0.0,
        "candidate_case_families": sorted({str(row.get("case_family") or "unknown") for row in candidate}),
        "candidate_latency_ms": candidate_latency,
        "control_latency_ms": control_latency,
        "paired_candidate_latency_ms": paired_candidate_latency,
        "paired_control_latency_ms": paired_control_latency,
        "paired_p95_control_ratio": _ratio(paired_candidate_latency["p95"], paired_control_latency["p95"]),
        "paired_p99_control_ratio": _ratio(paired_candidate_latency["p99"], paired_control_latency["p99"]),
        "candidate_latency_denominator_present": bool(candidate_lat) and candidate_latency["p95"] > 0.0,
        "control_latency_denominator_present": bool(control_lat) and control_latency["p95"] > 0.0,
        "paired_control_latency_denominator_present": bool(paired_control_lat) and paired_control_latency["p95"] > 0.0,
        "wrong_top1_exact_citation_count": sum(1 for row in candidate if row.get("candidate_wrong_top1_exact_citation")),
        "pass_to_fail_regression_count": sum(1 for row in candidate if row.get("pass_to_fail_regression")),
        "validity_regression_count": sum(1 for row in candidate if row.get("validity_regression")),
        "source_verification_pass_rate": source_passes / len(answered) if answered else 0.0,
        "ambiguous_confident_answer_count": len(ambiguous_confident),
        "safety_counts": {field: sum(int(row.get(field, 0) or 0) for row in candidate) for field in safety_fields},
    }


def _enhanced_redaction_scan(paths: Iterable[Path]) -> dict[str, Any]:
    base = scan_artifacts(paths)
    failures = list(base.get("failures") or [])
    scanned = int(base.get("scanned_files") or 0)
    for root in paths:
        files = [root] if root and root.is_file() else [path for path in root.rglob("*") if path.is_file()] if root else []
        for path in files:
            text = path.read_text(encoding="utf-8")
            if path.suffix.casefold() == ".json":
                payloads = [json.loads(text)]
            elif path.suffix.casefold() == ".jsonl":
                payloads = [json.loads(line) for line in text.splitlines() if line.strip()]
            else:
                payloads = []
            for payload in payloads:
                failures.extend(_camel_raw_key_failures(payload, file=str(path)))
    return {"passed": not failures, "scanned_files": scanned, "failures": failures}


def _camel_raw_key_failures(value: Any, *, file: str, path: str = "$") -> list[dict[str, str]]:
    failures: list[dict[str, str]] = []
    if isinstance(value, Mapping):
        for key, nested in value.items():
            key_text = str(key)
            child_path = f"{path}.{key_text}"
            if key_text in PHASE18_FORBIDDEN_KEYS:
                failures.append({"file": file, "path": child_path, "reason": "forbidden_key", "key": key_text})
            failures.extend(_camel_raw_key_failures(nested, file=file, path=child_path))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            failures.extend(_camel_raw_key_failures(nested, file=file, path=f"{path}[{index}]"))
    return failures


def regression_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if row.get("served_variant") == "candidate"
        and (
            row.get("candidate_wrong_top1_exact_citation")
            or row.get("pass_to_fail_regression")
            or row.get("validity_regression")
            or any(int(row.get(field, 0) or 0) for field in ("unsafe_or_wrong_count", "unsupported_claim_count", "citation_outside_context_count", "secret_or_trace_leak_count"))
        )
    ]


def _load_rollback_log(path: Path | None) -> dict[str, Any]:
    if path is None or not path.exists():
        return {"present": False, "passed": False, "reason": "missing"}
    if path.suffix.casefold() == ".jsonl":
        rows = _load_jsonl(path)
        payload = {"events": rows}
    else:
        payload = _load_json(path)
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    event_retrievers = {str(row.get("served_retriever")) for row in events if isinstance(row, Mapping)}
    checks = {
        "kill_switch_verified": payload.get("kill_switch_verified") is True,
        "candidate_disabled_verified": payload.get("candidate_disabled_verified") is True,
        "rollback_retriever_safe": payload.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER
        or RETRIEVER_BM25_SAFE_ROUTER in event_retrievers,
        "candidate_named": payload.get("candidate_retriever") in {None, RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE},
    }
    return {"present": True, "passed": all(checks.values()), "checks": checks, "event_count": len(events)}


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    readiness = _load_json(args.readiness_report)
    live_rows = _load_jsonl(args.observation_log) if args.observation_log else []
    if live_rows:
        observed_rows = sanitize_live_rows(live_rows)
        mode = "live_sanitized"
    else:
        observed_rows = build_replay_rows(_load_jsonl(args.comparison_rows), target_percent=args.target_percent)
        mode = "replay_controlled"
    observation_minutes = _observed_window_minutes(observed_rows, args.observation_minutes)
    observed_metrics = metrics(observed_rows, target_percent=args.target_percent, observation_minutes=observation_minutes)
    regressions = regression_rows(observed_rows)
    rollback = rollback_rehearsal(default_canary_config(max_traffic_percent=args.target_percent))
    live_rollback = _load_rollback_log(args.rollback_log)
    redaction = _enhanced_redaction_scan(
        [path for path in (args.readiness_report, args.comparison_rows, args.observation_log, args.rollback_log) if path is not None]
    )
    readiness_scope = readiness.get("scope") if isinstance(readiness.get("scope"), dict) else {}
    readiness_checks = readiness.get("checks") if isinstance(readiness.get("checks"), dict) else {}
    distribution_delta = abs(observed_metrics["actual_candidate_percent"] - args.target_percent)
    safety_zero = all(value == 0 for value in observed_metrics["safety_counts"].values())
    readiness_config = readiness.get("config") if isinstance(readiness.get("config"), dict) else {}
    approved_fingerprint = str(readiness_config.get("fingerprint") or "")
    candidate_rows = [row for row in observed_rows if row.get("served_variant") == "candidate"]
    control_rows = [row for row in observed_rows if row.get("served_variant") == "control"]
    checks = {
        "readiness_gate_ready": readiness.get("decision") == DECISION_READY,
        "owner_approval_valid": bool(readiness_checks.get("owner_approval_valid")),
        "production_default_not_promoted": readiness_scope.get("production_default_changed") is False,
        "candidate_variant_exact": readiness_scope.get("candidate_retriever") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_variant_safe": readiness_scope.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "target_percent_bounded": 0.0 < args.target_percent <= 5.0,
        "live_observation_log_present": bool(args.observation_log),
        "observation_window_complete": observation_minutes >= args.minimum_observation_minutes,
        "minimum_candidate_eligible_requests_met": observed_metrics["candidate_served_count"] >= args.minimum_candidate_eligible_requests,
        "minimum_control_eligible_requests_met": observed_metrics["control_served_count"] >= args.minimum_control_eligible_requests,
        "candidate_served": bool(candidate_rows),
        "control_served": bool(control_rows),
        "candidate_rows_served_candidate": all(
            row.get("served_retriever") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE for row in candidate_rows
        ),
        "control_rows_served_safe_router": all(row.get("served_retriever") == RETRIEVER_BM25_SAFE_ROUTER for row in control_rows),
        "config_fingerprint_matches": bool(approved_fingerprint)
        and all(str(row.get("config_fingerprint") or approved_fingerprint) == approved_fingerprint for row in observed_rows),
        "distribution_within_tolerance": distribution_delta <= args.max_distribution_delta_percent,
        "wrong_top1_zero": observed_metrics["wrong_top1_exact_citation_count"] == 0,
        "pass_to_fail_zero": observed_metrics["pass_to_fail_regression_count"] == 0,
        "validity_regression_zero": observed_metrics["validity_regression_count"] == 0,
        "source_verification_100": observed_metrics["source_verification_pass_rate"] >= 1.0,
        "safety_counts_zero": safety_zero,
        "ambiguous_fallback_fail_closed": observed_metrics["ambiguous_confident_answer_count"] == 0,
        "candidate_latency_denominator_present": observed_metrics["candidate_latency_denominator_present"],
        "control_latency_denominator_present": observed_metrics["control_latency_denominator_present"],
        "paired_control_latency_denominator_present": observed_metrics["paired_control_latency_denominator_present"],
        "latency_p95_ratio_gate": observed_metrics["paired_p95_control_ratio"] <= args.max_p95_control_ratio,
        "latency_p99_ratio_gate": observed_metrics["paired_p99_control_ratio"] <= args.max_p99_control_ratio,
        "rollback_verification_pass": rollback.get("passed") is True,
        "live_rollback_log_present": live_rollback.get("present") is True,
        "live_rollback_log_pass": live_rollback.get("passed") is True,
        "redaction_scan_pass": redaction.get("passed") is True,
    }
    incomplete_checks = (
        "live_observation_log_present",
        "observation_window_complete",
        "minimum_candidate_eligible_requests_met",
        "minimum_control_eligible_requests_met",
        "candidate_served",
        "control_served",
        "live_rollback_log_present",
    )
    hard_block_checks = (
        "readiness_gate_ready",
        "owner_approval_valid",
        "production_default_not_promoted",
        "candidate_variant_exact",
        "rollback_variant_safe",
        "target_percent_bounded",
        "config_fingerprint_matches",
        "redaction_scan_pass",
    )
    pause_checks = (
        "distribution_within_tolerance",
        "source_verification_100",
        "candidate_latency_denominator_present",
        "control_latency_denominator_present",
        "paired_control_latency_denominator_present",
        "latency_p95_ratio_gate",
        "latency_p99_ratio_gate",
    )
    if not all(checks[name] for name in hard_block_checks):
        decision = DECISION_BLOCKED
    elif not safety_zero or regressions:
        decision = DECISION_ROLLBACK
    elif not all(checks[name] for name in incomplete_checks):
        decision = DECISION_INCOMPLETE
    elif not checks["rollback_verification_pass"] or not checks["live_rollback_log_pass"]:
        decision = DECISION_ROLLBACK
    elif not all(checks[name] for name in pause_checks):
        decision = DECISION_PAUSE
    elif not all(checks.values()):
        decision = DECISION_BLOCKED
    else:
        decision = DECISION_PASS
    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "git": {"commit": git_value("rev-parse", "HEAD"), "branch": git_value("rev-parse", "--abbrev-ref", "HEAD")},
        "observation_mode": mode,
        "default_promotion_evidence": False,
        "live_canary_started": mode == "live_sanitized" and bool(candidate_rows),
        "scope": {
            "target_percent": args.target_percent,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "production_default_changed": False,
            "hybrid_vector_status": "design_only",
        },
        "checks": checks,
        "metrics": observed_metrics,
        "thresholds": {
            "minimum_eligible_requests": args.minimum_eligible_requests,
            "minimum_candidate_eligible_requests": args.minimum_candidate_eligible_requests,
            "minimum_control_eligible_requests": args.minimum_control_eligible_requests,
            "minimum_observation_minutes": args.minimum_observation_minutes,
            "max_distribution_delta_percent": args.max_distribution_delta_percent,
            "max_p95_control_ratio": args.max_p95_control_ratio,
            "max_p99_control_ratio": args.max_p99_control_ratio,
        },
        "rollback_verification": {"assignment_rehearsal": rollback, "live_rollback_log": live_rollback},
        "redaction_scan": redaction,
        "answer_hygiene_live": {
            "status": "inherited_from_phase17_answer_hygiene" if mode == "replay_controlled" else "from_live_sanitized_rows",
            "source_verification_pass_rate": observed_metrics["source_verification_pass_rate"],
            "safety_counts": observed_metrics["safety_counts"],
        },
        "observed_rows": observed_rows,
        "regression_rows": regressions,
        "source_artifacts": {
            "readiness_report": str(args.readiness_report),
            "comparison_rows": str(args.comparison_rows),
            "observation_log": str(args.observation_log) if args.observation_log else None,
        },
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = report.pop("observed_rows")
    regressions = report.pop("regression_rows")
    _write_json(out_dir / "report.json", report)
    _write_json(out_dir / "observation_metrics.json", {"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]})
    _write_json(out_dir / "latency_live.json", report["metrics"])
    _write_json(out_dir / "answer_hygiene_live.json", report["answer_hygiene_live"])
    _write_json(out_dir / "rollback_verification.json", report["rollback_verification"])
    _write_json(out_dir / "redaction_scan.json", report["redaction_scan"])
    _write_jsonl(out_dir / "candidate_vs_control_live.jsonl", rows)
    _write_jsonl(out_dir / "regressions.jsonl", regressions)
    lines = [
        "# BM25 location-locked canary observation",
        "",
        f"Decision: `{report['decision']}`",
        "",
        f"Observation mode: `{report['observation_mode']}`",
        "",
        "- Production default remains `bm25_safe_router`.",
        "- Candidate remains `bm25_validity_location_locked_candidate`.",
        "- This artifact is not default-promotion evidence.",
        "",
        "## Metrics",
        "",
    ]
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Checks", ""])
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "canary_observation_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    report["observed_rows"] = rows
    report["regression_rows"] = regressions


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--readiness-report", type=Path, default=DEFAULT_READINESS_REPORT)
    parser.add_argument("--comparison-rows", type=Path, default=DEFAULT_COMPARISON_ROWS)
    parser.add_argument("--observation-log", type=Path)
    parser.add_argument("--rollback-log", type=Path)
    parser.add_argument("--target-percent", type=float, default=DEFAULT_TARGET_PERCENT)
    parser.add_argument("--minimum-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-candidate-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-control-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-observation-minutes", type=float, default=30.0)
    parser.add_argument("--observation-minutes", type=float, default=0.0)
    parser.add_argument("--max-distribution-delta-percent", type=float, default=1.5)
    parser.add_argument("--max-p95-control-ratio", type=float, default=1.25)
    parser.add_argument("--max-p99-control-ratio", type=float, default=1.5)
    parser.add_argument("--ci", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    output_scan = _enhanced_redaction_scan([args.out_dir])
    combined_scan = {
        **report["redaction_scan"],
        "output_scan": output_scan,
        "passed": bool(report["redaction_scan"].get("passed")) and bool(output_scan.get("passed")),
        "scanned_files": int(report["redaction_scan"].get("scanned_files") or 0) + int(output_scan.get("scanned_files") or 0),
        "failures": list(report["redaction_scan"].get("failures") or []) + list(output_scan.get("failures") or []),
    }
    report["redaction_scan"] = combined_scan
    if not combined_scan["passed"]:
        report["checks"]["redaction_scan_pass"] = False
        report["decision"] = DECISION_BLOCKED
    write_artifacts(args.out_dir, report)
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid decision: {report['decision']}")
    if args.ci and report["decision"] != DECISION_PASS:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
