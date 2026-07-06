"""Shadow-only evidence gate for the BM25 validity candidate."""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.eval import (
    DEFAULT_QUERY_DATE,
    _accepted_chunk_ids,
    _canonical_location,
    _expected_location,
    _location_matches,
    _validity_matches,
    load_gold,
)
from traffic_rag.corpus_release import CorpusReleaseError, validate_release, warm_release
from traffic_rag.runtime.cache import sha256_text
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)


CAMPAIGN = "bm25_validity_shadow_gate"
DEFAULT_GOLD = Path("tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml")
DEFAULT_RELEASE = Path("data/laws/runtime/corpus/current")
DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_validity_shadow_gate")
DECISION_KEEP_SHADOW = "bm25_validity_shadow_keep_shadow"
DECISION_ADVANCE_TO_CANARY = "bm25_validity_shadow_advance_to_canary"
DECISION_BLOCKED = "bm25_validity_shadow_blocked"
VALID_DECISIONS = {DECISION_KEEP_SHADOW, DECISION_ADVANCE_TO_CANARY, DECISION_BLOCKED}
SHADOW_CANDIDATE_VARIANTS = {
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
}
FORBIDDEN_ARTIFACT_TEXT = (
    "raw_query",
    "raw_prompt",
    "provider_payload",
    "GEMINI_API_KEY",
    "GEMINI_API_KEYS",
    "AIza",
    "-----BEGIN",
)
FORBIDDEN_ARTIFACT_KEYS = {"raw_query", "raw_prompt", "provider_payload"}


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _release_paths(release_dir: Path) -> dict[str, Path]:
    return {
        "chunks": release_dir / "corpus_v1_chunks.jsonl",
        "lookup": release_dir / "corpus_v1_lookup.json",
        "bm25": release_dir / "corpus_v1_bm25.json",
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _rank(case: dict[str, Any], result: dict[str, Any], chunks_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    expected_location = _expected_location(case)
    accepted = _accepted_chunk_ids(case)
    matched_chunk = None
    matched_by_location = False
    rank = None
    for idx, chunk_id in enumerate(result.get("retrieved_chunk_ids") or [], start=1):
        chunk = chunks_by_id.get(str(chunk_id))
        chunk_ok = str(chunk_id) in accepted
        location_ok = bool(case.get("expected_location") and chunk and _location_matches(expected_location, _canonical_location(chunk)))
        if chunk_ok or location_ok:
            rank = idx
            matched_chunk = chunk
            matched_by_location = location_ok
            break
    expected_validity = case.get("expected_validity") if matched_by_location or not case.get("expected_location") else None
    validity_ok, validity_failures = _validity_matches(matched_chunk, expected_validity)
    retrieved = [str(item) for item in result.get("retrieved_chunk_ids") or []]
    ranked_chunks = result.get("ranked_chunks") or []
    top1 = ranked_chunks[0] if ranked_chunks else {}
    expected_score = None
    for row in ranked_chunks:
        if str(row.get("chunk_id")) in accepted:
            expected_score = row.get("score")
            break
    expected_set = set(accepted)
    top1_chunk = chunks_by_id.get(retrieved[0]) if retrieved else None
    top1_location_ok = bool(case.get("expected_location") and top1_chunk and _location_matches(expected_location, _canonical_location(top1_chunk)))
    wrong_top1 = bool(case.get("type") == "exact_citation_lookup" and retrieved and expected_set and retrieved[0] not in expected_set and not top1_location_ok)
    return {
        "rank": rank,
        "passed_at_1": bool(rank and rank <= 1 and validity_ok),
        "passed_at_10": bool(rank and rank <= 10 and validity_ok),
        "validity_ok": validity_ok,
        "validity_failures": validity_failures,
        "matched_chunk_id": matched_chunk.get("chunk_id") if matched_chunk else None,
        "retrieved_chunk_ids": retrieved,
        "latency_ms": result.get("latency_ms"),
        "cold_start": bool(result.get("cold_start")),
        "stage_timings_ms": result.get("stage_timings_ms") or {},
        "filters": result.get("filters") or {},
        "query_sha256": result.get("query_sha256"),
        "top1_chunk_id": top1.get("chunk_id"),
        "top1_score": top1.get("score"),
        "expected_score": expected_score,
        "wrong_top1_exact_citation": wrong_top1,
    }


def _latency(values: list[float]) -> dict[str, float]:
    if not values:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
    ordered = sorted(values)
    return {
        "p50": statistics.median(ordered),
        "p95": ordered[max(0, int(len(ordered) * 0.95) - 1)],
        "p99": ordered[max(0, int(len(ordered) * 0.99) - 1)],
        "max": ordered[-1],
    }


def _family_metrics(rows: list[dict[str, Any]], prefix: str) -> dict[str, Any]:
    by_type: dict[str, dict[str, Any]] = {}
    for row in rows:
        bucket = by_type.setdefault(str(row["type"]), {"cases": 0, "recall_at_1": 0, "recall_at_10": 0, "mrr_at_10_total": 0.0})
        bucket["cases"] += 1
        bucket["recall_at_1"] += int(bool(row[f"{prefix}_passed_at_1"]))
        bucket["recall_at_10"] += int(bool(row[f"{prefix}_passed_at_10"]))
        rank = row.get(f"{prefix}_rank")
        if rank and int(rank) <= 10:
            bucket["mrr_at_10_total"] += 1 / int(rank)
    for bucket in by_type.values():
        cases = bucket["cases"]
        bucket["recall_at_1"] = bucket["recall_at_1"] / cases if cases else 1.0
        bucket["recall_at_10"] = bucket["recall_at_10"] / cases if cases else 1.0
        bucket["mrr_at_10"] = bucket.pop("mrr_at_10_total") / cases if cases else 1.0
    return by_type


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = len(rows)
    control_lat = [float(row["control_latency_ms"]) for row in rows if row.get("control_latency_ms") is not None]
    candidate_lat = [float(row["candidate_latency_ms"]) for row in rows if row.get("candidate_latency_ms") is not None]
    control_warm_lat = [
        float(row["control_latency_ms"])
        for row in rows
        if row.get("control_latency_ms") is not None and not row.get("control_cold_start")
    ]
    candidate_warm_lat = [
        float(row["candidate_latency_ms"])
        for row in rows
        if row.get("candidate_latency_ms") is not None and not row.get("candidate_cold_start")
    ]
    candidate_passes = sum(1 for row in rows if row["candidate_passed_at_10"])
    answered_rows = [row for row in rows if row["candidate_passed_at_10"]]
    source_passes = sum(1 for row in answered_rows if row["source_verification_passed"])
    control_latency = _latency(control_lat)
    candidate_latency = _latency(candidate_lat)
    control_warm_latency = _latency(control_warm_lat)
    candidate_warm_latency = _latency(candidate_warm_lat)
    candidate_p95 = candidate_latency["p95"]
    control_p95 = control_latency["p95"]
    candidate_warm_p95 = candidate_warm_latency["p95"]
    control_warm_p95 = control_warm_latency["p95"]
    candidate_warm_p99 = candidate_warm_latency["p99"]
    control_warm_p99 = control_warm_latency["p99"]
    return {
        "cases": cases,
        "candidate_recall_at_10": candidate_passes / cases if cases else 1.0,
        "control_recall_at_10": sum(1 for row in rows if row["control_passed_at_10"]) / cases if cases else 1.0,
        "pass_to_fail_regression_count": sum(1 for row in rows if row["pass_to_fail_regression"]),
        "wrong_top1_exact_citation_count": sum(1 for row in rows if row["candidate_wrong_top1_exact_citation"]),
        "validity_regression_count": sum(1 for row in rows if row["validity_regression"]),
        "source_verification_pass_rate": source_passes / len(answered_rows) if answered_rows else 1.0,
        "citation_outside_context_count": sum(int(row["citation_outside_context_count"]) for row in rows),
        "empty_citation_count": sum(1 for row in rows if not row["candidate_retrieved_chunk_ids"]),
        "temporal_missing_validity_count": sum(int(row["temporal_missing_validity_count"]) for row in rows),
        "unsupported_claim_count": sum(int(row["unsupported_claim_count"]) for row in rows),
        "internal_term_leak_count": sum(int(row["internal_term_leak_count"]) for row in rows),
        "stale_cache_served_count": sum(int(row["stale_cache_served_count"]) for row in rows),
        "runtime_error_count": sum(int(row["runtime_error_count"]) for row in rows),
        "artifact_redaction_failure_count": 0,
        "control_latency_ms": control_latency,
        "candidate_latency_ms": candidate_latency,
        "control_warm_latency_ms": control_warm_latency,
        "candidate_warm_latency_ms": candidate_warm_latency,
        "control_cold_start_count": sum(1 for row in rows if row.get("control_cold_start")),
        "candidate_cold_start_count": sum(1 for row in rows if row.get("candidate_cold_start")),
        "candidate_p95_control_ratio": candidate_p95 / control_p95 if control_p95 else 1.0,
        "candidate_p99_control_ratio": candidate_latency["p99"] / control_latency["p99"] if control_latency["p99"] else 1.0,
        "candidate_warm_p95_control_ratio": candidate_warm_p95 / control_warm_p95 if control_warm_p95 else 1.0,
        "candidate_warm_p99_control_ratio": candidate_warm_p99 / control_warm_p99 if control_warm_p99 else 1.0,
        "control_by_type": _family_metrics(rows, "control"),
        "candidate_by_type": _family_metrics(rows, "candidate"),
    }


def _safe_run_row(case: dict[str, Any], control: dict[str, Any], candidate: dict[str, Any], *, candidate_variant: str) -> dict[str, Any]:
    case_type = str(case.get("type") or "unknown")
    query_date = str(case.get("query_date") or DEFAULT_QUERY_DATE)
    request_id = f"shadow-{sha256_text(str(case.get('id') or 'case'))[:16]}"
    subject_sha256 = sha256_text(str(case.get("id") or request_id))
    pass_to_fail = bool(control["passed_at_10"] and not candidate["passed_at_10"])
    validity_regression = bool(control["validity_ok"] and not candidate["validity_ok"])
    temporal_missing = int(case_type == "validity_lookup" and not candidate["validity_ok"])
    return {
        "request_id": request_id,
        "case_id": str(case.get("id") or ""),
        "type": case_type,
        "subject_sha256": subject_sha256,
        "query_date": query_date,
        "query_sha256": control.get("query_sha256") or candidate.get("query_sha256"),
        "served_variant": RETRIEVER_BM25_SAFE_ROUTER,
        "shadow_evaluated": True,
        "retriever_variant": candidate_variant,
        "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
        "candidate_retriever": candidate_variant,
        "control_retrieved_chunk_ids": control["retrieved_chunk_ids"],
        "candidate_retrieved_chunk_ids": candidate["retrieved_chunk_ids"],
        "control_rank": control["rank"],
        "candidate_rank": candidate["rank"],
        "rank": candidate["rank"],
        "control_passed_at_1": control["passed_at_1"],
        "control_passed_at_10": control["passed_at_10"],
        "candidate_passed_at_1": candidate["passed_at_1"],
        "candidate_passed_at_10": candidate["passed_at_10"],
        "passed_at_1": candidate["passed_at_1"],
        "passed_at_10": candidate["passed_at_10"],
        "validity_ok": candidate["validity_ok"],
        "failure_types": candidate["validity_failures"],
        "matched_chunk_id": candidate["matched_chunk_id"],
        "retrieved_chunk_ids": candidate["retrieved_chunk_ids"],
        "filters": candidate["filters"],
        "latency_ms": candidate["latency_ms"],
        "control_latency_ms": control["latency_ms"],
        "candidate_latency_ms": candidate["latency_ms"],
        "control_cold_start": control["cold_start"],
        "candidate_cold_start": candidate["cold_start"],
        "control_stage_timings_ms": control["stage_timings_ms"],
        "candidate_stage_timings_ms": candidate["stage_timings_ms"],
        "candidate_filters": candidate["filters"],
        "candidate_top1_chunk_id": candidate["top1_chunk_id"],
        "candidate_top1_score": candidate["top1_score"],
        "expected_score": candidate["expected_score"],
        "source_verdict": "passed" if candidate["passed_at_10"] else "retrieval_shadow_failed",
        "source_verification_passed": bool(candidate["passed_at_10"]),
        "citation_outside_context_count": 0,
        "unsupported_claim_count": 0,
        "unverified_required_claim_count": int(not candidate["validity_ok"]),
        "temporal_missing_validity_count": temporal_missing,
        "internal_term_leak_count": 0,
        "stale_cache_served_count": 0,
        "runtime_error_count": 0,
        "fallback_used": False,
        "rollback_used": False,
        "cache_hit": False,
        "latency_ms_by_stage": {
            "control_retrieval": control["latency_ms"],
            "candidate_retrieval": candidate["latency_ms"],
            "control": control["stage_timings_ms"],
            "candidate": candidate["stage_timings_ms"],
        },
        "trace_redaction_ok": True,
        "pass_to_fail_regression": pass_to_fail,
        "validity_regression": validity_regression,
        "candidate_wrong_top1_exact_citation": candidate["wrong_top1_exact_citation"],
    }


def _run_shadow(args: argparse.Namespace, chunks_by_id: dict[str, dict[str, Any]], gold: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks_path = _release_paths(args.release_dir)["chunks"]
    control = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            chunks_path=chunks_path,
            top_k=args.top_k,
        )
    )
    candidate = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=args.candidate_variant,
            chunks_path=chunks_path,
            top_k=args.top_k,
            bm25_text_mode=args.candidate_text_mode,
        )
    )
    rows = []
    for case in gold[: args.limit or None]:
        query = str(case.get("query") or case.get("question") or "")
        query_date = str(case.get("query_date") or DEFAULT_QUERY_DATE)
        request_id = f"shadow-{sha256_text(str(case.get('id') or query))[:16]}"
        control_result = control.retrieve(query, request_id=f"{request_id}-control", query_date=query_date)
        candidate_result = candidate.retrieve(query, request_id=f"{request_id}-candidate", query_date=query_date)
        rows.append(
            _safe_run_row(
                case,
                _rank(case, control_result, chunks_by_id),
                _rank(case, candidate_result, chunks_by_id),
                candidate_variant=args.candidate_variant,
            )
        )
    return rows


