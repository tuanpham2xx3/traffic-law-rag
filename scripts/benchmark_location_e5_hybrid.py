"""Evaluate E5 only as a guarded supplement to location-locked BM25."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.retrieval.ablation import evaluate_case, load_gold_cases, load_jsonl, summarize_results
from traffic_eval.retrieval.embedding_vector_ablation import E5BuildConfig, E5_METHOD, build_vector_retriever
from traffic_rag.runtime.pre_langgraph_retriever import resolve_legal_scope, search_document_locked


def _fuse(bm25: list[dict[str, Any]], dense: list[dict[str, Any]], *, top_k: int, bm25_weight: float) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    scores: dict[str, float] = {}
    for weight, branch in ((bm25_weight, bm25), (1.0, dense)):
        for rank, row in enumerate(branch, start=1):
            chunk_id = str(row["chunk_id"])
            rows.setdefault(chunk_id, dict(row))
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (60 + rank)
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    # Exact lexical rank one is a safety anchor for citations and identifiers.
    if bm25:
        anchor = str(bm25[0]["chunk_id"])
        ordered = [anchor, *(chunk_id for chunk_id in ordered if chunk_id != anchor)]
    return [{**rows[chunk_id], "score": scores[chunk_id], "retriever": "location_e5_rrf"} for chunk_id in ordered[:top_k]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--gold", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args()

    chunks = load_jsonl(args.chunks)
    cases = load_gold_cases(args.gold)
    bm25_index = build_bm25_index(chunks, text_mode="text_only")
    dense = build_vector_retriever(E5_METHOD, chunks, e5_config=E5BuildConfig(
        cache_dir=args.cache_dir, device=args.device, local_files_only=True, show_progress_bar=False,
    ))
    variants = {"location_bm25": None, "location_e5_rrf_2x": 2.0, "location_e5_rrf_3x": 3.0, "location_e5_rrf_4x": 4.0}
    results: dict[str, list[dict[str, Any]]] = {name: [] for name in variants}
    for case in cases:
        query = str(case["query"])
        started = time.perf_counter()
        lexical, trace = search_document_locked(bm25_index, query, top_k=args.top_k)
        lexical_ms = (time.perf_counter() - started) * 1000
        results["location_bm25"].append(evaluate_case(case, lexical, top_k=args.top_k, elapsed_ms=lexical_ms, filters=trace))
        scope = resolve_legal_scope(query, bm25_index)
        started = time.perf_counter()
        dense_rows = dense.search(query, top_k=args.top_k * 2, doc_id=scope.doc_id)
        dense_ms = (time.perf_counter() - started) * 1000
        for name, weight in variants.items():
            if weight is None:
                continue
            fused = _fuse(lexical, dense_rows, top_k=args.top_k, bm25_weight=weight)
            results[name].append(evaluate_case(case, fused, top_k=args.top_k, elapsed_ms=lexical_ms + dense_ms,
                                               filters={"doc_id": scope.doc_id, "bm25_weight": weight}))
    summary = {name: summarize_results(rows) for name, rows in results.items()}
    baseline = {str(row["id"]): bool(row["all_relevant_at_10"]) for row in results["location_bm25"]}
    comparisons = {}
    for name, rows in results.items():
        if name == "location_bm25":
            continue
        after = {str(row["id"]): bool(row["all_relevant_at_10"]) for row in rows}
        comparisons[name] = {
            "fixed": sorted(case_id for case_id in baseline if not baseline[case_id] and after[case_id]),
            "regressed": sorted(case_id for case_id in baseline if baseline[case_id] and not after[case_id]),
        }
    report = {"chunk_count": len(chunks), "case_count": len(cases), "build_stats": dense.stats.__dict__,
              "summary": summary, "comparisons": comparisons, "results": results}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"build_stats": report["build_stats"], "summary": summary, "comparisons": comparisons}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
