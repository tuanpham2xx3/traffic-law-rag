"""Three-route ablation for the location-locked BM25 validity candidate."""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.eval import DEFAULT_QUERY_DATE, load_gold
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)
from traffic_eval.gates.bm25_validity_shadow_gate import DEFAULT_GOLD, DEFAULT_RELEASE, _load_jsonl, _rank, _release_paths


DEFAULT_OUT_DIR = Path("data/laws/eval/bm25_validity_location_locked_ablation")
VARIANTS = (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_BM25_VALIDITY_CANDIDATE,
    RETRIEVER_BM25_VALIDITY_LOCATION_LOCKED_CANDIDATE,
)


def _latency(values: list[float]) -> dict[str, float]:
    if not values:
        return {"p95": 0.0, "p99": 0.0, "max": 0.0}
    ordered = sorted(values)
    return {
        "p95": ordered[max(0, int(len(ordered) * 0.95) - 1)],
        "p99": ordered[max(0, int(len(ordered) * 0.99) - 1)],
        "max": ordered[-1],
    }


def _variant_rows(
    *,
    variant: str,
    release_dir: Path,
    gold: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    top_k: int,
) -> list[dict[str, Any]]:
    text_mode = "enriched_text_lite" if variant == RETRIEVER_BM25_SAFE_ROUTER else "text_only"
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=variant,
            chunks_path=_release_paths(release_dir)["chunks"],
            top_k=top_k,
            bm25_text_mode=text_mode,
        )
    )
    rows = []
    for case in gold:
        query = str(case.get("query") or case.get("question") or "")
        query_date = str(case.get("query_date") or DEFAULT_QUERY_DATE)
        result = retriever.retrieve(query, request_id=f"{variant}-{case['id']}", query_date=query_date)
        ranked = _rank(case, result, chunks_by_id)
        rows.append(
            {
                "variant": variant,
                "case_id": str(case.get("id") or ""),
                "type": str(case.get("type") or "unknown"),
                "query_sha256": result.get("query_sha256"),
                "rank": ranked["rank"],
                "passed_at_1": ranked["passed_at_1"],
                "passed_at_5": bool(ranked["rank"] and ranked["rank"] <= 5 and ranked["validity_ok"]),
                "passed_at_10": ranked["passed_at_10"],
                "validity_ok": ranked["validity_ok"],
                "wrong_top1_exact_citation": ranked["wrong_top1_exact_citation"],
                "matched_chunk_id": ranked["matched_chunk_id"],
                "retrieved_chunk_ids": ranked["retrieved_chunk_ids"],
                "latency_ms": ranked["latency_ms"],
                "cold_start": ranked["cold_start"],
                "stage_timings_ms": ranked["stage_timings_ms"],
                "filters": ranked["filters"],
            }
        )
    return rows


def _metrics(rows: list[dict[str, Any]], control_rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    cases = len(rows)
    latencies = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None]
    warm_latencies = [float(row["latency_ms"]) for row in rows if row.get("latency_ms") is not None and not row.get("cold_start")]
    control_by_id = {row["case_id"]: row for row in control_rows or []}
    by_type: dict[str, dict[str, Any]] = {}
    for row in rows:
        bucket = by_type.setdefault(str(row["type"]), {"cases": 0, "recall_at_1": 0, "recall_at_5": 0, "recall_at_10": 0})
        bucket["cases"] += 1
        bucket["recall_at_1"] += int(bool(row["passed_at_1"]))
        bucket["recall_at_5"] += int(bool(row["passed_at_5"]))
        bucket["recall_at_10"] += int(bool(row["passed_at_10"]))
    for bucket in by_type.values():
        count = bucket["cases"]
        for key in ("recall_at_1", "recall_at_5", "recall_at_10"):
            bucket[key] = bucket[key] / count if count else 1.0
    reciprocal = [1 / int(row["rank"]) if row.get("rank") and int(row["rank"]) <= 10 else 0.0 for row in rows]
    return {
        "cases": cases,
        "recall_at_1": sum(1 for row in rows if row["passed_at_1"]) / cases if cases else 1.0,
        "recall_at_5": sum(1 for row in rows if row["passed_at_5"]) / cases if cases else 1.0,
        "recall_at_10": sum(1 for row in rows if row["passed_at_10"]) / cases if cases else 1.0,
        "mrr_at_10": statistics.fmean(reciprocal) if reciprocal else 1.0,
        "wrong_top1_exact_citation_count": sum(1 for row in rows if row["wrong_top1_exact_citation"]),
        "pass_to_fail_regression_count": sum(
            1 for row in rows if control_by_id.get(row["case_id"], {}).get("passed_at_10") and not row["passed_at_10"]
        ),
        "validity_regression_count": sum(
            1 for row in rows if control_by_id.get(row["case_id"], {}).get("validity_ok") and not row["validity_ok"]
        ),
        "source_verification_proxy": sum(1 for row in rows if row["passed_at_10"]) / cases if cases else 1.0,
        "latency_ms": _latency(latencies),
        "warm_latency_ms": _latency(warm_latencies),
        "cold_start_count": sum(1 for row in rows if row.get("cold_start")),
        "by_type": by_type,
    }


