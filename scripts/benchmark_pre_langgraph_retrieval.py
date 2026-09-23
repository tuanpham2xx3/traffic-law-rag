"""Benchmark pre-LangGraph retrieval candidates against fixed Gold suites."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, search
from traffic_eval.retrieval.ablation import evaluate_case, load_gold_cases, load_jsonl, summarize_results
from traffic_rag.runtime.pre_langgraph_retriever import complete_structural_evidence, search_document_locked
from traffic_eval.retrieval.legal_query_rewrite import LegalQueryRewrite, query_sha256, search_with_optional_rewrite


BASELINE = "bm25_text_normalized"
CANDIDATE = "bm25_text_normalized_location_locked"
REWRITE_CANDIDATE = "bm25_location_locked_guarded_rewrite"
STRUCTURAL_CANDIDATE = "bm25_location_locked_structural_completion"


def compare_cases(baseline: list[dict[str, Any]], candidate: list[dict[str, Any]]) -> dict[str, Any]:
    before = {str(row["id"]): bool(row["all_relevant_at_10"]) for row in baseline}
    after = {str(row["id"]): bool(row["all_relevant_at_10"]) for row in candidate}
    shared = sorted(before.keys() & after.keys())
    return {
        "fixed_case_ids": [case_id for case_id in shared if not before[case_id] and after[case_id]],
        "regressed_case_ids": [case_id for case_id in shared if before[case_id] and not after[case_id]],
    }


def decide_gate(*, common: dict[str, Any], fee: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "common_all_recall_at_10": float(common["all_recall_at_10"]) >= 0.85,
        "common_chunk_recall_at_10": float(common["mean_relevant_chunk_recall_at_10"]) >= 0.88,
        "common_mrr_at_10": float(common["mrr_at_10"]) >= 0.70,
        "fee_all_recall_at_10": float(fee["all_recall_at_10"]) == 1.0,
        "common_empty_result_rate": float(common["empty_result_rate"]) == 0.0,
        "fee_empty_result_rate": float(fee["empty_result_rate"]) == 0.0,
    }
    return {
        "promote": all(checks.values()),
        "checks": checks,
        "failures": [name for name, passed in checks.items() if not passed],
    }


def _evaluate(index: dict[str, Any], cases: list[dict[str, Any]], variant: str, top_k: int,
              rewrite_records: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        started = time.perf_counter()
        if variant == BASELINE:
            found = search(index, case["query"], top_k=top_k, query_strategy="normalized_rerank")
            filters = {"variant": variant}
        elif variant in (CANDIDATE, STRUCTURAL_CANDIDATE):
            found, filters = search_document_locked(index, case["query"], top_k=top_k)
            if variant == STRUCTURAL_CANDIDATE:
                found, completion = complete_structural_evidence(index, case["query"], found, top_k=top_k)
                filters = {**filters, "structural_completion": completion}
            filters = {**filters, "variant": variant}
        else:
            raw_record = (rewrite_records or {}).get(query_sha256(case["query"]))
            record = LegalQueryRewrite.from_dict(raw_record) if raw_record else None
            found, filters = search_with_optional_rewrite(index, case["query"], record, top_k=top_k)
            filters = {**filters, "variant": variant}
        rows.append(
            {
                **evaluate_case(
                    case,
                    found,
                    top_k=top_k,
                    elapsed_ms=(time.perf_counter() - started) * 1000,
                    filters=filters,
                ),
                "variant": variant,
            }
        )
    return rows


def run_benchmark(*, chunks_path: Path, common_gold: Path, fee_gold: Path, top_k: int,
                  rewrite_cache: Path | None = None) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    index = build_bm25_index(chunks, text_mode="text_only")
    suites = {
        "common": load_gold_cases([common_gold]),
        "fee": load_gold_cases([fee_gold]),
    }
    results: dict[str, dict[str, list[dict[str, Any]]]] = {}
    summary: dict[str, dict[str, dict[str, Any]]] = {}
    comparisons: dict[str, dict[str, Any]] = {}
    rewrite_records = None
    variants = [BASELINE, CANDIDATE, STRUCTURAL_CANDIDATE]
    if rewrite_cache is not None:
        rewrite_records = json.loads(rewrite_cache.read_text(encoding="utf-8")).get("records") or {}
        variants.append(REWRITE_CANDIDATE)
    for suite, cases in suites.items():
        results[suite] = {}
        summary[suite] = {}
        for variant in variants:
            result_rows = _evaluate(index, cases, variant, top_k, rewrite_records)
            results[suite][variant] = result_rows
            summary[suite][variant] = summarize_results(result_rows)
        comparisons[suite] = {
            variant: compare_cases(results[suite][BASELINE], results[suite][variant])
            for variant in variants if variant != BASELINE
        }
    selected = REWRITE_CANDIDATE if rewrite_records is not None else STRUCTURAL_CANDIDATE
    gate = decide_gate(common=summary["common"][selected], fee=summary["fee"][selected])
    return {
        "schema_version": "pre-langgraph-retrieval-benchmark-v1",
        "chunks": str(chunks_path),
        "top_k": top_k,
        "selected_candidate": selected,
        "summary": summary,
        "comparisons": comparisons,
        "gate": gate,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--common-gold", type=Path, required=True)
    parser.add_argument("--fee-gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rewrite-cache", type=Path)
    args = parser.parse_args()
    report = run_benchmark(
        chunks_path=args.chunks,
        common_gold=args.common_gold,
        fee_gold=args.fee_gold,
        top_k=args.top_k,
        rewrite_cache=args.rewrite_cache,
    )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "benchmark.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (args.out / "gate.json").write_text(
        json.dumps(report["gate"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"summary": report["summary"], "comparisons": report["comparisons"], "gate": report["gate"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