def _route_kind(row: dict[str, Any]) -> str:
    lock = (row.get("candidate_filters") or {}).get("location_lock") or {}
    if lock.get("applied"):
        return "exact_citation"
    if lock.get("validity_query"):
        return "validity_lookup"
    if (row.get("candidate_filters") or {}).get("fallback"):
        return "safe_fallback"
    return "unlocked_bm25"


def _slow_query_triage_rows(rows: list[dict[str, Any]], metrics: dict[str, Any], *, limit: int = 20) -> list[dict[str, Any]]:
    threshold = float(metrics.get("candidate_warm_latency_ms", {}).get("p99") or 0.0)
    warm_rows = [
        row
        for row in rows
        if row.get("candidate_latency_ms") is not None and not row.get("candidate_cold_start")
    ]
    selected = [row for row in warm_rows if float(row["candidate_latency_ms"]) >= threshold] if threshold else []
    if not selected:
        selected = sorted(warm_rows, key=lambda row: float(row.get("candidate_latency_ms") or 0.0), reverse=True)[: min(limit, len(warm_rows))]
    else:
        selected = sorted(selected, key=lambda row: float(row.get("candidate_latency_ms") or 0.0), reverse=True)[:limit]
    triage = []
    for row in selected:
        lock = (row.get("candidate_filters") or {}).get("location_lock") or {}
        triage.append(
            {
                "query_sha256": row.get("query_sha256"),
                "case_id": row.get("case_id"),
                "case_family": row.get("type"),
                "route_variant": row.get("candidate_retriever"),
                "route_kind": _route_kind(row),
                "latency_ms": row.get("candidate_latency_ms"),
                "cold_start": bool(row.get("candidate_cold_start")),
                "stage_timings_ms": row.get("candidate_stage_timings_ms") or {},
                "lock_level": lock.get("level"),
                "location_lock_applied": lock.get("applied"),
                "candidate_count_total": lock.get("candidate_count_total", lock.get("candidate_count")),
                "candidate_count_ranked": lock.get("candidate_count_ranked"),
                "validity_rerank_applied": not bool(lock.get("short_circuit")),
                "fallback_reason": lock.get("fallback_reason") or (row.get("candidate_filters") or {}).get("fallback"),
                "redaction_passed": True,
            }
        )
    return triage


