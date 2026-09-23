"""Evaluate membership-preserving deterministic rerank presets."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from statistics import mean
from typing import Any

from traffic_rag.runtime.legal_reranker import PRESETS, rerank_top_k
from traffic_rag.runtime.retriever import (
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    run_variant,
)


BASELINE = "bm25_location_locked_structural_completion"


def metrics(cases: list[dict[str, Any]], rankings: dict[str, list[str]], latencies: list[float]) -> dict[str, Any]:
    any_hits = all_hits = 0
    recall = mrr = 0.0
    for case in cases:
        ranked = rankings[case["id"]]
        positions = {value: rank for rank, value in enumerate(ranked, start=1)}
        relevant = [str(value) for value in case.get("relevant_chunk_ids", [])]
        matched = [value for value in relevant if value in positions]
        any_hits += int(bool(matched))
        all_hits += int(len(matched) == len(relevant))
        recall += len(matched) / len(relevant)
        first = min((positions[value] for value in matched), default=0)
        mrr += 1.0 / first if first else 0.0
    count = len(cases)
    ordered = sorted(latencies)
    return {
        "cases": count,
        "any_recall_at_10": any_hits / count,
        "all_recall_at_10": all_hits / count,
        "mean_relevant_chunk_recall_at_10": recall / count,
        "mrr_at_10": mrr / count,
        "rerank_latency_ms_avg": mean(latencies),
        "rerank_latency_ms_p95": ordered[min(count - 1, int(count * 0.95))],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.report.read_text(encoding="utf-8"))
    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
            chunks_path=args.chunks,
            top_k=10,
            candidate_k=50,
        )
    )
    output: dict[str, Any] = {"membership_preserving": True, "datasets": {}}
    for dataset_name, dataset in source["datasets"].items():
        cases = [row for row in dataset["results"] if row["variant"] == BASELINE]
        raw_rows = {}
        for case in cases:
            rows = run_variant(
                variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
                query=case["query"],
                index=retriever.index,
                top_k=10,
                candidate_k=50,
            )[0]
            raw_rows[case["id"]] = [
                {**retriever.chunks_by_id.get(str(row["chunk_id"]), {}), **row}
                for row in rows
            ]
        variants = {}
        for preset in PRESETS:
            rankings = {}
            latencies = []
            for case in cases:
                started = time.perf_counter()
                rows = rerank_top_k(case["query"], raw_rows[case["id"]], preset=preset)
                latencies.append((time.perf_counter() - started) * 1000)
                rankings[case["id"]] = [str(row["chunk_id"]) for row in rows]
            variants[preset] = metrics(cases, rankings, latencies)
        output["datasets"][dataset_name] = variants
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
