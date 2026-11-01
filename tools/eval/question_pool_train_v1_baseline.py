from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import threading
import time
from pathlib import Path
from typing import Any

from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VALIDATION = ROOT / "reports/question-pool-train-v1-dataset-v1/validation.jsonl"
DEFAULT_CORPUS = Path(
    r"C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl"
)
DEFAULT_MODEL = Path(
    r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\model-int8.onnx"
)
DEFAULT_OUTPUT = ROOT / "reports/question-pool-train-v1-baseline-v1"


class BaselineGateError(ValueError):
    """An evaluation request violates the frozen baseline contract."""


class _RssSampler:
    def __init__(self, interval_seconds: float = 0.025) -> None:
        self.interval_seconds = interval_seconds
        self.samples: list[int] = []
        self._stop = threading.Event()
        try:
            import psutil

            self._process = psutil.Process()
        except ImportError:
            self._process = None
        self._thread: threading.Thread | None = None

    def _sample(self) -> None:
        while not self._stop.is_set():
            if self._process is not None:
                self.samples.append(int(self._process.memory_info().rss))
            self._stop.wait(self.interval_seconds)

    def start(self) -> None:
        if self._process is not None:
            self._thread = threading.Thread(target=self._sample, name="baseline-rss-sampler", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)

    @property
    def peak_mb(self) -> float | None:
        return max(self.samples) / (1024 * 1024) if self.samples else None


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def validate_eval_role(role: str) -> str:
    normalized = role.strip().lower()
    if normalized == "test":
        raise BaselineGateError("test_set_must_remain_sealed")
    if normalized != "validation":
        raise BaselineGateError(f"unsupported_eval_role:{normalized}")
    return normalized


def compute_ranking_metrics(rows: list[dict[str, Any]], *, k: int) -> dict[str, Any]:
    if not rows:
        raise BaselineGateError("ranking_metric_denominator_empty")
    if k < 1:
        raise BaselineGateError("ranking_metric_k_invalid")
    hits = 0
    reciprocal_rank = 0.0
    ndcg_sum = 0.0
    for row in rows:
        relevant = set(row.get("relevant_chunk_ids") or [])
        ranked = list(row.get("ranked_chunk_ids") or [])[:k]
        ranks = [index + 1 for index, chunk_id in enumerate(ranked) if chunk_id in relevant]
        if ranks:
            hits += 1
            reciprocal_rank += 1.0 / ranks[0]
        dcg = sum(1.0 / math.log2(rank + 1) for rank in ranks)
        ideal = sum(1.0 / math.log2(index + 2) for index in range(min(len(relevant), k)))
        ndcg_sum += dcg / ideal if ideal else 0.0
    denominator = len(rows)
    return {
        "hits": hits,
        "denominator": denominator,
        "recall": hits / denominator,
        "mrr": reciprocal_rank / denominator,
        "ndcg": ndcg_sum / denominator,
        "retrieval_misses": denominator - hits,
    }


def decompose_ranking_failures(
    rows: list[dict[str, Any]], *, candidate_k: int, final_k: int
) -> dict[str, list[str]]:
    if candidate_k < 1 or final_k < 1:
        raise BaselineGateError("failure_decomposition_k_invalid")
    retrieval_misses: list[str] = []
    reranker_misses: list[str] = []
    topk_regressions: list[str] = []
    for row in rows:
        case_id = str(row.get("case_id") or "")
        relevant = set(row.get("relevant_chunk_ids") or [])
        candidates = list(row.get("candidate_pool_ids") or [])
        reranked = list(row.get("reranked_top_ids") or [])
        if not relevant:
            raise BaselineGateError("relevant_chunk_ids_missing")
        if not set(candidates[:candidate_k]) & relevant:
            retrieval_misses.append(case_id)
        elif not set(reranked[:final_k]) & relevant:
            reranker_misses.append(case_id)
        if set(candidates[:final_k]) & relevant and not set(reranked[:final_k]) & relevant:
            topk_regressions.append(case_id)
    return {
        "retrieval_misses": retrieval_misses,
        "reranker_misses_after_retrieval": reranker_misses,
        "topk_regressions": topk_regressions,
    }