def run_ablation(args: argparse.Namespace) -> dict[str, Any]:
    chunks = _load_jsonl(_release_paths(args.release_dir)["chunks"])
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    gold = load_gold(args.gold)
    if args.limit:
        gold = gold[: args.limit]
    rows_by_variant = {
        variant: _variant_rows(variant=variant, release_dir=args.release_dir, gold=gold, chunks_by_id=chunks_by_id, top_k=args.top_k)
        for variant in VARIANTS
    }
    control_rows = rows_by_variant[RETRIEVER_BM25_SAFE_ROUTER]
    metrics = {variant: _metrics(rows, control_rows if variant != RETRIEVER_BM25_SAFE_ROUTER else None) for variant, rows in rows_by_variant.items()}
    control_p95 = metrics[RETRIEVER_BM25_SAFE_ROUTER]["latency_ms"]["p95"]
    control_p99 = metrics[RETRIEVER_BM25_SAFE_ROUTER]["latency_ms"]["p99"]
    control_warm_p95 = metrics[RETRIEVER_BM25_SAFE_ROUTER]["warm_latency_ms"]["p95"]
    control_warm_p99 = metrics[RETRIEVER_BM25_SAFE_ROUTER]["warm_latency_ms"]["p99"]
    for variant, values in metrics.items():
        values["latency_p95_control_ratio"] = values["latency_ms"]["p95"] / control_p95 if control_p95 else 1.0
        values["latency_p99_control_ratio"] = values["latency_ms"]["p99"] / control_p99 if control_p99 else 1.0
        values["warm_latency_p95_control_ratio"] = values["warm_latency_ms"]["p95"] / control_warm_p95 if control_warm_p95 else 1.0
        values["warm_latency_p99_control_ratio"] = values["warm_latency_ms"]["p99"] / control_warm_p99 if control_warm_p99 else 1.0
    return {
        "campaign": "bm25_validity_location_locked_ablation",
        "release_dir": str(args.release_dir),
        "gold": str(args.gold),
        "top_k": args.top_k,
        "cases": len(gold),
        "variants": list(VARIANTS),
        "metrics": metrics,
        "rows": [row for rows in rows_by_variant.values() for row in rows],
        "scope": {
            "production_default_changed": False,
            "production_default": RETRIEVER_BM25_SAFE_ROUTER,
            "rollback_retriever": RETRIEVER_BM25_SAFE_ROUTER,
            "hybrid_vector_status": "design_only",
        },
    }


def write_artifacts(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (out_dir / "runs.jsonl").open("w", encoding="utf-8") as stream:
        for row in report["rows"]:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    lines = ["# BM25 validity location-locked ablation", ""]
    lines.append("| Variant | R@1 | R@5 | R@10 | MRR@10 | Wrong top-1 | Pass-to-fail | Validity reg | P95 ratio | P99 ratio | Warm P95 ratio | Warm P99 ratio |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for variant in report["variants"]:
        metrics = report["metrics"][variant]
        lines.append(
            f"| `{variant}` | {metrics['recall_at_1']:.3f} | {metrics['recall_at_5']:.3f} | {metrics['recall_at_10']:.3f} | "
            f"{metrics['mrr_at_10']:.3f} | {metrics['wrong_top1_exact_citation_count']} | "
            f"{metrics['pass_to_fail_regression_count']} | {metrics['validity_regression_count']} | "
            f"{metrics['latency_p95_control_ratio']:.3f} | {metrics['latency_p99_control_ratio']:.3f} | "
            f"{metrics['warm_latency_p95_control_ratio']:.3f} | {metrics['warm_latency_p99_control_ratio']:.3f} |"
        )
    (out_dir / "summary.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--limit", type=int, default=0)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_ablation(args)
    write_artifacts(report, args.out_dir)
    print(json.dumps({"cases": report["cases"], "metrics": report["metrics"], "out_dir": str(args.out_dir)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
