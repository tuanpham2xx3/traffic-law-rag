"""Benchmark leak-aware hybrid candidate retrieval followed by the ONNX reranker."""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path
from typing import Any

from traffic_eval.retrieval.ablation import rrf_merge
from traffic_eval.retrieval.embedding_vector_ablation import (
    E5BuildConfig,
    E5_METHOD,
    build_vector_retriever,
)
from traffic_rag.runtime.onnx_reranker import OnnxCrossEncoderReranker
from traffic_rag.runtime.retriever import (
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
    run_variant,
)


DEFAULT_REPORT = Path(
    "data/laws/workspace_v2/eval/retrieval_improvement_20260924/runtime_variant_matrix.json"
)
DEFAULT_CHUNKS = Path("data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl")
DEFAULT_TEST_SPLIT = Path(
    "data/laws/workspace_v2/colab/traffic-rag-reranker-v1/bundle/test.jsonl"
)
DEFAULT_E5_CACHE = Path("data/laws/workspace_v2/vectors/e5_base")
DEFAULT_MODEL = Path("models/legal-reranker-int8/model-int8.onnx")
DEFAULT_OUTPUT = Path("data/laws/workspace_v2/eval/hybrid_onnx_reranker_20260924")


VARIANT_WEIGHTS: dict[str, tuple[float, ...]] = {
    "structural": (1.0,),
    "structural_e5": (1.0, 1.0),
    "structural_1p5_e5": (1.5, 1.0),
    "bm25_1p5_e5": (1.5, 1.0),
    "structural_bm25_e5": (1.0, 1.0, 1.0),
}


def load_unique_cases(report_path: Path) -> list[dict[str, Any]]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    cases: dict[str, dict[str, Any]] = {}
    for dataset in report["datasets"].values():
        for row in dataset.get("results", []):
            case_id = str(row["id"])
            cases.setdefault(
                case_id,
                {
                    "id": case_id,
                    "query": str(row["query"]),
                    "dataset": str(row.get("dataset") or "unknown"),
                    "category": str(row.get("category") or "uncategorized"),
                    "expected_doc_ids": [str(value) for value in row.get("expected_doc_ids", [])],
                    "relevant_chunk_ids": [str(value) for value in row.get("relevant_chunk_ids", [])],
                },
            )
    return [cases[key] for key in sorted(cases)]


