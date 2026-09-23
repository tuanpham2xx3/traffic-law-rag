"""Compare BM25 text/query strategies and rank fusion on one fixed Gold set."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_eval.retrieval.ablation import evaluate_case, load_gold_cases, load_jsonl, rrf_merge, summarize_results


TEXT_MODES = ("text_only", "enriched_text_lite", "enriched_text_full")
QUERY_STRATEGIES = ("base", "normalized", "normalized_rerank")


def run_matrix(*, chunks_path: Path, gold_path: Path, top_k: int, candidate_k: int) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    cases = load_gold_cases([gold_path])
    indexes = {mode: build_bm25_index(chunks, text_mode=mode) for mode in TEXT_MODES}
    variants = [f"{mode}::{strategy}" for mode in TEXT_MODES for strategy in QUERY_STRATEGIES]
    variants += [
        "rrf::lite_base+lite_normalized",
        "rrf::lite_base+full_base",
        "rrf::lite_base+text_base",
        "rrf::lite_normalized+full_normalized",
        "rrf::all_base",
    ]
    results: list[dict[str, Any]] = []
    for case in cases:
        query = str(case["query"])
        cached: dict[tuple[str, str], list[dict[str, Any]]] = {}

        def rows(mode: str, strategy: str) -> list[dict[str, Any]]:
            key = (mode, strategy)
            if key not in cached:
                cached[key] = search(indexes[mode], query, top_k=candidate_k, query_strategy=strategy)
            return cached[key]

        for variant in variants:
            started = time.perf_counter()
            if variant.startswith("rrf::"):
                name = variant.removeprefix("rrf::")
                pairs = {
                    "lite_base+lite_normalized": [("enriched_text_lite", "base"), ("enriched_text_lite", "normalized")],
                    "lite_base+full_base": [("enriched_text_lite", "base"), ("enriched_text_full", "base")],
                    "lite_base+text_base": [("enriched_text_lite", "base"), ("text_only", "base")],
                    "lite_normalized+full_normalized": [("enriched_text_lite", "normalized"), ("enriched_text_full", "normalized")],
                    "all_base": [("enriched_text_lite", "base"), ("enriched_text_full", "base"), ("text_only", "base")],
                }[name]
                found = rrf_merge([rows(mode, strategy) for mode, strategy in pairs], top_k=top_k)
            else:
                mode, strategy = variant.split("::", 1)
                found = rows(mode, strategy)[:top_k]
            elapsed = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, found, top_k=top_k, elapsed_ms=elapsed, filters={"variant": variant})
            result["variant"] = variant
            results.append(result)
    summary = {
        variant: summarize_results([row for row in results if row["variant"] == variant])
        for variant in variants
    }
    best = max(
        variants,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mrr_at_10"],
        ),
    )
    return {
        "schema_version": "bm25-strategy-matrix-v1",
        "chunks": str(chunks_path),
        "gold": str(gold_path),
        "case_count": len(cases),
        "top_k": top_k,
        "candidate_k": candidate_k,
        "best_variant": best,
        "summary": summary,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=30)
    args = parser.parse_args()
    report = run_matrix(
        chunks_path=args.chunks,
        gold_path=args.gold,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"best_variant": report["best_variant"], "summary": report["summary"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
