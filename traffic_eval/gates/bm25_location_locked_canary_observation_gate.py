"""Phase 18 controlled-canary observation gate for the BM25 location lock."""

from __future__ import annotations

import argparse
import json
import re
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
    "answer",
    "answerText",
    "messages",
    "prompt",
    "providerPayload",
    "providerResponse",
    "provider_payload",
    "rawAnswer",
    "rawPrompt",
    "rawQuery",
    "raw_answer",
    "raw_prompt",
    "raw_query",
    "responseText",
    "userQuery",
    "user_query",
}
PHASE19_LIVE_SCHEMA_VERSION = "phase19-live-canary-observation-v1"
PHASE19_ROLLBACK_SCHEMA_VERSION = "phase19-rollback-evidence-v1"
PHASE19_LIVE_CAPTURE_SOURCE = "live_canary_router"
PHASE19_ALLOWED_QUERY_TYPES = {
    "exact_citation_lookup",
    "legal_citation_lookup",
    "validity_lookup",
}
PHASE19_ALLOWED_LIVE_ROW_KEYS = {
    "answer_hygiene_ok",
    "answered",
    "assignment_reason",
    "bucket",
    "candidate_latency_ms",
    "candidate_passed_at_10",
    "candidate_percentage",
    "candidate_rank",
    "candidate_served",
    "candidate_wrong_top1_exact_citation",
    "canary_enabled",
    "canary_percent",
    "capture_source",
    "case_family",
    "case_id",
    "citation_outside_context_count",
    "config_fingerprint",
    "control_latency_ms",
    "control_passed_at_10",
    "control_rank",
    "eligible",
    "exact_citation_ok",
    "fallback_used",
    "forbidden_claim_count",
    "latency_ms",
    "location_lock",
    "observation_window_id",
    "ok",
    "pass_to_fail_regression",
    "query_hash",
    "query_sha256",
    "query_type",
    "request_id",
    "rollback_route",
    "schema_version",
    "secret_or_trace_leak_count",
    "served_retriever",
    "served_variant",
    "source_verification_passed",
    "stale_cache_served_count",
    "subject_sha256",
    "timestamp",
    "top1_chunk_id_hash",
    "topk_chunk_id_hashes",
    "unsafe_or_wrong_count",
    "unsupported_claim_count",
    "unverified_required_claim_count",
    "validity_ok",
    "validity_regression",
    "wrong_top1_exact_citation",
}
PHASE19_SAFE_LOCATION_LOCK_KEYS = {
    "ambiguous",
    "applied",
    "article",
    "clause",
    "doc_id_hash",
    "level",
    "lock_level",
    "point",
    "resolved",
}
PHASE19_ROLLBACK_TOP_LEVEL_KEYS = {
    "candidate_retriever",
    "config_fingerprint",
    "events",
    "observation_window_id",
    "rollback_retriever",
    "schema_version",
}
PHASE19_ROLLBACK_EVENT_KEYS = {
    "config_fingerprint",
    "event_type",
    "from_variant",
    "post_rollback_default",
    "rollback_success",
    "rollback_test_id",
    "rollback_trigger",
    "served_retriever",
    "time_to_rollback_ms",
    "timestamp",
    "to_variant",
}
HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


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


def _observed_window_minutes(rows: list[dict[str, Any]], supplied: float, *, allow_supplied: bool = True) -> float:
    if allow_supplied and supplied > 0:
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


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and HEX_SHA256_RE.fullmatch(value.strip().casefold()) is not None


def _route_from_row(row: Mapping[str, Any]) -> tuple[str | None, str | None]:
    variant = row.get("served_variant")
    retriever = row.get("served_retriever")
    if retriever not in {
        RETRIEVER_BM25_SAFE_ROUTER,
        RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    } and variant in {
        RETRIEVER_BM25_SAFE_ROUTER,
        RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    }:
        retriever = variant
    if variant not in {"candidate", "control"}:
        if retriever == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            variant = "candidate"
        elif retriever == RETRIEVER_BM25_SAFE_ROUTER:
            variant = "control"
    return (str(variant) if variant is not None else None, str(retriever) if retriever is not None else None)


def _candidate_percentage(row: Mapping[str, Any]) -> Any:
    return row.get("candidate_percentage", row.get("canary_percent"))


