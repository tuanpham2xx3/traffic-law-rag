"""Smoke gate for the BM25 validity runtime candidate."""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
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
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)


CAMPAIGN = "bm25_validity_candidate_smoke"
VALID_DECISIONS = {"candidate_smoke_pass", "candidate_smoke_blocked"}
DEFAULT_GOLD = Path("tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml")
DEFAULT_RELEASE = Path("data/laws/runtime/corpus/current")
DEFAULT_OUT_DIR = Path("data/laws/eval/retrieval_bm25_validity_candidate_smoke")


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


def _rank_case(case: dict[str, Any], result: dict[str, Any], chunks_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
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
    return {
        "id": case["id"],
        "type": case.get("type") or "unknown",
        "query_date": case.get("query_date") or DEFAULT_QUERY_DATE,
        "rank": rank,
        "passed_at_1": bool(rank and rank <= 1 and validity_ok),
        "passed_at_10": bool(rank and rank <= 10 and validity_ok),
        "validity_ok": validity_ok,
        "failure_types": validity_failures if validity_failures else ([] if rank else ["missing"]),
        "matched_chunk_id": matched_chunk.get("chunk_id") if matched_chunk else None,
        "retrieved_chunk_ids": result.get("retrieved_chunk_ids") or [],
        "filters": result.get("filters") or {},
        "latency_ms": result.get("latency_ms"),
    }


def _metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = len(rows)
    ranks = [int(row["rank"]) for row in rows if row.get("rank")]
    by_type: dict[str, dict[str, Any]] = {}
    for row in rows:
        family = str(row["type"])
        bucket = by_type.setdefault(family, {"cases": 0, "recall_at_1": 0, "recall_at_10": 0, "mrr_at_10_total": 0.0})
        bucket["cases"] += 1
        bucket["recall_at_1"] += int(bool(row["passed_at_1"]))
        bucket["recall_at_10"] += int(bool(row["passed_at_10"]))
        rank = row.get("rank")
        if rank and rank <= 10:
            bucket["mrr_at_10_total"] += 1 / int(rank)
    for bucket in by_type.values():
        count = bucket["cases"]
        bucket["recall_at_1"] = bucket["recall_at_1"] / count if count else 1.0
        bucket["recall_at_10"] = bucket["recall_at_10"] / count if count else 1.0
        bucket["mrr_at_10"] = bucket.pop("mrr_at_10_total") / count if count else 1.0
    latency = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]
    return {
        "cases": cases,
        "recall_at_1": sum(1 for row in rows if row["passed_at_1"]) / cases if cases else 1.0,
        "recall_at_10": sum(1 for row in rows if row["passed_at_10"]) / cases if cases else 1.0,
        "mrr_at_10": sum(1 / rank for rank in ranks if rank <= 10) / cases if cases else 1.0,
        "empty_result_rate": sum(1 for row in rows if not row["retrieved_chunk_ids"]) / cases if cases else 0.0,
        "latency_ms_p50": statistics.median(latency) if latency else 0.0,
        "latency_ms_p95": sorted(latency)[max(0, int(len(latency) * 0.95) - 1)] if latency else 0.0,
        "by_type": by_type,
    }


def _run_variant(
    *,
    variant: str,
    gold: list[dict[str, Any]],
    chunks_path: Path,
    chunks_by_id: dict[str, dict[str, Any]],
    top_k: int,
    bm25_text_mode: str,
) -> dict[str, Any]:
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=variant,
            chunks_path=chunks_path,
            top_k=top_k,
            bm25_text_mode=bm25_text_mode,
        )
    )
    rows = []
    for case in gold:
        query = str(case.get("query") or case.get("question") or "")
        result = retriever.retrieve(query, request_id=f"{variant}-{case['id']}", query_date=case.get("query_date") or DEFAULT_QUERY_DATE)
        rows.append(_rank_case(case, result, chunks_by_id))
    return {"variant": variant, "bm25_text_mode": bm25_text_mode, "rows": rows, "metrics": _metrics(rows)}


def _checks(report: dict[str, Any], args: argparse.Namespace) -> dict[str, bool]:
    candidate = report["candidate"]["metrics"]
    control = report["control"]["metrics"]
    candidate_rows = report["candidate"]["rows"]
    control_rows = report["control"]["rows"]
    exact = candidate["by_type"].get("exact_citation_lookup") or {}
    validity = candidate["by_type"].get("validity_lookup") or {}
    return {
        "release_warm_ok": bool(report["release"]["warm"].get("chunks")),
        "exact_citation_skipped_by_design": not args.include_exact_citation,
        "candidate_variant_used": report["candidate"]["variant"] == RETRIEVER_BM25_VALIDITY_CANDIDATE,
        "rollback_variant_used": report["control"]["variant"] == RETRIEVER_BM25_SAFE_ROUTER,
        "candidate_text_mode_used": report["candidate"]["bm25_text_mode"] == args.candidate_text_mode,
        "candidate_returns_chunks": all(bool(row["retrieved_chunk_ids"]) for row in candidate_rows),
        "rollback_returns_chunks": all(bool(row["retrieved_chunk_ids"]) for row in control_rows),
        "query_strategy_normalized_rerank": all(
            row["filters"].get("query_strategy") == "normalized_rerank" for row in candidate_rows
        ),
        "query_date_applied": all(row["filters"].get("query_date") == row["query_date"] for row in candidate_rows),
        "observability_present": all(row.get("latency_ms") is not None and row.get("retrieved_chunk_ids") is not None for row in candidate_rows),
        "raw_query_redacted": all("query" not in row for row in candidate_rows),
        "exact_recall_at_10_gate": (not args.include_exact_citation) or exact.get("recall_at_10", 0.0) >= args.min_exact_recall_at_10,
        "candidate_recall_at_10_gate": candidate["recall_at_10"] >= args.min_recall_at_10,
        "validity_recall_at_10_gate": validity.get("recall_at_10", 0.0) >= args.min_validity_recall_at_10,
        "candidate_not_below_control": candidate["recall_at_10"] >= control["recall_at_10"],
        "candidate_empty_result_zero": candidate["empty_result_rate"] == 0.0,
        "candidate_latency_gate": candidate["latency_ms_p95"] <= args.max_latency_p95_ms,
    }


