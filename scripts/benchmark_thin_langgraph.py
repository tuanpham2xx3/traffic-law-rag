"""Benchmark the bounded real LangGraph runtime against captured B3 metrics."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any

from traffic_rag.orchestration.thin_langgraph import ThinLangGraphRuntime


BASELINE = "bm25_location_locked_structural_completion"


def summarize(cases: list[dict[str, Any]], results: list[dict[str, Any]]) -> dict[str, Any]:
    any_hits = all_hits = 0
    recall = mrr = doc_recall = 0.0
    latencies: list[float] = []
    routes: Counter[str] = Counter()
    failures: list[str] = []
    for case, result in zip(cases, results):
        rows = result.get("ranked_rows", [])
        ranked = [str(row.get("chunk_id")) for row in rows]
        ranked_docs = {str(row.get("doc_id")) for row in rows}
        positions = {chunk_id: rank for rank, chunk_id in enumerate(ranked, start=1)}
        relevant = [str(value) for value in case.get("relevant_chunk_ids", [])]
        expected_docs = [str(value) for value in case.get("expected_doc_ids", [])]
        matched = [chunk_id for chunk_id in relevant if chunk_id in positions]
        any_hits += int(bool(matched))
        all_case = len(matched) == len(relevant) if relevant else True
        all_hits += int(all_case)
        recall += len(matched) / len(relevant) if relevant else 1.0
        first_rank = min((positions[value] for value in matched), default=0)
        mrr += 1.0 / first_rank if first_rank else 0.0
        doc_recall += (
            sum(doc_id in ranked_docs for doc_id in expected_docs) / len(expected_docs)
            if expected_docs
            else 1.0
        )
        latencies.append(float(result.get("latency_ms") or 0.0))
        routes[str(result.get("underlying_retriever"))] += 1
        if not all_case:
            failures.append(str(case["id"]))
    count = len(cases)
    ordered = sorted(latencies)
    return {
        "cases": count,
        "any_recall_at_10": any_hits / count,
        "all_recall_at_10": all_hits / count,
        "mean_relevant_chunk_recall_at_10": recall / count,
        "mean_supporting_doc_recall_at_10": doc_recall / count,
        "mrr_at_10": mrr / count,
        "latency_ms_avg": mean(latencies),
        "latency_ms_p95": ordered[min(count - 1, int(count * 0.95))],
        "model_calls": sum(int(result.get("model_calls") or 0) for result in results),
        "fallback_count": sum(bool(result.get("fallback_used")) for result in results),
        "route_counts": dict(routes),
        "all_recall_failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    source = json.loads(args.report.read_text(encoding="utf-8"))
    runtime = ThinLangGraphRuntime(args.chunks, top_k=10, candidate_k=50)
    output: dict[str, Any] = {
        "implementation": "langgraph.StateGraph",
        "graph": ["START", "classify", "retrieve", "finalize", "END"],
        "bounded": True,
        "max_model_calls_per_request": 0,
        "datasets": {},
    }
    for dataset_name, dataset in source["datasets"].items():
        cases = [row for row in dataset["results"] if row["variant"] == BASELINE]
        results = [runtime.invoke(case["query"]) for case in cases]
        output["datasets"][dataset_name] = {
            "baseline": dataset["summary"][BASELINE],
            "thin_langgraph": summarize(cases, results),
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