def build_selection_contract(summary: dict[str, Any]) -> dict[str, Any]:
    baseline = summary["conditional_reranking_top10"]
    minimum_delta = 0.02
    target = baseline["ndcg"] + minimum_delta
    return {
        "schema": "question-pool-train-v1-model-selection-contract-v1",
        "primary_metric": "validation conditional reranker nDCG@10",
        "baseline_value": baseline["ndcg"],
        "minimum_absolute_improvement": minimum_delta,
        "minimum_candidate_value": target,
        "metric_maximum": 1.0,
        "feasibility_gate": "STOP_NOT_MET_VALIDATION_HEADROOM" if target > 1.0 else "PASS_SELECTION_TARGET_FEASIBILITY",
        "candidate_selection_allowed": target <= 1.0,
        "non_regression_gates": {
            "candidate_recall_at_20": summary["candidate_retrieval"]["20"]["recall"],
            "reranked_recall_at_10": baseline["recall"],
            "require_no_validation_case_top10_regression": True,
            "require_zero_reranker_fallbacks": True,
        },
        "validation_case_count": summary["case_count"],
        "validation_scope": summary["scope"],
        "test_policy": "Keep sealed during model selection; open once only after candidate and release manifest are frozen.",
        "threshold_basis": "Conservative project decision for this small fixed validation set; not a published universal threshold.",
        "baseline_model_sha256": summary["baseline_model_sha256"],
        "sealed_test_gold_contents_opened": False,
    }


