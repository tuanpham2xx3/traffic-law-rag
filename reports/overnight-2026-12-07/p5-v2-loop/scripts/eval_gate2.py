"""Gate 2 evaluator: Expanded90 + P4 + Unseen Slang (+ optional load test) for any ONNX model."""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from tools.eval import run_phase4_final_benchmark as p4bench
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER


REPO_ROOT = Path(__file__).resolve().parents[4]

GATE2_THRESHOLDS = {
    "unit_recall_at_10": 0.906130,
    "unit_all_hit_at_10": 0.850575,
    "unit_mrr_at_10": 0.879693,
    "unit_ndcg_at_10": 0.855529,
    "answerable_completed": 87,
    "expected_refusal_preserved": 3,
    "transition_forbidden_claim_triggered": 0,
    "unseen_passed": 16,
    "exceeded_5000ms_count": 0,
    "latency_ms_p95_max": 5000.0,
    "reranker_fallback_count": 0,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class _NullV83Retriever:
    """Fast stub when skipping v83-Base in screening runs."""

    def retrieve(self, query: str, request_id: str = "", query_date: str | None = None) -> dict[str, Any]:
        return {"retrieved_chunk_ids": [], "latency_ms": 0.0, "reranker": {"applied": False, "fallback": None, "latency_ms": 0.0}}


def check_gate2(summary: dict[str, Any]) -> dict[str, Any]:
    p4 = summary["expanded90"]["v1_0_p4"]
    gates = summary["expanded90"]["phase2_gates"]
    unseen = summary["unseen_slang_suite"]
    checks = {
        "unit_recall_at_10": float(p4["unit_recall_at_10"]) >= GATE2_THRESHOLDS["unit_recall_at_10"],
        "unit_all_hit_at_10": float(p4["unit_all_hit_at_10"]) >= GATE2_THRESHOLDS["unit_all_hit_at_10"],
        "unit_mrr_at_10": float(p4["unit_mrr_at_10"]) >= GATE2_THRESHOLDS["unit_mrr_at_10"],
        "unit_ndcg_at_10": float(p4["unit_ndcg_at_10"]) >= GATE2_THRESHOLDS["unit_ndcg_at_10"],
        "answerable_completed": int(gates["answerable_completed"]) == GATE2_THRESHOLDS["answerable_completed"],
        "expected_refusal_preserved": int(gates["expected_refusal_preserved"]) == GATE2_THRESHOLDS["expected_refusal_preserved"],
        "transition_forbidden_claim_triggered": int(gates["transition_forbidden_claim_triggered"]) == GATE2_THRESHOLDS["transition_forbidden_claim_triggered"],
        "unseen_passed": int(unseen["passed"]) == GATE2_THRESHOLDS["unseen_passed"],
        "exceeded_5000ms_count": int(p4["exceeded_5000ms_count"]) == GATE2_THRESHOLDS["exceeded_5000ms_count"],
        "latency_ms_p95": float(p4["latency_ms_p95"]) < GATE2_THRESHOLDS["latency_ms_p95_max"],
        "reranker_fallback_count": int(p4["reranker_fallback_count"]) == GATE2_THRESHOLDS["reranker_fallback_count"],
    }
    return {
        "gate2_pass": all(checks.values()),
        "checks": checks,
        "observed": {
            "unit_recall_at_10": float(p4["unit_recall_at_10"]),
            "unit_all_hit_at_10": float(p4["unit_all_hit_at_10"]),
            "unit_mrr_at_10": float(p4["unit_mrr_at_10"]),
            "unit_ndcg_at_10": float(p4["unit_ndcg_at_10"]),
            "answerable_completed": int(gates["answerable_completed"]),
            "expected_refusal_preserved": int(gates["expected_refusal_preserved"]),
            "transition_forbidden_claim_triggered": int(gates["transition_forbidden_claim_triggered"]),
            "unseen_passed": int(unseen["passed"]),
            "exceeded_5000ms_count": int(p4["exceeded_5000ms_count"]),
            "latency_ms_p95": float(p4["latency_ms_p95"]),
            "latency_ms_p50": float(p4["latency_ms_p50"]),
            "reranker_fallback_count": int(p4["reranker_fallback_count"]),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--skip-v83", action="store_true", help="Skip v83-Base retrieval to double screening speed")
    parser.add_argument("--skip-load-test", action="store_true", help="Skip concurrent load test for fast screening")
    parser.add_argument("--eval-max-latency-ms", type=float, default=15000.0)
    parser.add_argument("--load-max-latency-ms", type=float, default=30000.0)
    args = parser.parse_args()

    model_path = args.model_path.resolve()
    if not model_path.is_file():
        raise FileNotFoundError(f"Missing model: {model_path}")

    args.output.mkdir(parents=True, exist_ok=True)
    cases = p4bench.load_expanded90_cases()
    suite = p4bench.build_unseen_slang_suite(expanded90_cases=cases)

    p4_retriever = p4bench.build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=p4bench.RUNTIME_CORPUS_PATH,
        model_path=model_path,
        top_k=20,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=args.eval_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
    )
    if args.skip_v83:
        v83_retriever: Any = _NullV83Retriever()
    else:
        v83_retriever = p4bench.build_shared_retriever(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            chunks_path=p4bench.RUNTIME_CORPUS_PATH,
            model_path=model_path,
            top_k=20,
            candidate_k=50,
            reranker_candidate_k=20,
            reranker_max_latency_ms=args.eval_max_latency_ms,
            claim_evidence_union_enabled=False,
            article_clause_expansion_enabled=False,
            donor=p4_retriever,
        )

    p4_runtime_retriever = p4bench.build_shared_retriever(
        variant=RETRIEVER_BM25_SAFE_ROUTER,
        chunks_path=p4bench.RUNTIME_CORPUS_PATH,
        model_path=model_path,
        top_k=10,
        candidate_k=50,
        reranker_candidate_k=20,
        reranker_max_latency_ms=args.eval_max_latency_ms,
        claim_evidence_union_enabled=True,
        article_clause_expansion_enabled=True,
        article_clause_pull_max_per_article=3,
        donor=p4_retriever,
    )

    generator = p4bench.OfflineGroundedGenerator(strict_overlap_refusal=True)
    with p4bench.temporary_env(p4bench.PHASE2_RUNTIME_ENV):
        runtime = p4bench.build_phase2_runtime(
            base_retriever=p4_runtime_retriever,
            chunks_path=p4bench.RUNTIME_CORPUS_PATH,
            model_path=model_path,
            reranker_max_latency_ms=args.eval_max_latency_ms,
            generator=generator,
        )
        expanded90_result = p4bench.run_expanded90_benchmark(
            cases=cases,
            v83_retriever=v83_retriever,
            p4_retriever=p4_retriever,
            runtime=runtime,
        )
        unseen_result = p4bench.run_unseen_slang_benchmark(
            suite=suite,
            p4_retriever=p4_runtime_retriever,
            runtime=runtime,
        )

    load_result = {"skipped": True, "levels": []}
    if not args.skip_load_test:
        load_retriever = p4bench.build_shared_retriever(
            variant=RETRIEVER_BM25_SAFE_ROUTER,
            chunks_path=p4bench.RUNTIME_CORPUS_PATH,
            model_path=model_path,
            top_k=10,
            candidate_k=50,
            reranker_candidate_k=20,
            reranker_max_latency_ms=args.load_max_latency_ms,
            claim_evidence_union_enabled=True,
            article_clause_expansion_enabled=True,
            article_clause_pull_max_per_article=3,
            donor=p4_retriever,
        )
        load_queries = [str(item["query"]) for item in suite if item["expected_status"] == "completed"]
        load_result = p4bench.run_concurrent_load_benchmark(
            retriever=load_retriever,
            queries=load_queries,
            worker_levels=(1, 5, 10),
            requests_by_level={1: 10, 5: 15, 10: 20},
        )

    manifest_info: dict[str, Any] = {
        "model_file": model_path.name,
        "model_sha256": sha256_file(model_path),
        "model_dir": str(model_path.parent),
    }
    if (model_path.parent / "MANIFEST.json").is_file() and model_path.name == "model-int8.onnx":
        manifest_info = p4bench.verify_canonical_onnx_manifest(model_path.parent)

    summary = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "corpus_path": str(p4bench.RUNTIME_CORPUS_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "onnx_manifest": manifest_info,
        "config": {
            "skip_v83": args.skip_v83,
            "skip_load_test": args.skip_load_test,
            "eval_reranker_max_latency_ms": args.eval_max_latency_ms,
            "load_reranker_max_latency_ms": args.load_max_latency_ms,
            "phase2_env_flags": p4bench.PHASE2_RUNTIME_ENV,
            "offline_generator_calls": generator.calls,
        },
        "expanded90": expanded90_result["summary"],
        "unseen_slang_suite": unseen_result["summary"],
        "load_test": load_result,
    }
    gate2 = check_gate2(summary)
    summary["gate2"] = gate2

    (args.output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p4bench.write_jsonl(args.output / "expanded90_comparison.jsonl", expanded90_result["records"])
    p4bench.write_jsonl(args.output / "unseen_slang_results.jsonl", unseen_result["records"])
    if not args.skip_load_test:
        (args.output / "load_test.json").write_text(json.dumps(load_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.skip_v83 and not args.skip_load_test:
        (args.output / "BENCHMARK_REPORT.md").write_text(p4bench.render_markdown_report(summary), encoding="utf-8")

    print(json.dumps(gate2, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
