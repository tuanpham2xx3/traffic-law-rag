"""Gate for the experimental framework_scenario_candidate retriever route."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml

from traffic_rag.runtime.retriever import (
    DEFAULT_RETRIEVER_VARIANT,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    ROLLBACK_RETRIEVER_VARIANT,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)


CAMPAIGN = "framework_scenario_candidate_gate"
DEFAULT_GOLD = Path("tests/fixtures/framework-scenario-gold-v1.yaml")
DEFAULT_CHUNKS = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/framework_scenario_candidate")
VARIANTS = (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
)

DECISION_PASS = "framework_scenario_candidate_pass"
DECISION_SHADOW_ONLY = "framework_scenario_candidate_shadow_only"
DECISION_BLOCKED = "framework_scenario_candidate_blocked"
DECISION_INVALID_RUN = "invalid_run"


def _load_cases(path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases = raw.get("cases")
    if not isinstance(cases, list):
        raise ValueError("framework scenario fixture must contain top-level cases")
    seen: set[str] = set()
    for case in cases:
        case_id = str(case.get("id") or "")
        if not case_id:
            raise ValueError("every framework scenario case requires id")
        if case_id in seen:
            raise ValueError(f"duplicate framework scenario case id: {case_id}")
        seen.add(case_id)
        if not case.get("query"):
            raise ValueError(f"case {case_id} requires query")
    return cases


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def _rank(retrieved: list[str], relevant: set[str]) -> int | None:
    for index, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in relevant:
            return index
    return None


def _expected(case: Mapping[str, Any]) -> Mapping[str, Any]:
    expected = case.get("expected") or {}
    if not isinstance(expected, Mapping):
        raise ValueError(f"case {case.get('id')} expected must be an object")
    return expected


def _sanitize_route(filters: Mapping[str, Any]) -> dict[str, Any]:
    route = dict(filters.get("scenario_route") or {})
    return {
        "decision": route.get("decision"),
        "reason": route.get("reason"),
        "delegated_variant": route.get("delegated_variant"),
        "query_type": route.get("query_type"),
        "confidence": route.get("confidence"),
        "needs_clarification": route.get("needs_clarification"),
        "missing_fields": route.get("missing_fields") or [],
        "parser_warnings": route.get("parser_warnings") or [],
        "issue_count": route.get("issue_count"),
        "retrieval_query_count": route.get("retrieval_query_count"),
        "issues": route.get("issues") or [],
    }


def _delegated_summary(filters: Mapping[str, Any]) -> dict[str, Any]:
    delegated = filters.get("delegated_filters") or {}
    location_lock = delegated.get("location_lock") if isinstance(delegated, Mapping) else None
    return {
        "router": delegated.get("router") if isinstance(delegated, Mapping) else None,
        "fallback": delegated.get("fallback") if isinstance(delegated, Mapping) else filters.get("fallback"),
        "location_lock": {
            "applied": location_lock.get("applied"),
            "detected": location_lock.get("detected"),
            "ambiguous": location_lock.get("ambiguous"),
            "level": location_lock.get("level"),
            "short_circuit": location_lock.get("short_circuit"),
            "score_source": location_lock.get("score_source"),
            "fallback_reason": location_lock.get("fallback_reason"),
        }
        if isinstance(location_lock, Mapping)
        else None,
    }


def _scenario_issue_evidence(filters: Mapping[str, Any], *, variant: str) -> list[dict[str, Any]]:
    if variant != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
        return []
    rows = filters.get("scenario_issue_filters") or []
    if not isinstance(rows, list):
        return []
    evidence = []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        evidence.append(
            {
                "issue_id": row.get("issue_id"),
                "ranked_count": row.get("ranked_count"),
                "delegated_router": row.get("delegated_router"),
                "intent": row.get("intent"),
                "vehicle_type": row.get("vehicle_type"),
                "fallback": row.get("fallback"),
            }
        )
    return evidence


def _ranked_chunk_issue_support(result: Mapping[str, Any], *, variant: str) -> list[dict[str, Any]]:
    if variant != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
        return []
    evidence = []
    for row in result.get("ranked_chunks") or []:
        if not isinstance(row, Mapping) or "scenario_issue_ids" not in row:
            continue
        evidence.append(
            {
                "rank": row.get("rank"),
                "chunk_id": row.get("chunk_id"),
                "scenario_issue_ids": row.get("scenario_issue_ids") or [],
                "scenario_supported_issue_ids": row.get("scenario_supported_issue_ids") or [],
                "primary_issue_id": row.get("primary_issue_id"),
                "source_rank": row.get("source_rank"),
                "source_variant": row.get("source_variant"),
            }
        )
    return evidence


def _run_case(
    retriever: RuntimeRetriever,
    case: Mapping[str, Any],
    *,
    variant: str,
    top_k: int,
) -> dict[str, Any]:
    query = str(case.get("query") or "")
    expected = _expected(case)
    relevant = set(str(chunk_id) for chunk_id in expected.get("relevant_chunk_ids") or [])
    expected_docs = set(str(doc_id) for doc_id in expected.get("expected_doc_ids") or [])
    result = retriever.retrieve(query, request_id=f"rf1-{case['id']}")
    retrieved = [str(chunk_id) for chunk_id in result.get("retrieved_chunk_ids") or []][:top_k]
    retrieved_docs = [str(doc_id) for doc_id in result.get("retrieved_doc_ids") or []][:top_k]
    rank = _rank(retrieved, relevant)
    top1_expected = expected.get("exact_top1_chunk_id")
    filters = result.get("filters") or {}
    scenario_route = _sanitize_route(filters) if variant == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE else {}
    expected_decision = expected.get("scenario_decision")
    return {
        "case_id": case["id"],
        "case_group": case.get("group") or expected.get("query_type") or "uncategorized",
        "variant": variant,
        "query_sha256": _query_hash(query),
        "expected_decision": expected_decision,
        "actual_decision": scenario_route.get("decision"),
        "decision_passed": expected_decision is None or scenario_route.get("decision") == expected_decision,
        "expected_chunk_ids": sorted(relevant),
        "expected_doc_ids": sorted(expected_docs),
        "retrieved_chunk_ids": retrieved,
        "retrieved_doc_ids": retrieved_docs,
        "rank": rank,
        "passed_at_k": rank is not None if relevant else bool(retrieved) or bool(expected.get("allow_empty")),
        "all_relevant_at_k": bool(relevant and relevant <= set(retrieved)) if relevant else True,
        "supporting_doc_recall_at_k": len(expected_docs.intersection(retrieved_docs)) / len(expected_docs) if expected_docs else 1.0,
        "exact_top1_chunk_id": top1_expected,
        "top1_passed": top1_expected is None or (bool(retrieved) and retrieved[0] == top1_expected),
        "empty_result": not bool(retrieved),
        "latency_ms": result.get("latency_ms"),
        "stage_timings_ms": result.get("stage_timings_ms") or {},
        "scenario_route": scenario_route,
        "scenario_issue_evidence": _scenario_issue_evidence(filters, variant=variant),
        "ranked_chunk_issue_support": _ranked_chunk_issue_support(result, variant=variant),
        "delegated_summary": _delegated_summary(filters),
    }


def _summarize(rows: list[dict[str, Any]], *, top_k: int) -> dict[str, Any]:
    cases = len(rows)
    scored = [row for row in rows if row["expected_chunk_ids"]]
    reciprocal_ranks = [(1 / row["rank"]) if row.get("rank") else 0.0 for row in scored]
    latencies = [float(row.get("latency_ms") or 0.0) for row in rows]
    decision_rows = [row for row in rows if row.get("expected_decision") is not None]
    exact_rows = [row for row in rows if row.get("exact_top1_chunk_id") is not None]
    issue_evidence_rows = [row for row in rows if row.get("scenario_issue_evidence")]
    issue_support_rows = [row for row in rows if row.get("ranked_chunk_issue_support")]
    issue_supported_rows = [
        row
        for row in issue_support_rows
        if any(item.get("scenario_supported_issue_ids") for item in row.get("ranked_chunk_issue_support") or [])
    ]
    return {
        "cases": cases,
        "scored_cases": len(scored),
        f"recall_at_{top_k}": sum(1 for row in scored if row["passed_at_k"]) / len(scored) if scored else 1.0,
        f"all_relevant_at_{top_k}": sum(1 for row in scored if row["all_relevant_at_k"]) / len(scored) if scored else 1.0,
        f"mrr_at_{top_k}": statistics.fmean(reciprocal_ranks) if reciprocal_ranks else 1.0,
        "supporting_doc_recall_at_k": statistics.fmean(row["supporting_doc_recall_at_k"] for row in rows) if rows else 1.0,
        "empty_result_rate": sum(1 for row in rows if row["empty_result"]) / cases if cases else 0.0,
        "scenario_decision_accuracy": sum(1 for row in decision_rows if row["decision_passed"]) / len(decision_rows) if decision_rows else 1.0,
        "scenario_issue_evidence_row_count": len(issue_evidence_rows),
        "scenario_issue_support_row_count": len(issue_support_rows),
        "scenario_issue_supported_row_count": len(issue_supported_rows),
        "wrong_top1_exact_citation_count": sum(1 for row in exact_rows if not row["top1_passed"]),
        "latency_ms": {
            "p50": _percentile(latencies, 0.50),
            "p95": _percentile(latencies, 0.95),
            "p99": _percentile(latencies, 0.99),
            "avg": statistics.fmean(latencies) if latencies else 0.0,
        },
    }


def _by_variant(rows: list[dict[str, Any]], *, top_k: int) -> dict[str, Any]:
    return {variant: _summarize([row for row in rows if row["variant"] == variant], top_k=top_k) for variant in VARIANTS}


def _comparison_rows(
    rows: list[dict[str, Any]],
    *,
    control_variant: str,
    candidate_variant: str = RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
) -> list[dict[str, Any]]:
    by_key = {(row["variant"], row["case_id"]): row for row in rows}
    comparisons = []
    for (_, case_id), candidate in sorted(by_key.items()):
        if candidate["variant"] != candidate_variant:
            continue
        control = by_key.get((control_variant, case_id))
        if control is None:
            continue
        comparisons.append(
            {
                "case_id": case_id,
                "case_group": candidate["case_group"],
                "query_sha256": candidate["query_sha256"],
                "control_variant": control_variant,
                "candidate_variant": candidate_variant,
                "control_passed_at_k": control["passed_at_k"],
                "candidate_passed_at_k": candidate["passed_at_k"],
                "pass_to_fail_regression": bool(control["passed_at_k"] and not candidate["passed_at_k"]),
                "control_rank": control["rank"],
                "candidate_rank": candidate["rank"],
                "control_top1": control["retrieved_chunk_ids"][0] if control["retrieved_chunk_ids"] else None,
                "candidate_top1": candidate["retrieved_chunk_ids"][0] if candidate["retrieved_chunk_ids"] else None,
                "candidate_decision": candidate["actual_decision"],
                "candidate_latency_ms": candidate["latency_ms"],
                "control_latency_ms": control["latency_ms"],
            }
        )
    return comparisons


def _candidate_failures(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = []
    for row in rows:
        if row["variant"] != RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
            continue
        reasons = []
        if not row["decision_passed"]:
            reasons.append("scenario_decision_mismatch")
        if row["expected_chunk_ids"] and not row["passed_at_k"]:
            reasons.append("missing_relevant_chunk")
        if not row["top1_passed"]:
            reasons.append("wrong_top1_exact_citation")
        if row["empty_result"] and not row["expected_chunk_ids"]:
            reasons.append("empty_result")
        if reasons:
            failures.append(
                {
                    "case_id": row["case_id"],
                    "case_group": row["case_group"],
                    "query_sha256": row["query_sha256"],
                    "reasons": reasons,
                    "expected_chunk_ids": row["expected_chunk_ids"],
                    "retrieved_chunk_ids": row["retrieved_chunk_ids"],
                    "expected_decision": row["expected_decision"],
                    "actual_decision": row["actual_decision"],
                }
            )
    return failures


def _raw_query_redaction_pass(rows: list[dict[str, Any]], cases: list[dict[str, Any]]) -> bool:
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True)
    return not any(str(case.get("query") or "") and str(case.get("query") or "") in payload for case in cases)


def _checks(report: Mapping[str, Any], *, max_latency_p95_ms: float, min_recall_at_k: float, top_k: int) -> dict[str, bool]:
    metrics = report["metrics"]
    candidate = metrics[RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE]
    vs_safe = report["comparisons"][RETRIEVER_BM25_SAFE_ROUTER]
    vs_location = report["comparisons"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE]
    return {
        "production_default_unchanged": DEFAULT_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER,
        "rollback_unchanged": ROLLBACK_RETRIEVER_VARIANT == RETRIEVER_BM25_SAFE_ROUTER,
        "candidate_variant_present": RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE in metrics,
        "candidate_recall_gate": candidate[f"recall_at_{top_k}"] >= min_recall_at_k,
        "candidate_decision_accuracy_full": candidate["scenario_decision_accuracy"] == 1.0,
        "candidate_empty_result_zero": candidate["empty_result_rate"] == 0.0,
        "wrong_top1_exact_citation_zero": candidate["wrong_top1_exact_citation_count"] == 0,
        "pass_to_fail_vs_safe_zero": not any(row["pass_to_fail_regression"] for row in vs_safe),
        "pass_to_fail_vs_location_locked_zero": not any(row["pass_to_fail_regression"] for row in vs_location),
        "latency_p95_gate": candidate["latency_ms"]["p95"] <= max_latency_p95_ms,
        "raw_query_not_in_artifacts": report["redaction"]["raw_query_not_in_rows"] is True,
    }


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    cases = _load_cases(args.gold)
    retrievers = {
        variant: RuntimeRetriever(
            RuntimeRetrieverConfig(
                variant=variant,
                chunks_path=args.chunks,
                top_k=args.top_k,
                candidate_k=args.candidate_k,
                bm25_text_mode=args.bm25_text_mode,
                query_date=args.query_date,
            )
        )
        for variant in VARIANTS
    }
    if args.warm_index:
        for retriever in retrievers.values():
            _ = retriever.index
    rows = [
        _run_case(retrievers[variant], case, variant=variant, top_k=args.top_k)
        for variant in VARIANTS
        for case in cases
    ]
    comparisons = {
        RETRIEVER_BM25_SAFE_ROUTER: _comparison_rows(rows, control_variant=RETRIEVER_BM25_SAFE_ROUTER),
        RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE: _comparison_rows(
            rows,
            control_variant=RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
        ),
    }
    report: dict[str, Any] = {
        "campaign": CAMPAIGN,
        "decision": DECISION_INVALID_RUN,
        "config": {
            "gold": str(args.gold),
            "chunks": str(args.chunks),
            "top_k": args.top_k,
            "candidate_k": args.candidate_k,
            "bm25_text_mode": args.bm25_text_mode,
            "query_date": args.query_date,
            "warm_index": args.warm_index,
            "variants": list(VARIANTS),
        },
        "thresholds": {
            "max_latency_p95_ms": args.max_latency_p95_ms,
            "min_recall_at_k": args.min_recall_at_k,
        },
        "metrics": _by_variant(rows, top_k=args.top_k),
        "comparisons": comparisons,
        "failures": _candidate_failures(rows),
        "redaction": {"raw_query_not_in_rows": _raw_query_redaction_pass(rows, cases)},
        "rows": rows,
    }
    checks = _checks(
        report,
        max_latency_p95_ms=args.max_latency_p95_ms,
        min_recall_at_k=args.min_recall_at_k,
        top_k=args.top_k,
    )
    report["checks"] = checks
    report["decision"] = DECISION_PASS if all(checks.values()) else DECISION_BLOCKED
    if report["decision"] == DECISION_PASS and report["metrics"][RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE]["scored_cases"] == 0:
        report["decision"] = DECISION_SHADOW_ONLY
    return report


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = report["rows"]
    failures = report["failures"]
    report_without_rows = {key: value for key, value in report.items() if key not in {"rows", "failures"}}
    _write_json(out_dir / "report.json", report_without_rows)
    _write_json(out_dir / "metrics.json", report["metrics"])
    _write_json(out_dir / "latency_summary.json", {variant: data["latency_ms"] for variant, data in report["metrics"].items()})
    _write_jsonl(out_dir / "runs.jsonl", rows)
    _write_jsonl(out_dir / "failures.jsonl", failures)
    _write_jsonl(out_dir / "candidate_vs_bm25_safe_router.jsonl", report["comparisons"][RETRIEVER_BM25_SAFE_ROUTER])
    _write_jsonl(
        out_dir / "candidate_vs_bm25_location_locked.jsonl",
        report["comparisons"][RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE],
    )
    summary = [
        "# Framework Scenario Candidate Gate",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Metrics",
        "",
    ]
    for variant, metrics in report["metrics"].items():
        summary.append(f"### {variant}")
        summary.append("")
        for key, value in metrics.items():
            summary.append(f"- `{key}`: `{value}`")
        summary.append("")
    summary.extend(["## Checks", ""])
    for key, value in report["checks"].items():
        summary.append(f"- `{key}`: `{value}`")
    (out_dir / "summary.md").write_text("\n".join(summary).rstrip() + "\n", encoding="utf-8")
    (out_dir / "decision.md").write_text(
        "\n".join(
            [
                "# Framework Scenario Candidate Decision",
                "",
                f"Decision: `{report['decision']}`",
                "",
                "No production default is changed by this gate.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--bm25-text-mode", default="enriched_text_lite")
    parser.add_argument("--query-date")
    parser.add_argument("--no-warm-index", dest="warm_index", action="store_false")
    parser.set_defaults(warm_index=True)
    parser.add_argument("--max-latency-p95-ms", type=float, default=1000.0)
    parser.add_argument("--min-recall-at-k", type=float, default=1.0)
    parser.add_argument("--ci", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "candidate": report["metrics"][RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1 if args.ci and report["decision"] == DECISION_BLOCKED else 0


if __name__ == "__main__":
    raise SystemExit(main())
