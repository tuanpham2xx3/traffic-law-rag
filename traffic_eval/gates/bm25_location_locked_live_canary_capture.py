"""Phase 20 live controlled-canary capture gate for the BM25 location lock."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any, Mapping

from traffic_eval.gates import bm25_location_locked_canary_observation_gate as observation_gate
from traffic_eval.gates.bm25_location_locked_canary_gate import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    git_value,
    scan_artifacts,
)


CAMPAIGN = "bm25_location_locked_live_canary_capture"
DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_location_locked_live_canary_capture")
DEFAULT_PHASE18_DIRNAME = "phase18_observation"

DECISION_OBSERVED = "phase20_live_canary_capture_observed"
DECISION_WAITING = "phase20_live_canary_capture_waiting_for_live_logs"
DECISION_INVALID = "phase20_live_canary_capture_invalid"
DECISION_ROLLBACK = "phase20_live_canary_capture_rollback_required"
VALID_DECISIONS = {DECISION_OBSERVED, DECISION_WAITING, DECISION_INVALID, DECISION_ROLLBACK}


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def _load_jsonl(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _copy_if_present(source: Path | None, destination: Path) -> str | None:
    if source is None or not source.exists():
        return None
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return str(destination)


def _phase18_args(args: argparse.Namespace, phase18_dir: Path) -> list[str]:
    command = [
        "--out-dir",
        str(phase18_dir),
        "--readiness-report",
        str(args.readiness_report),
        "--comparison-rows",
        str(args.comparison_rows),
        "--target-percent",
        str(args.target_percent),
        "--minimum-eligible-requests",
        str(args.minimum_eligible_requests),
        "--minimum-candidate-eligible-requests",
        str(args.minimum_candidate_eligible_requests),
        "--minimum-control-eligible-requests",
        str(args.minimum_control_eligible_requests),
        "--minimum-observation-minutes",
        str(args.minimum_observation_minutes),
        "--max-distribution-delta-percent",
        str(args.max_distribution_delta_percent),
        "--max-p95-control-ratio",
        str(args.max_p95_control_ratio),
        "--max-p99-control-ratio",
        str(args.max_p99_control_ratio),
    ]
    if args.live_observation_log is not None:
        command.extend(["--observation-log", str(args.live_observation_log)])
    if args.live_rollback_log is not None:
        command.extend(["--rollback-log", str(args.live_rollback_log)])
    return command


def _duplicates(rows: list[Mapping[str, Any]], field: str) -> list[str]:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for row in rows:
        value = str(row.get(field) or "")
        if not value:
            continue
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    return sorted(duplicates)


def _load_rollback_window(path: Path | None) -> str | None:
    if path is None or not path.exists() or path.suffix.casefold() != ".json":
        return None
    payload = _load_json(path)
    value = payload.get("observation_window_id")
    return str(value) if isinstance(value, str) and value.strip() else None


def validate_router_access_log(
    *,
    observation_rows: list[dict[str, Any]],
    router_rows: list[dict[str, Any]],
    rollback_window_id: str | None,
) -> dict[str, Any]:
    if not observation_rows or not router_rows:
        return {
            "passed": False,
            "failures": [{"reason": "missing_live_observation_or_router_access_log", "request_id": ""}],
            "observation_row_count": len(observation_rows),
            "router_row_count": len(router_rows),
            "matched_request_count": 0,
            "observation_window_ids": [],
            "router_window_ids": [],
            "rollback_window_id": rollback_window_id,
        }
    failures: list[dict[str, str]] = []
    observation_duplicates = _duplicates(observation_rows, "request_id")
    router_duplicates = _duplicates(router_rows, "request_id")
    query_duplicates = _duplicates(observation_rows, "query_sha256")
    if observation_duplicates:
        failures.append({"reason": "duplicate_observation_request_id", "request_id": ",".join(observation_duplicates)})
    if router_duplicates:
        failures.append({"reason": "duplicate_router_request_id", "request_id": ",".join(router_duplicates)})
    if query_duplicates:
        failures.append({"reason": "duplicate_observation_query_sha256", "request_id": ",".join(query_duplicates)})
    router_by_id = {str(row.get("request_id")): row for row in router_rows if row.get("request_id")}
    observation_window_ids = {str(row.get("observation_window_id")) for row in observation_rows if row.get("observation_window_id")}
    router_window_ids = {str(row.get("observation_window_id")) for row in router_rows if row.get("observation_window_id")}
    if len(observation_window_ids) != 1:
        failures.append({"reason": "observation_window_not_unique", "request_id": ""})
    if len(router_window_ids) != 1:
        failures.append({"reason": "router_window_not_unique", "request_id": ""})
    if rollback_window_id and observation_window_ids and rollback_window_id not in observation_window_ids:
        failures.append({"reason": "rollback_window_mismatch", "request_id": ""})
    for row in router_rows:
        request_id = str(row.get("request_id") or "")
        required = {
            "evidence_source": row.get("evidence_source") == "live_canary_router_access_log",
            "runtime_answer_observed": row.get("runtime_answer_observed") is True,
            "production_default_retriever": row.get("production_default_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_retriever": row.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        }
        for name, passed in required.items():
            if not passed:
                failures.append({"reason": f"router_{name}_failed", "request_id": request_id})
    for observed in observation_rows:
        request_id = str(observed.get("request_id") or "")
        router = router_by_id.get(request_id)
        if router is None:
            failures.append({"reason": "missing_router_match", "request_id": request_id})
            continue
        for field in (
            "observation_window_id",
            "served_variant",
            "served_retriever",
            "subject_sha256",
            "config_fingerprint",
            "bucket",
            "assignment_reason",
        ):
            if observed.get(field) != router.get(field):
                failures.append({"reason": f"router_join_{field}_mismatch", "request_id": request_id})
    return {
        "passed": not failures and bool(observation_rows) and bool(router_rows),
        "failures": failures,
        "observation_row_count": len(observation_rows),
        "router_row_count": len(router_rows),
        "matched_request_count": len({str(row.get("request_id")) for row in observation_rows if str(row.get("request_id")) in router_by_id}),
        "observation_window_ids": sorted(observation_window_ids),
        "router_window_ids": sorted(router_window_ids),
        "rollback_window_id": rollback_window_id,
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    out_dir = args.out_dir
    phase18_dir = out_dir / DEFAULT_PHASE18_DIRNAME
    out_dir.mkdir(parents=True, exist_ok=True)

    live_inputs_present = args.live_observation_log is not None and args.live_rollback_log is not None
    observation_exit = observation_gate.main(_phase18_args(args, phase18_dir))
    phase18_report = _load_json(phase18_dir / "report.json")
    checks = dict(phase18_report.get("checks") or {})
    metrics = dict(phase18_report.get("metrics") or {})
    scope = dict(phase18_report.get("scope") or {})

    copied_observation = (
        _copy_if_present(phase18_dir / "candidate_vs_control_live.jsonl", out_dir / "live_observation.jsonl")
        if args.live_observation_log is not None
        else None
    )
    copied_rollback = _copy_if_present(args.live_rollback_log, out_dir / "rollback_log.json")
    copied_router = _copy_if_present(args.router_access_log, out_dir / "router_access_log.jsonl")
    _write_json(out_dir / "phase18_report.json", phase18_report)
    observation_rows = _load_jsonl(phase18_dir / "candidate_vs_control_live.jsonl") if args.live_observation_log is not None else []
    router_rows = _load_jsonl(args.router_access_log)
    router_evidence = validate_router_access_log(
        observation_rows=observation_rows,
        router_rows=router_rows,
        rollback_window_id=_load_rollback_window(args.live_rollback_log),
    )

    candidate_count = int(metrics.get("candidate_served_count") or 0)
    control_count = int(metrics.get("control_served_count") or 0)
    live_candidate_count = candidate_count if args.live_observation_log is not None else 0
    live_control_count = control_count if args.live_observation_log is not None else 0
    phase20_checks = {
        "live_inputs_present": live_inputs_present,
        "phase18_gate_passed": phase18_report.get("decision") == observation_gate.DECISION_PASS,
        "phase18_observation_mode_live": phase18_report.get("observation_mode") == "live_sanitized",
        "live_canary_started": phase18_report.get("live_canary_started") is True,
        "candidate_rows_present": live_candidate_count > 0,
        "control_rows_present": live_control_count > 0,
        "candidate_route_exact": scope.get("candidate_retriever") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "default_not_promoted": scope.get("production_default_changed") is False,
        "default_retriever_safe": scope.get("default_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_retriever_safe": scope.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "phase18_redaction_pass": checks.get("redaction_scan_pass") is True,
        "phase18_schema_valid": checks.get("live_schema_valid") is True,
        "phase18_live_rollback_pass": checks.get("live_rollback_log_pass") is True,
        "phase18_no_default_promotion_evidence": phase18_report.get("default_promotion_evidence") is False,
        "router_access_log_present": args.router_access_log is not None and args.router_access_log.exists(),
        "router_access_join_pass": router_evidence.get("passed") is True,
        "router_access_log_redaction_pass": scan_artifacts([args.router_access_log]).get("passed") is True
        if args.router_access_log is not None and args.router_access_log.exists()
        else False,
    }

    if not live_inputs_present or not phase20_checks["router_access_log_present"] or phase18_report.get("decision") == observation_gate.DECISION_INCOMPLETE:
        decision = DECISION_WAITING
    elif phase18_report.get("decision") == observation_gate.DECISION_ROLLBACK:
        decision = DECISION_ROLLBACK
    elif all(phase20_checks.values()):
        decision = DECISION_OBSERVED
    else:
        decision = DECISION_INVALID

    redaction_scan = scan_artifacts([out_dir])
    if not redaction_scan.get("passed"):
        decision = DECISION_INVALID
        phase20_checks["phase20_output_redaction_pass"] = False
    else:
        phase20_checks["phase20_output_redaction_pass"] = True

    return {
        "campaign": CAMPAIGN,
        "decision": decision,
        "git": {"commit": git_value("rev-parse", "HEAD"), "branch": git_value("rev-parse", "--abbrev-ref", "HEAD")},
        "scope": {
            "target_percent": args.target_percent,
            "candidate_retriever": RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
            "default_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "production_default_changed": False,
            "hybrid_vector_status": "design_only",
        },
        "checks": phase20_checks,
        "metrics": {
            "candidate_served_count": live_candidate_count,
            "control_served_count": live_control_count,
            "eligible_requests": metrics.get("eligible_requests"),
            "observation_minutes": metrics.get("observation_minutes"),
            "actual_candidate_percent": metrics.get("actual_candidate_percent"),
            "phase18_candidate_served_count": candidate_count,
            "phase18_control_served_count": control_count,
            "phase18_decision": phase18_report.get("decision"),
            "phase18_exit_code": observation_exit,
        },
        "source_artifacts": {
            "readiness_report": str(args.readiness_report),
            "comparison_rows": str(args.comparison_rows),
            "live_observation_log": str(args.live_observation_log) if args.live_observation_log else None,
            "live_rollback_log": str(args.live_rollback_log) if args.live_rollback_log else None,
        },
        "output_artifacts": {
            "phase18_dir": str(phase18_dir),
            "phase18_report": str(out_dir / "phase18_report.json"),
            "live_observation": copied_observation,
            "rollback_log": copied_rollback,
            "router_access_log": copied_router,
        },
        "router_evidence": router_evidence,
        "redaction_scan": redaction_scan,
        "notes": [
            "Phase 20 does not synthesize or replay live traffic.",
            "A pass requires Phase 18 to pass with observation_mode=live_sanitized.",
            "Production default remains bm25_safe_router.",
        ],
    }


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "report.json", report)
    _write_json(out_dir / "capture_metrics.json", {"decision": report["decision"], "checks": report["checks"], "metrics": report["metrics"]})
    lines = [
        "# BM25 location-locked live canary capture",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Production default remains `bm25_safe_router`.",
        "- Candidate remains `bm25_validity_location_locked_candidate`.",
        "- Hybrid/vector retrieval remains design-only.",
        "- This gate does not synthesize live evidence.",
        "",
        "## Metrics",
        "",
    ]
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Checks", ""])
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    (out_dir / "capture_summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--readiness-report", type=Path, default=observation_gate.DEFAULT_READINESS_REPORT)
    parser.add_argument("--comparison-rows", type=Path, default=observation_gate.DEFAULT_COMPARISON_ROWS)
    parser.add_argument("--live-observation-log", type=Path)
    parser.add_argument("--live-rollback-log", type=Path)
    parser.add_argument("--router-access-log", type=Path)
    parser.add_argument("--target-percent", type=float, default=observation_gate.DEFAULT_TARGET_PERCENT)
    parser.add_argument("--minimum-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-candidate-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-control-eligible-requests", type=int, default=100)
    parser.add_argument("--minimum-observation-minutes", type=float, default=30.0)
    parser.add_argument("--max-distribution-delta-percent", type=float, default=1.5)
    parser.add_argument("--max-p95-control-ratio", type=float, default=1.25)
    parser.add_argument("--max-p99-control-ratio", type=float, default=1.5)
    parser.add_argument("--ci", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid decision: {report['decision']}")
    if args.ci and report["decision"] != DECISION_OBSERVED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
