"""Run Expanded90 + P4 + Unseen Slang benchmark for candidate-onnx-v2 at reranker_threads=4."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import json
from pathlib import Path

from tools.eval import run_phase4_final_benchmark as p4bench
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RuntimeRetriever, RuntimeRetrieverConfig


REPO_ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = REPO_ROOT / "reports" / "overnight-2026-12-07" / "candidate-onnx-v2" / "model-int8.onnx"
OUT_DIR = Path(__file__).resolve().parent / "candidate_v2_t4_gate2"


class _NullV83Retriever:
    def retrieve(self, query: str, request_id: str = "", query_date: str | None = None):
        return {"retrieved_chunk_ids": [], "latency_ms": 0.0, "reranker": {"applied": False, "fallback": None, "latency_ms": 0.0}}


def build_t4_retriever(*, top_k: int, donor: RuntimeRetriever | None = None) -> RuntimeRetriever:
    cfg = RuntimeRetrieverConfig(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=p4bench.RUNTIME_CORPUS_PATH,
        top_k=top_k,
        candidate_k=50,
        reranker_enabled=True,
        reranker_model_path=MODEL_PATH,
        reranker_candidate_k=20,
        reranker_batch_size=4,
        reranker_max_latency_ms=15000.0,
        reranker_threads=4,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
    )
    retriever = RuntimeRetriever(cfg, reranker=donor.reranker if donor is not None else None)
    if donor is not None:
        retriever._chunks = donor.chunks
        retriever._chunks_by_id = donor.chunks_by_id
        retriever._chunks_by_article = donor.chunks_by_article
        retriever._index = donor.index
    else:
        _ = retriever.index
        _ = retriever.chunks_by_id
        _ = retriever.chunks_by_article
        _ = retriever.reranker
    return retriever


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cases = p4bench.load_expanded90_cases()
    suite = p4bench.build_unseen_slang_suite(expanded90_cases=cases)
    p4_ret = build_t4_retriever(top_k=20)
    p4_rt = build_t4_retriever(top_k=10, donor=p4_ret)
    gen = p4bench.OfflineGroundedGenerator(strict_overlap_refusal=True)
    with p4bench.temporary_env(p4bench.PHASE2_RUNTIME_ENV):
        runtime = p4bench.build_phase2_runtime(
            base_retriever=p4_rt,
            chunks_path=p4bench.RUNTIME_CORPUS_PATH,
            model_path=MODEL_PATH,
            reranker_max_latency_ms=15000.0,
            generator=gen,
        )
        exp90 = p4bench.run_expanded90_benchmark(
            cases=cases,
            v83_retriever=_NullV83Retriever(),
            p4_retriever=p4_ret,
            runtime=runtime,
        )
        unseen = p4bench.run_unseen_slang_benchmark(suite=suite, p4_retriever=p4_rt, runtime=runtime)
    s = exp90["summary"]
    payload = {
        "model_path": MODEL_PATH.relative_to(REPO_ROOT).as_posix(),
        "reranker_threads": 4,
        "v1_0_p4": s["v1_0_p4"],
        "multi_claim_v1_0_p4": s["multi_claim_slice"]["v1_0_p4"],
        "phase2_gates": s["phase2_gates"],
        "unseen_slang_suite": unseen["summary"],
    }
    (OUT_DIR / "summary_t4.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "unit_recall_at_10": s["v1_0_p4"]["unit_recall_at_10"],
        "unit_all_hit_at_10": s["v1_0_p4"]["unit_all_hit_at_10"],
        "unit_mrr_at_10": s["v1_0_p4"]["unit_mrr_at_10"],
        "unit_ndcg_at_10": s["v1_0_p4"]["unit_ndcg_at_10"],
        "latency_ms_p50": s["v1_0_p4"]["latency_ms_p50"],
        "latency_ms_p95": s["v1_0_p4"]["latency_ms_p95"],
        "exceeded_5000ms_count": s["v1_0_p4"]["exceeded_5000ms_count"],
        "multi_claim_p95_ms": s["multi_claim_slice"]["v1_0_p4"]["latency_ms_p95"],
        "answerable_completed": s["phase2_gates"]["answerable_completed"],
        "unseen_passed": unseen["summary"]["passed"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