def run_baseline(
    *,
    validation_path: Path = DEFAULT_VALIDATION,
    corpus_path: Path = DEFAULT_CORPUS,
    model_path: Path = DEFAULT_MODEL,
    output_dir: Path = DEFAULT_OUTPUT,
    eval_role: str = "validation",
    candidate_k: int = 50,
    reranker_k: int = 20,
    top_k: int = 10,
    batch_size: int = 4,
    threads: int = 2,
    max_latency_ms: float = 5000,
) -> dict[str, Any]:
    validate_eval_role(eval_role)
    for name, path in (("validation", validation_path), ("corpus", corpus_path), ("reranker_model", model_path)):
        if not path.is_file():
            raise BaselineGateError(f"input_missing:{name}")
    validation = _read_jsonl(validation_path)
    chunks = _read_jsonl(corpus_path)
    chunks_by_id = {row["chunk_id"]: row for row in chunks}
    if not validation:
        raise BaselineGateError("validation_empty")
    if len(chunks_by_id) != len(chunks):
        raise BaselineGateError("duplicate_corpus_chunk_id")
    for case in validation:
        if not case.get("case_id") or not case.get("query") or not case.get("relevant_chunk_ids"):
            raise BaselineGateError("validation_case_incomplete")
        for binding in case.get("source_bindings", []):
            source = chunks_by_id.get(binding["chunk_id"])
            if source is None:
                raise BaselineGateError(f"validation_relevant_chunk_missing:{case['case_id']}:{binding['chunk_id']}")
            text = str(source.get("text") or source.get("content") or "")
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != binding.get("text_sha256"):
                raise BaselineGateError(f"validation_source_hash_mismatch:{case['case_id']}:{binding['chunk_id']}")

    retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant="bm25_safe_router",
            chunks_path=corpus_path,
            top_k=top_k,
            candidate_k=candidate_k,
            reranker_enabled=True,
            reranker_model_path=model_path,
            reranker_candidate_k=reranker_k,
            reranker_batch_size=batch_size,
            reranker_threads=threads,
            reranker_max_latency_ms=max_latency_ms,
        )
    )
    if retriever.chunks != chunks:
        raise BaselineGateError("runtime_corpus_mismatch")

    results: list[dict[str, Any]] = []
    rss_sampler = _RssSampler()
    rss_sampler.start()
    try:
        for case in validation:
            result = retriever.retrieve(case["query"])
            pool_ids = result["candidate_pool_ids"]
            reranked_ids = [row["chunk_id"] for row in result["ranked_chunks"]]
            relevant = set(case["relevant_chunk_ids"])
            reranker = result["reranker"]
            results.append(
                {
                    "case_id": case["case_id"],
                    "query": case["query"],
                    "relevant_chunk_ids": sorted(relevant),
                    "candidate_pool_ids": pool_ids,
                    "reranked_top_ids": reranked_ids,
                    "candidate_hit_at_10": bool(set(pool_ids[:10]) & relevant),
                    "candidate_hit_at_20": bool(set(pool_ids[:20]) & relevant),
                    "candidate_hit_at_50": bool(set(pool_ids[:50]) & relevant),
                    "reranked_hit_at_10": bool(set(reranked_ids[:10]) & relevant),
                    "candidate_first_relevant_rank": next(
                        (index + 1 for index, chunk_id in enumerate(pool_ids) if chunk_id in relevant), None
                    ),
                    "reranked_first_relevant_rank": next(
                        (index + 1 for index, chunk_id in enumerate(reranked_ids) if chunk_id in relevant), None
                    ),
                    "latency_ms": result["latency_ms"],
                    "reranker": reranker,
                }
            )
    finally:
        rss_sampler.stop()

    candidate_rows = [
        {"case_id": row["case_id"], "relevant_chunk_ids": row["relevant_chunk_ids"], "ranked_chunk_ids": row["candidate_pool_ids"]}
        for row in results
    ]
    reranked_rows = [
        {"case_id": row["case_id"], "relevant_chunk_ids": row["relevant_chunk_ids"], "ranked_chunk_ids": row["reranked_top_ids"]}
        for row in results
    ]
    conditional = [row for row in results if row["candidate_hit_at_50"] and row["reranker"].get("applied") is True]
    conditional_rows = [
        {"case_id": row["case_id"], "relevant_chunk_ids": row["relevant_chunk_ids"], "ranked_chunk_ids": row["reranked_top_ids"]}
        for row in conditional
    ]
    end_to_end_latency = sorted(row["latency_ms"] for row in results)
    reranker_latency = sorted(float(row["reranker"].get("latency_ms", 0)) for row in results)
    summary = {
        "schema": "question-pool-train-v1-validation-reranker-baseline-v1",
        "scope": "source-relative pinned validation only; no test data; candidate and conditional reranking metrics are separated",
        "eval_role": "validation",
        "retriever": "bm25_safe_router",
        "baseline_model_sha256": _sha256(model_path),
        "baseline_tokenizer_sha256": _sha256(model_path.parent / "tokenizer.json"),
        "case_count": len(results),
        "unique_relevant_chunk_count": len({chunk_id for row in results for chunk_id in row["relevant_chunk_ids"]}),
        "candidate_retrieval": {str(k): compute_ranking_metrics(candidate_rows, k=k) for k in (10, 20, 50)},
        "conditional_reranking_top10": compute_ranking_metrics(conditional_rows, k=top_k),
        "conditional_reranking_denominator": len(conditional_rows),
        "end_to_end_top10": compute_ranking_metrics(reranked_rows, k=top_k),
        "reranker_applied_cases": sum(row["reranker"].get("applied") is True for row in results),
        "reranker_fallback_cases": sum(row["reranker"].get("applied") is not True for row in results),
        "reranker_latency_p50_ms": statistics.median(reranker_latency),
        "reranker_latency_p95_ms": reranker_latency[math.ceil(len(reranker_latency) * 0.95) - 1],
        "end_to_end_latency_p50_ms": statistics.median(end_to_end_latency),
        "end_to_end_latency_p95_ms": end_to_end_latency[math.ceil(len(end_to_end_latency) * 0.95) - 1],
        "sampled_peak_rss_mb": rss_sampler.peak_mb,
        "rss_sampling": "process RSS sampled every 25 ms during evaluation; high-water sample, not system-wide RAM",
        "retrieval_misses_at_50": [row["case_id"] for row in results if not row["candidate_hit_at_50"]],
        "failure_decomposition": decompose_ranking_failures(
            results, candidate_k=candidate_k, final_k=top_k
        ),
        "sealed_test_gold_contents_opened": False,
        "provider_calls": 0,
        "legal_validity_certified": False,
    }
    _write_jsonl(output_dir / "per-query.jsonl", results)
    _write_json(output_dir / "summary.json", summary)
    selection_contract = build_selection_contract(summary)
    _write_json(output_dir / "selection-contract.json", selection_contract)
    manifest = {
        "schema": "question-pool-train-v1-validation-reranker-baseline-manifest-v1",
        "inputs": {
            "validation_sha256": _sha256(validation_path),
            "corpus_sha256": _sha256(corpus_path),
            "model_sha256": _sha256(model_path),
            "tokenizer_sha256": _sha256(model_path.parent / "tokenizer.json"),
        },
        "outputs": {
            "per-query.jsonl": _sha256(output_dir / "per-query.jsonl"),
            "summary.json": _sha256(output_dir / "summary.json"),
            "selection-contract.json": _sha256(output_dir / "selection-contract.json"),
        },
        "eval_role": "validation",
        "sealed_test_gold_contents_opened": False,
    }
    _write_json(output_dir / "manifest.json", manifest)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate BM25 retrieval and the current ONNX reranker on frozen validation only.")
    parser.add_argument("--validation", type=Path, default=DEFAULT_VALIDATION)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--eval-role", default="validation")
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--reranker-k", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--max-latency-ms", type=float, default=5000)
    args = parser.parse_args()
    summary = run_baseline(
        validation_path=args.validation,
        corpus_path=args.corpus,
        model_path=args.model,
        output_dir=args.output_dir,
        eval_role=args.eval_role,
        candidate_k=args.candidate_k,
        reranker_k=args.reranker_k,
        top_k=args.top_k,
        batch_size=args.batch_size,
        threads=args.threads,
        max_latency_ms=args.max_latency_ms,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