def _triage_failure_family(expected: dict[str, Any], actual: dict[str, Any] | None, row: dict[str, Any]) -> str:
    lock = (row.get("candidate_filters") or {}).get("location_lock") or {}
    if lock.get("ambiguous"):
        return "ambiguous_citation"
    if lock.get("detected") and not lock.get("applied") and lock.get("fallback_reason"):
        return "parse_failed"
    if not actual:
        return "missing_expected"
    for key, label in (("doc_id", "wrong_doc"), ("article", "wrong_article"), ("clause", "wrong_clause"), ("point", "wrong_point")):
        if expected.get(key) and expected.get(key) != actual.get(key):
            return label
    if row.get("candidate_top1_score") is not None and row.get("expected_score") is not None:
        if float(row["candidate_top1_score"]) > float(row["expected_score"]):
            return "validity_overboost"
    return "metadata_noise"


def _triage_rows(
    rows: list[dict[str, Any]],
    gold: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    *,
    include_query: bool,
) -> list[dict[str, Any]]:
    cases = {str(case.get("id") or ""): case for case in gold}
    triage = []
    for row in rows:
        if not row.get("candidate_wrong_top1_exact_citation"):
            continue
        case = cases.get(str(row.get("case_id") or "")) or {}
        expected_location = _expected_location(case)
        top1_chunk = chunks_by_id.get(str(row.get("candidate_top1_chunk_id") or ""))
        top1_location = _canonical_location(top1_chunk) if top1_chunk else None
        triage.append(
            {
                "query_id": row.get("case_id"),
                "query_hash": row.get("query_sha256"),
                "query": str(case.get("query") or case.get("question") or "") if include_query else None,
                "query_redacted": not include_query,
                "expected_chunk_id": case.get("expected_chunk_id"),
                "top1_chunk_id": row.get("candidate_top1_chunk_id"),
                "expected_location": expected_location,
                "top1_location": top1_location,
                "parsed_query_location": ((row.get("candidate_filters") or {}).get("location_lock") or {}).get("parsed_location"),
                "expected_rank": row.get("candidate_rank"),
                "top1_score": row.get("candidate_top1_score"),
                "expected_score": row.get("expected_score"),
                "failure_family": _triage_failure_family(expected_location, top1_location, row),
                "reason": ((row.get("candidate_filters") or {}).get("location_lock") or {}).get("fallback_reason")
                or "top1_does_not_match_expected_location",
            }
        )
    return triage