def load_split_ids(path: Path) -> set[str]:
    return {
        str(json.loads(line)["id"])
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def metric_row(case: dict[str, Any], rows: list[dict[str, Any]], *, candidate_ids: list[str]) -> dict[str, Any]:
    relevant = set(case["relevant_chunk_ids"])
    ranked_ids = [str(row["chunk_id"]) for row in rows[:10]]
    ranks = [index for index, chunk_id in enumerate(ranked_ids, start=1) if chunk_id in relevant]
    matched = relevant.intersection(ranked_ids)
    candidate_relevant = relevant.intersection(candidate_ids)
    return {
        "id": case["id"],
        "query": case["query"],
        "dataset": case["dataset"],
        "category": case["category"],
        "relevant_chunk_ids": sorted(relevant),
        "candidate_chunk_ids": candidate_ids,
        "ranked_chunk_ids": ranked_ids,
        "rank": min(ranks) if ranks else None,
        "reciprocal_rank": 1.0 / min(ranks) if ranks else 0.0,
        "hit_at_1": bool(ranks and min(ranks) == 1),
        "hit_at_5": bool(ranks and min(ranks) <= 5),
        "all_recall_at_10": matched == relevant,
        "candidate_all_recall": candidate_relevant == relevant,
        "failure_bucket": (
            "candidate_miss"
            if candidate_relevant != relevant
            else "reranker_miss_top10"
            if matched != relevant
            else "reranker_wrong_top1"
            if not (ranks and min(ranks) == 1)
            else "pass"
        ),
    }


def summarize(rows: list[dict[str, Any]], latencies_ms: list[float] | None = None) -> dict[str, Any]:
    if not rows:
        return {"cases": 0}
    result = {
        "cases": len(rows),
        "mrr_at_10": sum(float(row["reciprocal_rank"]) for row in rows) / len(rows),
        "hit_at_1": sum(bool(row["hit_at_1"]) for row in rows) / len(rows),
        "hit_at_5": sum(bool(row["hit_at_5"]) for row in rows) / len(rows),
        "all_recall_at_10": sum(bool(row["all_recall_at_10"]) for row in rows) / len(rows),
        "candidate_all_recall": sum(bool(row["candidate_all_recall"]) for row in rows) / len(rows),
        "failure_buckets": {
            bucket: sum(row["failure_bucket"] == bucket for row in rows)
            for bucket in ("candidate_miss", "reranker_miss_top10", "reranker_wrong_top1", "pass")
        },
    }
    if latencies_ms:
        ordered = sorted(latencies_ms)
        result["latency_p50_ms"] = statistics.median(ordered)
        result["latency_p95_ms"] = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    return result


def candidate_sets(
    query: str,
    *,
    runtime: RuntimeRetriever,
    e5: Any,
    depth: int,
) -> dict[str, list[dict[str, Any]]]:
    structural, _ = run_variant(
        variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
        query=query,
        index=runtime.index,
        top_k=depth,
        candidate_k=max(50, depth),
    )
    bm25, _ = run_variant(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        query=query,
        index=runtime.index,
        top_k=depth,
        candidate_k=max(50, depth),
    )
    dense = e5.search(query, top_k=depth)
    sources = {
        "structural": [structural],
        "structural_e5": [structural, dense],
        "structural_1p5_e5": [structural, dense],
        "bm25_1p5_e5": [bm25, dense],
        "structural_bm25_e5": [structural, bm25, dense],
    }
    return {
        name: rrf_merge(rankings, top_k=depth, weights=list(VARIANT_WEIGHTS[name]))
        for name, rankings in sources.items()
    }


def run(args: argparse.Namespace) -> dict[str, Any]:
    cases = load_unique_cases(args.report)
    test_ids = load_split_ids(args.test_split)
    runtime = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=RETRIEVER_STRUCTURAL_FRAMEWORK_RRF_CANDIDATE,
            chunks_path=args.chunks,
            top_k=args.top_k,
            candidate_k=max(50, args.candidate_depth),
        )
    )
    e5 = build_vector_retriever(
        E5_METHOD,
        runtime.chunks,
        e5_config=E5BuildConfig(
            cache_dir=args.e5_cache,
            model_cache_dir=args.e5_model_cache,
            device="cpu",
            local_files_only=args.local_files_only,
            show_progress_bar=False,
        ),
    )
    reranker = OnnxCrossEncoderReranker(
        args.model,
        batch_size=args.batch_size,
        intra_op_threads=args.threads,
    )

    candidates: dict[str, dict[str, list[dict[str, Any]]]] = {}
    candidate_latencies: dict[str, list[float]] = {name: [] for name in VARIANT_WEIGHTS}
    for case in cases:
        started = time.perf_counter()
        variants = candidate_sets(case["query"], runtime=runtime, e5=e5, depth=args.candidate_depth)
        elapsed = (time.perf_counter() - started) * 1000
        candidates[case["id"]] = variants
        for name in variants:
            candidate_latencies[name].append(elapsed)

    candidate_scores = {}
    for name in VARIANT_WEIGHTS:
        rows = []
        for case in cases:
            candidate_ids = [str(row["chunk_id"]) for row in candidates[case["id"]][name]]
            rows.append(metric_row(case, candidates[case["id"]][name][: args.top_k], candidate_ids=candidate_ids))
        candidate_scores[name] = summarize(rows, candidate_latencies[name])

    selected = sorted(
        VARIANT_WEIGHTS,
        key=lambda name: (
            -float(candidate_scores[name]["candidate_all_recall"]),
            -float(candidate_scores[name]["mrr_at_10"]),
            name,
        ),
    )[: args.rerank_top_variants]

    reranked: dict[str, Any] = {}
    all_details: dict[str, list[dict[str, Any]]] = {}
    for name in selected:
        details = []
        latencies = []
        for case in cases:
            candidate_rows = candidates[case["id"]][name]
            candidate_ids = [str(row["chunk_id"]) for row in candidate_rows]
            started = time.perf_counter()
            ranked = reranker.rerank(
                case["query"],
                candidate_rows,
                runtime.chunks_by_id,
                top_k=args.top_k,
            )
            latencies.append((time.perf_counter() - started) * 1000)
            details.append(metric_row(case, ranked, candidate_ids=candidate_ids))
        all_details[name] = details
        reranked[name] = {
            "all_104": summarize(details, latencies),
            "heldout_16": summarize([row for row in details if row["id"] in test_ids]),
        }

    report = {
        "protocol": {
            "cases": len(cases),
            "heldout_case_ids": sorted(test_ids),
            "candidate_depth": args.candidate_depth,
            "top_k": args.top_k,
            "selected_for_rerank": selected,
            "warning": "all_104 includes training cases; heldout_16 is the unbiased model comparison",
        },
        "candidate_stage": candidate_scores,
        "reranked": reranked,
        "details": all_details,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "benchmark.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS)
    parser.add_argument("--test-split", type=Path, default=DEFAULT_TEST_SPLIT)
    parser.add_argument("--e5-cache", type=Path, default=DEFAULT_E5_CACHE)
    parser.add_argument("--e5-model-cache", type=Path, default=Path(".cache/huggingface"))
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--candidate-depth", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rerank-top-variants", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--local-files-only", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    result = run(parse_args())
    print(json.dumps({"candidate_stage": result["candidate_stage"], "reranked": result["reranked"]}, indent=2))