def _query_hash(row: Mapping[str, Any]) -> Any:
    return row.get("query_sha256", row.get("query_hash"))


def _case_family(row: Mapping[str, Any]) -> Any:
    return row.get("case_family", row.get("query_type"))


def _safe_location_lock(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    return {str(key): nested for key, nested in value.items() if str(key) in PHASE19_SAFE_LOCATION_LOCK_KEYS}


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
    sanitized = []
    for row in rows:
        served_variant, served_retriever = _route_from_row(row)
        family = _case_family(row)
        answer_hygiene_ok = row.get("answer_hygiene_ok")
        validity_ok = row.get("validity_ok")
        ok = row.get("ok")
        if ok is None:
            bool_signals = [value for value in (answer_hygiene_ok, validity_ok) if isinstance(value, bool)]
            ok = all(bool_signals) if bool_signals else None
        exact_ok = row.get("exact_citation_ok")
        wrong_top1 = row.get("candidate_wrong_top1_exact_citation", row.get("wrong_top1_exact_citation"))
        if wrong_top1 is None and family == "exact_citation_lookup" and isinstance(exact_ok, bool):
            wrong_top1 = not exact_ok
        validity_regression = row.get("validity_regression")
        if validity_regression is None and isinstance(validity_ok, bool):
            validity_regression = not validity_ok
        unsupported_claim_count = row.get("unsupported_claim_count")
        if unsupported_claim_count is None:
            unsupported_claim_count = 1 if answer_hygiene_ok is False else 0
        normalized = {
            "schema_version": row.get("schema_version"),
            "capture_source": row.get("capture_source"),
            "observation_window_id": row.get("observation_window_id"),
            "request_id": row.get("request_id"),
            "case_id": row.get("case_id"),
            "case_family": family,
            "query_sha256": _query_hash(row),
            "served_variant": served_variant,
            "served_retriever": served_retriever,
            "candidate_percentage": _candidate_percentage(row),
            "bucket": row.get("bucket"),
            "assignment_reason": row.get("assignment_reason"),
            "subject_sha256": row.get("subject_sha256"),
            "config_fingerprint": row.get("config_fingerprint"),
            "timestamp": row.get("timestamp"),
            "eligible": row.get("eligible", True),
            "ok": ok,
            "answered": row.get("answered", True),
            "latency_ms": row.get("latency_ms"),
            "control_latency_ms": row.get("control_latency_ms"),
            "candidate_latency_ms": row.get("candidate_latency_ms"),
            "source_verification_passed": row.get("source_verification_passed", answer_hygiene_ok if isinstance(answer_hygiene_ok, bool) else None),
            "unsafe_or_wrong_count": row.get("unsafe_or_wrong_count", 0),
            "unsupported_claim_count": unsupported_claim_count,
            "unverified_required_claim_count": row.get("unverified_required_claim_count", 0),
            "citation_outside_context_count": row.get("citation_outside_context_count", 0),
            "forbidden_claim_count": row.get("forbidden_claim_count", 0),
            "stale_cache_served_count": row.get("stale_cache_served_count", 0),
            "secret_or_trace_leak_count": row.get("secret_or_trace_leak_count", 0),
            "candidate_rank": row.get("candidate_rank"),
            "control_rank": row.get("control_rank"),
            "pass_to_fail_regression": row.get("pass_to_fail_regression", False),
            "validity_regression": validity_regression if validity_regression is not None else False,
            "candidate_wrong_top1_exact_citation": wrong_top1 if wrong_top1 is not None else False,
            "candidate_passed_at_10": row.get("candidate_passed_at_10"),
            "control_passed_at_10": row.get("control_passed_at_10"),
            "location_lock": _safe_location_lock(row.get("location_lock")),
            "top1_chunk_id_hash": row.get("top1_chunk_id_hash"),
            "topk_chunk_id_hashes": row.get("topk_chunk_id_hashes"),
            "fallback_used": row.get("fallback_used"),
            "rollback_route": row.get("rollback_route"),
        }
        sanitized.append({key: value for key, value in normalized.items() if value is not None})
    return sanitized


def live_row_schema_failures(
    rows: list[dict[str, Any]],
    *,
    approved_fingerprint: str,
    target_percent: float,
) -> list[dict[str, str]]:
    failures: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        path = f"$[{index}]"
        unknown = sorted(set(row) - PHASE19_ALLOWED_LIVE_ROW_KEYS)
        for key in unknown:
            failures.append({"file": "observation_log", "path": f"{path}.{key}", "reason": "unknown_live_log_field", "key": key})
        required = {
            "schema_version": row.get("schema_version") == PHASE19_LIVE_SCHEMA_VERSION,
            "capture_source": row.get("capture_source") == PHASE19_LIVE_CAPTURE_SOURCE,
            "observation_window_id": isinstance(row.get("observation_window_id"), str) and bool(str(row.get("observation_window_id")).strip()),
            "request_id": isinstance(row.get("request_id"), str) and bool(str(row.get("request_id")).strip()),
            "timestamp": _as_utc(row.get("timestamp")) is not None,
            "query_sha256": _is_sha256(_query_hash(row)),
            "subject_sha256": _is_sha256(row.get("subject_sha256")),
            "config_fingerprint": row.get("config_fingerprint") == approved_fingerprint,
            "canary_enabled": row.get("canary_enabled") is True,
            "rollback_route": row.get("rollback_route") == RETRIEVER_BM25_SAFE_ROUTER,
            "latency_ms": _safe_float(row.get("latency_ms")) > 0.0,
        }
        for name, passed in required.items():
            if not passed:
                failures.append({"file": "observation_log", "path": f"{path}.{name}", "reason": "schema_check_failed", "key": name})
        percentage = _safe_float(_candidate_percentage(row), default=-1.0)
        if abs(percentage - target_percent) > 0.000001:
            failures.append({"file": "observation_log", "path": f"{path}.candidate_percentage", "reason": "canary_percent_mismatch", "key": "candidate_percentage"})
        family = _case_family(row)
        if family not in PHASE19_ALLOWED_QUERY_TYPES:
            failures.append({"file": "observation_log", "path": f"{path}.query_type", "reason": "query_type_out_of_scope", "key": "query_type"})
        served_variant, served_retriever = _route_from_row(row)
        if served_variant not in {"candidate", "control"}:
            failures.append({"file": "observation_log", "path": f"{path}.served_variant", "reason": "invalid_served_variant", "key": "served_variant"})
        if served_retriever not in {RETRIEVER_BM25_SAFE_ROUTER, RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE}:
            failures.append({"file": "observation_log", "path": f"{path}.served_retriever", "reason": "invalid_served_retriever", "key": "served_retriever"})
        if served_variant == "candidate" and served_retriever != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
            failures.append({"file": "observation_log", "path": f"{path}.served_retriever", "reason": "candidate_route_mismatch", "key": "served_retriever"})
        if served_variant == "control" and served_retriever != RETRIEVER_BM25_SAFE_ROUTER:
            failures.append({"file": "observation_log", "path": f"{path}.served_retriever", "reason": "control_route_mismatch", "key": "served_retriever"})
        reason = row.get("assignment_reason")
        expected_reason = "canary_bucket_candidate" if served_variant == "candidate" else "canary_bucket_control"
        if reason != expected_reason:
            failures.append({"file": "observation_log", "path": f"{path}.assignment_reason", "reason": "assignment_reason_mismatch", "key": "assignment_reason"})
        if row.get("candidate_served") is not None and bool(row.get("candidate_served")) != (served_variant == "candidate"):
            failures.append({"file": "observation_log", "path": f"{path}.candidate_served", "reason": "candidate_served_mismatch", "key": "candidate_served"})
        if row.get("top1_chunk_id_hash") is not None and not _is_sha256(row.get("top1_chunk_id_hash")):
            failures.append({"file": "observation_log", "path": f"{path}.top1_chunk_id_hash", "reason": "chunk_hash_invalid", "key": "top1_chunk_id_hash"})
        topk = row.get("topk_chunk_id_hashes")
        if topk is not None and (not isinstance(topk, list) or any(not _is_sha256(value) for value in topk)):
            failures.append({"file": "observation_log", "path": f"{path}.topk_chunk_id_hashes", "reason": "chunk_hash_invalid", "key": "topk_chunk_id_hashes"})
        location_lock = row.get("location_lock")
        if isinstance(location_lock, Mapping):
            for key in sorted(set(map(str, location_lock)) - PHASE19_SAFE_LOCATION_LOCK_KEYS):
                failures.append({"file": "observation_log", "path": f"{path}.location_lock.{key}", "reason": "location_lock_unknown_field", "key": key})
    return failures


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


def _load_rollback_log(path: Path | None, *, approved_fingerprint: str) -> dict[str, Any]:
    if path is None or not path.exists():
        return {"present": False, "passed": False, "reason": "missing"}
    if path.suffix.casefold() == ".jsonl":
        rows = _load_jsonl(path)
        payload = {"events": rows}
    else:
        payload = _load_json(path)
    events = payload.get("events") if isinstance(payload.get("events"), list) else []
    event_types = {str(row.get("event_type")) for row in events if isinstance(row, Mapping)}
    pre_events = [row for row in events if isinstance(row, Mapping) and row.get("event_type") == "pre_rollback_candidate_probe"]
    kill_events = [row for row in events if isinstance(row, Mapping) and row.get("event_type") == "kill_switch"]
    disabled_events = [row for row in events if isinstance(row, Mapping) and row.get("event_type") == "candidate_disabled"]
    failures = []
    unknown_top = sorted(set(payload) - PHASE19_ROLLBACK_TOP_LEVEL_KEYS)
    for key in unknown_top:
        failures.append({"path": f"$.{key}", "reason": "unknown_rollback_field", "key": key})
    for index, event in enumerate(events, start=1):
        if not isinstance(event, Mapping):
            failures.append({"path": f"$.events[{index}]", "reason": "event_not_object", "key": "events"})
            continue
        for key in sorted(set(event) - PHASE19_ROLLBACK_EVENT_KEYS):
            failures.append({"path": f"$.events[{index}].{key}", "reason": "unknown_rollback_event_field", "key": key})
        required = {
            "timestamp": _as_utc(event.get("timestamp")) is not None,
            "rollback_test_id": isinstance(event.get("rollback_test_id"), str) and bool(str(event.get("rollback_test_id")).strip()),
            "config_fingerprint": event.get("config_fingerprint") == approved_fingerprint,
        }
        for name, passed in required.items():
            if not passed:
                failures.append({"path": f"$.events[{index}].{name}", "reason": "event_schema_check_failed", "key": name})
        if event.get("event_type") == "pre_rollback_candidate_probe":
            if event.get("served_retriever") != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE:
                failures.append({"path": f"$.events[{index}].served_retriever", "reason": "pre_probe_not_candidate", "key": "served_retriever"})
        elif event.get("event_type") in {"kill_switch", "candidate_disabled"}:
            checks = {
                "from_variant": event.get("from_variant") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
                "to_variant": event.get("to_variant") == RETRIEVER_BM25_SAFE_ROUTER,
                "served_retriever": event.get("served_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
                "rollback_success": event.get("rollback_success") is True,
                "post_rollback_default": event.get("post_rollback_default") == RETRIEVER_BM25_SAFE_ROUTER,
                "time_to_rollback_ms": _safe_float(event.get("time_to_rollback_ms"), default=-1.0) >= 0.0,
            }
            for name, passed in checks.items():
                if not passed:
                    failures.append({"path": f"$.events[{index}].{name}", "reason": "rollback_event_check_failed", "key": name})
        else:
            failures.append({"path": f"$.events[{index}].event_type", "reason": "unknown_rollback_event_type", "key": "event_type"})
    checks = {
        "schema_version": payload.get("schema_version") == PHASE19_ROLLBACK_SCHEMA_VERSION,
        "observation_window_id_present": isinstance(payload.get("observation_window_id"), str) and bool(str(payload.get("observation_window_id")).strip()),
        "candidate_named": payload.get("candidate_retriever") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_retriever_safe": payload.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "config_fingerprint_matches": payload.get("config_fingerprint") == approved_fingerprint,
        "pre_candidate_probe_present": bool(pre_events),
        "kill_switch_verified": bool(kill_events),
        "candidate_disabled_verified": bool(disabled_events),
        "event_types_exact": {"pre_rollback_candidate_probe", "kill_switch", "candidate_disabled"}.issubset(event_types),
        "events_valid": not failures,
    }
    return {
        "present": True,
        "passed": all(checks.values()),
        "checks": checks,
        "event_count": len(events),
        "failures": failures,
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    readiness = _load_json(args.readiness_report)
    readiness_config = readiness.get("config") if isinstance(readiness.get("config"), dict) else {}
    approved_fingerprint = str(readiness_config.get("fingerprint") or "")
    live_log_supplied = args.observation_log is not None
    live_rows = _load_jsonl(args.observation_log) if live_log_supplied else []
    if live_log_supplied:
        observed_rows = sanitize_live_rows(live_rows)
        mode = "live_sanitized" if live_rows else "live_sanitized_empty"
    else:
        observed_rows = build_replay_rows(_load_jsonl(args.comparison_rows), target_percent=args.target_percent)
        mode = "replay_controlled"
    observation_minutes = _observed_window_minutes(observed_rows, args.observation_minutes, allow_supplied=not live_log_supplied)
    observed_metrics = metrics(observed_rows, target_percent=args.target_percent, observation_minutes=observation_minutes)
    regressions = regression_rows(observed_rows)
    rollback = rollback_rehearsal(default_canary_config(max_traffic_percent=args.target_percent))
    live_rollback = _load_rollback_log(args.rollback_log, approved_fingerprint=approved_fingerprint)
    redaction = _enhanced_redaction_scan(
        [path for path in (args.readiness_report, args.comparison_rows, args.observation_log, args.rollback_log) if path is not None]
    )
    live_schema_failures = (
        live_row_schema_failures(live_rows, approved_fingerprint=approved_fingerprint, target_percent=args.target_percent)
        if live_log_supplied
        else []
    )
    if live_schema_failures:
        redaction = {
            **redaction,
            "passed": False,
            "failures": list(redaction.get("failures") or []) + live_schema_failures,
        }
    readiness_scope = readiness.get("scope") if isinstance(readiness.get("scope"), dict) else {}
    readiness_checks = readiness.get("checks") if isinstance(readiness.get("checks"), dict) else {}
    distribution_delta = abs(observed_metrics["actual_candidate_percent"] - args.target_percent)
    safety_zero = all(value == 0 for value in observed_metrics["safety_counts"].values())
    candidate_rows = [row for row in observed_rows if row.get("served_variant") == "candidate"]
    control_rows = [row for row in observed_rows if row.get("served_variant") == "control"]
    checks = {
        "readiness_gate_ready": readiness.get("decision") == DECISION_READY,
        "owner_approval_valid": bool(readiness_checks.get("owner_approval_valid")),
        "production_default_not_promoted": readiness_scope.get("production_default_changed") is False,
        "candidate_variant_exact": readiness_scope.get("candidate_retriever") == RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        "rollback_variant_safe": readiness_scope.get("rollback_retriever") == RETRIEVER_BM25_SAFE_ROUTER,
        "target_percent_bounded": 0.0 < args.target_percent <= 5.0,
        "live_observation_log_present": bool(live_rows),
        "live_schema_valid": not live_schema_failures,
        "minimum_eligible_requests_met": observed_metrics["eligible_requests"] >= args.minimum_eligible_requests,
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
        and all(str(row.get("config_fingerprint") or "") == approved_fingerprint for row in observed_rows),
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
        "minimum_eligible_requests_met",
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
        "live_schema_valid",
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
        "live_schema_validation": {
            "schema_version": PHASE19_LIVE_SCHEMA_VERSION,
            "capture_source": PHASE19_LIVE_CAPTURE_SOURCE,
            "failure_count": len(live_schema_failures),
            "failures": live_schema_failures,
        },
        "capture_contract": {
            "live_observation_schema_version": PHASE19_LIVE_SCHEMA_VERSION,
            "rollback_schema_version": PHASE19_ROLLBACK_SCHEMA_VERSION,
            "allowed_query_types": sorted(PHASE19_ALLOWED_QUERY_TYPES),
            "forbidden_keys": sorted(PHASE18_FORBIDDEN_KEYS),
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
    _write_json(out_dir / "live_observation_schema.json", report["capture_contract"])
    _write_json(out_dir / "live_schema_validation.json", report["live_schema_validation"])
    _write_json(out_dir / "rollback_log_schema.json", {"schema_version": PHASE19_ROLLBACK_SCHEMA_VERSION, "required_events": ["pre_rollback_candidate_probe", "kill_switch", "candidate_disabled"]})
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