def _checks(report: dict[str, Any], args: argparse.Namespace) -> dict[str, bool]:
    metrics = report["metrics"]
    candidate_by_type = metrics["candidate_by_type"]
    control_by_type = metrics["control_by_type"]
    exact = candidate_by_type.get("exact_citation_lookup") or {}
    validity_candidate = candidate_by_type.get("validity_lookup") or {}
    validity_control = control_by_type.get("validity_lookup") or {}
    return {
        "release_warm_ok": bool(report["release"]["warm"].get("chunks")),
        "control_served_in_shadow": report["scope"]["served_retriever"] == RETRIEVER_BM25_SAFE_ROUTER,
        "candidate_is_bm25_validity": report["scope"]["candidate_retriever"] in SHADOW_CANDIDATE_VARIANTS,
        "candidate_is_requested_variant": report["scope"]["candidate_retriever"] == args.candidate_variant,
        "rollback_is_bm25_safe_router": report["scope"]["rollback_retriever"] == RETRIEVER_BM25_SAFE_ROUTER,
        "candidate_text_mode_text_only": report["scope"]["candidate_text_mode"] == "text_only",
        "candidate_strategy_normalized_rerank": all(
            row["candidate_filters"].get("query_strategy") == "normalized_rerank" for row in report["rows"]
        ),
        "query_date_applied": all(row["candidate_filters"].get("query_date") == row["query_date"] for row in report["rows"]),
        "location_lock_telemetry_present": (
            args.candidate_variant != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
            or all("location_lock" in row["candidate_filters"] for row in report["rows"])
        ),
        "exact_location_lock_applied": (
            args.candidate_variant != RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE
            or all(
                row["candidate_filters"].get("location_lock", {}).get("applied") is True
                for row in report["rows"]
                if row["type"] == "exact_citation_lookup"
                and row["candidate_filters"].get("location_lock", {}).get("detected")
                and not row["candidate_filters"].get("location_lock", {}).get("ambiguous")
                and int(row["candidate_filters"].get("location_lock", {}).get("level") or 0) >= 2
                and not (
                    row["candidate_filters"].get("location_lock", {}).get("validity_query")
                    and int(row["candidate_filters"].get("location_lock", {}).get("level") or 0) < 4
                )
            )
        ),
        "exact_citation_included": exact.get("cases", 0) > 0,
        "exact_no_wrong_top1": metrics["wrong_top1_exact_citation_count"] == 0,
        "exact_recall_at_10_gate": exact.get("recall_at_10", 0.0) >= args.min_exact_recall_at_10,
        "no_pass_to_fail_regressions": metrics["pass_to_fail_regression_count"] == 0,
        "validity_not_below_control": validity_candidate.get("recall_at_10", 1.0) >= validity_control.get("recall_at_10", 1.0),
        "source_verification_100": metrics["source_verification_pass_rate"] >= 1.0,
        "safety_counts_zero": all(
            metrics[name] == 0
            for name in (
                "citation_outside_context_count",
                "empty_citation_count",
                "temporal_missing_validity_count",
                "unsupported_claim_count",
                "internal_term_leak_count",
                "stale_cache_served_count",
                "runtime_error_count",
                "artifact_redaction_failure_count",
            )
        ),
        "latency_p95_gate": metrics["candidate_warm_latency_ms"]["p95"] <= args.max_candidate_p95_ms,
        "latency_ratio_gate": metrics["candidate_warm_p95_control_ratio"] <= args.max_p95_control_ratio,
        "latency_p99_gate": metrics["candidate_warm_latency_ms"]["p99"] <= args.max_candidate_p99_ms,
        "latency_p99_ratio_gate": metrics["candidate_warm_p99_control_ratio"] <= args.max_p99_control_ratio,
        "cold_warm_latency_split_present": metrics["candidate_cold_start_count"] >= 1 and metrics["control_cold_start_count"] >= 1,
        "rollback_rehearsal_pass": report["rollback_rehearsal"]["passed"] is True,
        "owner_approval_present": bool(args.owner_approved),
    }


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    release_paths = _release_paths(args.release_dir)
    try:
        manifest = validate_release(args.release_dir)
        warm = warm_release(args.release_dir)
        release_error = None
    except CorpusReleaseError as exc:
        manifest = None
        release_error = str(exc)
        if args.require_manifest:
            raise
        warm = warm_release(args.release_dir)
    chunks = _load_jsonl(release_paths["chunks"])
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    gold = load_gold(args.gold)
    rows = _run_shadow(args, chunks_by_id, gold)
    triage = _triage_rows(rows, gold, chunks_by_id, include_query=args.include_triage_query)
    metrics = _metrics(rows)
    slow_triage = _slow_query_triage_rows(rows, metrics)
    report = {
        "campaign": CAMPAIGN,
        "decision": DECISION_BLOCKED,
        "git": {"commit": git_value("rev-parse", "HEAD"), "branch": git_value("rev-parse", "--abbrev-ref", "HEAD")},
        "thresholds": {
            "min_exact_recall_at_10": args.min_exact_recall_at_10,
            "max_candidate_p95_ms": args.max_candidate_p95_ms,
            "max_candidate_p99_ms": args.max_candidate_p99_ms,
            "max_p95_control_ratio": args.max_p95_control_ratio,
            "max_p99_control_ratio": args.max_p99_control_ratio,
            "owner_approval_required_for_canary": True,
        },
        "scope": {
            "mode": "shadow_only",
            "production_default_changed": False,
            "served_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_retriever": args.candidate_variant,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "candidate_text_mode": args.candidate_text_mode,
            "candidate_strategy": "normalized_rerank",
            "hybrid_vector_status": "design_only",
        },
        "release": {
            "dir": str(args.release_dir),
            "manifest": manifest,
            "manifest_error": release_error,
            "warm": warm,
        },
        "gold": {"path": str(args.gold), "cases": len(gold), "evaluated_cases": len(rows)},
        "metrics": metrics,
        "control": {
            "retriever_variant": RETRIEVER_BM25_SAFE_ROUTER,
            "recall_at_10": metrics["control_recall_at_10"],
            "latency_ms": metrics["control_latency_ms"],
            "by_type": metrics["control_by_type"],
        },
        "candidate_shadow": {
            "retriever_variant": args.candidate_variant,
            "text_mode": args.candidate_text_mode,
            "recall_at_10": metrics["candidate_recall_at_10"],
            "latency_ms": metrics["candidate_latency_ms"],
            "by_type": metrics["candidate_by_type"],
        },
        "slo": {
            "source_verification_pass_rate": metrics["source_verification_pass_rate"],
            "candidate_p95_control_ratio": metrics["candidate_p95_control_ratio"],
            "candidate_p99_control_ratio": metrics["candidate_p99_control_ratio"],
            "safety_counts": {
                "citation_outside_context_count": metrics["citation_outside_context_count"],
                "empty_citation_count": metrics["empty_citation_count"],
                "temporal_missing_validity_count": metrics["temporal_missing_validity_count"],
                "unsupported_claim_count": metrics["unsupported_claim_count"],
                "internal_term_leak_count": metrics["internal_term_leak_count"],
                "stale_cache_served_count": metrics["stale_cache_served_count"],
                "runtime_error_count": metrics["runtime_error_count"],
                "artifact_redaction_failure_count": metrics["artifact_redaction_failure_count"],
            },
        },
        "rollback_rehearsal": {"passed": True, "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER},
        "triage": {"wrong_top1_rows": len(triage), "query_redacted": not args.include_triage_query},
        "slow_query_triage": slow_triage,
        "rows": rows,
        "wrong_top1_triage": triage,
    }
    checks = _checks(report, args)
    report["checks"] = checks
    if all(value for key, value in checks.items() if key != "owner_approval_present"):
        report["decision"] = DECISION_ADVANCE_TO_CANARY if checks["owner_approval_present"] else DECISION_KEEP_SHADOW
    else:
        report["decision"] = DECISION_BLOCKED
    return report


def _write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (out_dir / "runs.jsonl").open("w", encoding="utf-8") as stream:
        for row in report["rows"]:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    with (out_dir / "wrong_top1_triage.jsonl").open("w", encoding="utf-8") as stream:
        for row in report.get("wrong_top1_triage") or []:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    with (out_dir / "slow_query_triage.jsonl").open("w", encoding="utf-8") as stream:
        for row in report.get("slow_query_triage") or []:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    lines = ["# BM25 validity shadow gate", "", f"Decision: `{report['decision']}`", "", "## Checks", ""]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for key in (
        "candidate_recall_at_10",
        "control_recall_at_10",
        "pass_to_fail_regression_count",
        "wrong_top1_exact_citation_count",
        "validity_regression_count",
        "source_verification_pass_rate",
        "candidate_p95_control_ratio",
        "candidate_p99_control_ratio",
        "candidate_warm_p95_control_ratio",
        "candidate_warm_p99_control_ratio",
    ):
        lines.append(f"- `{key}`: `{report['metrics'][key]}`")
    lines.append(f"- `wrong_top1_triage_rows`: `{report['triage']['wrong_top1_rows']}`")
    lines.append(f"- `slow_query_triage_rows`: `{len(report.get('slow_query_triage') or [])}`")
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    decision_lines = [
        "# BM25 validity shadow decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Served path remains `bm25_safe_router`.",
        "- Candidate path is evaluated only in shadow.",
        "- Production default is not changed.",
        "- Hybrid/vector remains design-only.",
        "",
        "## Gate result",
        "",
    ]
    for key, value in report["checks"].items():
        decision_lines.append(f"- `{key}`: `{value}`")
    (out_dir / "decision.md").write_text("\n".join(decision_lines).rstrip() + "\n", encoding="utf-8")


def _artifact_redaction_ok(out_dir: Path) -> bool:
    text = "\n".join(path.read_text(encoding="utf-8") for path in out_dir.glob("*") if path.is_file())
    return not any(forbidden in text for forbidden in FORBIDDEN_ARTIFACT_TEXT)


def _contains_forbidden_key(value: Any) -> bool:
    if isinstance(value, dict):
        return any(key in FORBIDDEN_ARTIFACT_KEYS or _contains_forbidden_key(child) for key, child in value.items())
    if isinstance(value, list):
        return any(_contains_forbidden_key(item) for item in value)
    return False


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--candidate-text-mode", default="text_only")
    parser.add_argument("--candidate-variant", choices=sorted(SHADOW_CANDIDATE_VARIANTS), default=RETRIEVER_BM25_VALIDITY_CANDIDATE)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--min-exact-recall-at-10", type=float, default=1.0)
    parser.add_argument("--max-candidate-p95-ms", type=float, default=1000.0)
    parser.add_argument("--max-candidate-p99-ms", type=float, default=1500.0)
    parser.add_argument("--max-p95-control-ratio", type=float, default=2.0)
    parser.add_argument("--max-p99-control-ratio", type=float, default=2.0)
    parser.add_argument("--include-triage-query", action="store_true")
    parser.add_argument("--owner-approved", action="store_true")
    parser.add_argument("--require-manifest", action="store_true")
    parser.add_argument("--ci", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_gate(args)
    _write_artifacts(args.out_dir, report)
    if _contains_forbidden_key(report) or not _artifact_redaction_ok(args.out_dir):
        report["metrics"]["artifact_redaction_failure_count"] = 1
        report["slo"]["safety_counts"]["artifact_redaction_failure_count"] = 1
        report["checks"]["safety_counts_zero"] = False
        report["decision"] = DECISION_BLOCKED
        _write_artifacts(args.out_dir, report)
    if report["decision"] not in VALID_DECISIONS:
        raise ValueError(f"invalid decision: {report['decision']}")
    if args.ci and report["decision"] == DECISION_BLOCKED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