def _write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (out_dir / "runs.jsonl").open("w", encoding="utf-8") as stream:
        for variant in ("control", "candidate"):
            for row in report[variant]["rows"]:
                stream.write(json.dumps({"variant": variant, **row}, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# BM25 validity candidate smoke",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "## Checks",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for name in ("control", "candidate"):
        metrics = report[name]["metrics"]
        lines.extend(
            [
                f"### {name}",
                f"- variant: `{report[name]['variant']}`",
                f"- bm25_text_mode: `{report[name]['bm25_text_mode']}`",
                f"- recall_at_1: `{metrics['recall_at_1']:.3f}`",
                f"- recall_at_10: `{metrics['recall_at_10']:.3f}`",
                f"- mrr_at_10: `{metrics['mrr_at_10']:.3f}`",
                f"- empty_result_rate: `{metrics['empty_result_rate']:.3f}`",
                f"- latency_ms_p95: `{metrics['latency_ms_p95']:.3f}`",
                "",
            ]
        )
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    decision_lines = [
        "# BM25 validity candidate decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Rollback retriever remains `bm25_safe_router`.",
        "- Candidate retriever remains feature-flagged as `bm25_validity_candidate`.",
        "- Raw query text is not written to per-case run artifacts.",
        "",
        "## Gate result",
        "",
    ]
    for key, value in report["checks"].items():
        decision_lines.append(f"- `{key}`: `{value}`")
    (out_dir / "decision.md").write_text("\n".join(decision_lines).rstrip() + "\n", encoding="utf-8")


def run_gate(args: argparse.Namespace) -> dict[str, Any]:
    release_paths = _release_paths(args.release_dir)
    try:
        manifest = validate_release(args.release_dir)
        warm = warm_release(args.release_dir)
        release_error = None
    except CorpusReleaseError as exc:
        manifest = None
        warm = {}
        release_error = str(exc)
        if args.require_manifest:
            raise
        warm = warm_release(args.release_dir)
    chunks = _load_jsonl(release_paths["chunks"])
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    gold = load_gold(args.gold)
    skipped_types: dict[str, int] = {}
    if not args.include_exact_citation:
        kept = []
        for case in gold:
            case_type = str(case.get("type") or "unknown")
            if case_type == "exact_citation_lookup":
                skipped_types[case_type] = skipped_types.get(case_type, 0) + 1
                continue
            kept.append(case)
        gold = kept
    if args.limit:
        gold = gold[: args.limit]
    control = _run_variant(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        gold=gold,
        chunks_path=release_paths["chunks"],
        chunks_by_id=chunks_by_id,
        top_k=args.top_k,
        bm25_text_mode=args.control_text_mode,
    )
    candidate = _run_variant(
        variant=RETRIEVER_BM25_VALIDITY_CANDIDATE,
        gold=gold,
        chunks_path=release_paths["chunks"],
        chunks_by_id=chunks_by_id,
        top_k=args.top_k,
        bm25_text_mode=args.candidate_text_mode,
    )
    report: dict[str, Any] = {
        "campaign": CAMPAIGN,
        "gold": str(args.gold),
        "gold_cases": len(gold),
        "skipped_types": skipped_types,
        "release": {
            "dir": str(args.release_dir),
            "manifest": manifest,
            "manifest_error": release_error,
            "warm": warm,
        },
        "thresholds": {
            "min_exact_recall_at_10": args.min_exact_recall_at_10,
            "min_recall_at_10": args.min_recall_at_10,
            "min_validity_recall_at_10": args.min_validity_recall_at_10,
            "max_latency_p95_ms": args.max_latency_p95_ms,
        },
        "control": control,
        "candidate": candidate,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
    }
    checks = _checks(report, args)
    report["checks"] = checks
    report["decision"] = "candidate_smoke_pass" if all(checks.values()) else "candidate_smoke_blocked"
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--control-text-mode", default="enriched_text_lite")
    parser.add_argument("--candidate-text-mode", default="text_only")
    parser.add_argument("--min-exact-recall-at-10", type=float, default=1.0)
    parser.add_argument("--min-recall-at-10", type=float, default=0.896)
    parser.add_argument("--min-validity-recall-at-10", type=float, default=0.80)
    parser.add_argument("--max-latency-p95-ms", type=float, default=500.0)
    parser.add_argument(
        "--include-exact-citation",
        action="store_true",
        help="Also score exact citation cases through runtime BM25. Off by default because exact citation is covered by the lookup/location gate.",
    )
    parser.add_argument("--require-manifest", action="store_true")
    parser.add_argument("--ci", action="store_true", help="Return non-zero when the smoke gate is blocked.")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = run_gate(args)
    if report["decision"] not in VALID_DECISIONS:
        raise AssertionError(report["decision"])
    _write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "control": report["control"]["metrics"],
                "candidate": report["candidate"]["metrics"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 1 if args.ci and report["decision"] != "candidate_smoke_pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
