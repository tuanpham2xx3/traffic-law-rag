"""Targeted local rerank benchmark for Phase 4 candidates."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

from chunking.bm25 import build_bm25_index, strip_vietnamese_accents, tokenize
from research.graph_validity import chunk_ref, chunk_text, extract_article_refs
from research.retrieval_ablation import Variant, evaluate_case, infer_doc_id, load_gold_cases, load_jsonl, search_variant, summarize_results


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
]
BM25_BASELINE = Variant("bm25_baseline")
VARIANTS = [
    "bm25_baseline",
    "bm25_top50_no_rerank",
    "lexical_overlap_rerank",
    "phrase_overlap_rerank",
    "location_field_boost_rerank",
    "hybrid_lexical_location_rerank",
]


def load_rerank_candidate_ids(path: Path | None) -> set[str]:
    if not path or not path.exists():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(row["case_id"])
        for row in raw.get("rows") or []
        if row.get("final_action") == "phase4_rerank_candidate"
    }


def normalize(text: str) -> str:
    return strip_vietnamese_accents(text)


def ngrams(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[idx : idx + n]) for idx in range(len(tokens) - n + 1)}


def lexical_score(query: str, chunk: dict[str, Any]) -> float:
    query_tokens = set(tokenize(query))
    chunk_tokens = set(tokenize(chunk_text(chunk)))
    if not query_tokens:
        return 0.0
    return len(query_tokens & chunk_tokens) / math.sqrt(len(query_tokens))


def phrase_score(query: str, chunk: dict[str, Any]) -> float:
    query_tokens = tokenize(query)
    chunk_tokens = tokenize(chunk_text(chunk))
    score = 0.0
    for n, weight in ((4, 1.0), (3, 0.6), (2, 0.25)):
        q = ngrams(query_tokens, n)
        c = ngrams(chunk_tokens, n)
        if q:
            score += weight * (len(q & c) / len(q))
    return score


def location_score(query: str, chunk: dict[str, Any]) -> float:
    score = 0.0
    inferred_doc = infer_doc_id(query)
    if inferred_doc and chunk.get("doc_id") == inferred_doc:
        score += 1.0
    folded_query = normalize(query)
    if chunk.get("doc_id") == "LAW-TTATGTDB-2024" and all(term in folded_query for term in ["trat tu", "giao thong", "duong bo"]):
        score += 1.0
    if chunk.get("doc_id") == "LAW-DUONGBO-2024" and "luat duong bo" in folded_query:
        score += 1.0
    article_refs = extract_article_refs(query)
    ref = chunk_ref(chunk)
    if ref.article and ref.article in article_refs:
        score += 1.0
    folded_text = normalize(chunk_text(chunk))
    if "dinh nghia" in folded_query and (" la " in f" {folded_text} " or "duoc hieu" in folded_text):
        score += 0.7
    if "gom" in folded_query and "gom" in folded_text:
        score += 0.5
    return score


def rerank_score(variant: str, query: str, row: dict[str, Any], chunk: dict[str, Any], bm25_rank: int) -> float:
    rank_score = 1.0 / bm25_rank
    if variant == "bm25_top50_no_rerank":
        return rank_score
    if variant == "lexical_overlap_rerank":
        return lexical_score(query, chunk) + (0.2 * rank_score)
    if variant == "phrase_overlap_rerank":
        return phrase_score(query, chunk) + (0.15 * lexical_score(query, chunk)) + (0.15 * rank_score)
    if variant == "location_field_boost_rerank":
        return location_score(query, chunk) + (0.25 * lexical_score(query, chunk)) + (0.1 * rank_score)
    if variant == "hybrid_lexical_location_rerank":
        return (0.55 * lexical_score(query, chunk)) + (0.9 * phrase_score(query, chunk)) + (0.85 * location_score(query, chunk)) + (0.1 * rank_score)
    raise ValueError(f"unknown rerank variant: {variant}")


def run_variant(
    *,
    variant: str,
    query: str,
    index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    top_k: int,
    candidate_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant == "bm25_baseline":
        return search_variant(index, query, BM25_BASELINE, top_k=top_k)
    candidates, filters = search_variant(index, query, BM25_BASELINE, top_k=candidate_k)
    scored = []
    for rank, row in enumerate(candidates, start=1):
        chunk = chunks_by_id[str(row["chunk_id"])]
        score = rerank_score(variant, query, row, chunk, rank)
        scored.append({**row, "score": score, "bm25_rank": rank})
    scored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    filters["phase4"] = {"variant": variant, "candidate_k": candidate_k}
    return scored[:top_k], filters


def run_benchmark(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    triage_path: Path | None,
    top_k: int,
    candidate_k: int,
) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    index = build_bm25_index(chunks)
    cases = load_gold_cases(gold_paths)
    candidate_ids = load_rerank_candidate_ids(triage_path)

    results: list[dict[str, Any]] = []
    for variant in VARIANTS:
        for case in cases:
            started = time.perf_counter()
            rows, filters = run_variant(
                variant=variant,
                query=str(case["query"]),
                index=index,
                chunks_by_id=chunks_by_id,
                top_k=top_k,
                candidate_k=candidate_k,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, rows, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
            result["variant"] = variant
            result["phase4_candidate"] = result["id"] in candidate_ids
            results.append(result)

    summary = {}
    candidate_summary = {}
    for variant in VARIANTS:
        rows = [row for row in results if row["variant"] == variant]
        subset = [row for row in rows if row["phase4_candidate"]]
        summary[variant] = summarize_results(rows)
        candidate_summary[variant] = summarize_results(subset) if subset else {"cases": 0}

    best_variant = choose_best_variant(summary)
    best_candidate_variant = choose_best_variant(candidate_summary)
    baseline = summary["bm25_baseline"]
    candidate = summary[best_candidate_variant]
    gate = {
        "baseline_variant": "bm25_baseline",
        "candidate_variant": best_candidate_variant,
        "candidate_subset_cases": len(candidate_ids),
        "candidate_subset_improved": candidate_summary[best_candidate_variant].get("mean_relevant_chunk_recall_at_10", 0.0)
        > candidate_summary["bm25_baseline"].get("mean_relevant_chunk_recall_at_10", 0.0),
        "overall_all_recall_not_lower": candidate["all_recall_at_10"] >= baseline["all_recall_at_10"],
        "overall_chunk_recall_not_lower": candidate["mean_relevant_chunk_recall_at_10"] >= baseline["mean_relevant_chunk_recall_at_10"],
        "overall_doc_recall_not_lower": candidate["mean_supporting_doc_recall_at_10"] >= baseline["mean_supporting_doc_recall_at_10"],
    }
    gate["phase4_passed"] = all(value for key, value in gate.items() if key.endswith("_not_lower") or key.endswith("_improved"))
    return {
        "phase": "phase4_targeted_rerank",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "triage_path": str(triage_path) if triage_path else None,
        "top_k": top_k,
        "candidate_k": candidate_k,
        "case_count": len(cases),
        "phase4_candidate_ids": sorted(candidate_ids),
        "variants": VARIANTS,
        "best_variant": best_variant,
        "best_candidate_variant": best_candidate_variant,
        "gate": gate,
        "summary": summary,
        "candidate_summary": candidate_summary,
        "results": results,
    }


def choose_best_variant(summary: dict[str, dict[str, Any]]) -> str:
    return max(
        summary,
        key=lambda name: (
            summary[name].get("mean_relevant_chunk_recall_at_10", 0.0),
            summary[name].get("all_recall_at_10", 0.0),
            summary[name].get("mrr_at_10", 0.0),
            -summary[name].get("latency_ms_avg", 0.0),
        ),
    )


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_reports(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "phase4_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_summary(out_dir / "phase4_summary.md", report)
    write_cases_csv(out_dir / "phase4_cases.csv", report)
    write_failures(out_dir / "phase4_failures.md", report)
    write_decision(out_dir / "decision.md", report)


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 4 targeted rerank summary",
        "",
        f"- Gold cases: `{report['case_count']}`",
        f"- Phase 4 candidates: `{len(report['phase4_candidate_ids'])}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Candidate-k: `{report['candidate_k']}`",
        f"- Best overall variant: `{report['best_variant']}`",
        f"- Best candidate variant: `{report['best_candidate_variant']}`",
        f"- Phase 4 gate passed: `{report['gate']['phase4_passed']}`",
        "",
        "## Overall",
        "",
        "| Variant | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 | Avg ms | P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, metrics in report["summary"].items():
        lines.append(
            f"| `{variant}` | {fmt(metrics['all_recall_at_10'])} | {fmt(metrics['mean_relevant_chunk_recall_at_10'])} | {fmt(metrics['mean_supporting_doc_recall_at_10'])} | {fmt(metrics['mrr_at_10'])} | {fmt(metrics['latency_ms_avg'])} | {fmt(metrics['latency_ms_p95'])} |"
        )
    lines.extend(["", "## Phase 4 Candidate Subset", "", "| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |", "|---|---:|---:|---:|---:|---:|"])
    for variant, metrics in report["candidate_summary"].items():
        lines.append(
            f"| `{variant}` | {metrics.get('cases', 0)} | {fmt(metrics.get('all_recall_at_10', 0.0))} | {fmt(metrics.get('mean_relevant_chunk_recall_at_10', 0.0))} | {fmt(metrics.get('mean_supporting_doc_recall_at_10', 0.0))} | {fmt(metrics.get('mrr_at_10', 0.0))} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_cases_csv(path: Path, report: dict[str, Any]) -> None:
    fieldnames = ["variant", "id", "phase4_candidate", "all_relevant_at_10", "relevant_chunk_recall_at_10", "supporting_doc_recall_at_10", "rank", "latency_ms"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({field: row.get(field) for field in fieldnames})


def write_failures(path: Path, report: dict[str, Any]) -> None:
    best = report["best_candidate_variant"]
    rows = [row for row in report["results"] if row["variant"] == best and row["phase4_candidate"] and not row["all_relevant_at_10"]]
    lines = ["# Phase 4 candidate failures", "", f"Best candidate variant: `{best}`", ""]
    if not rows:
        lines.append("No Phase 4 candidate failures for best variant.")
    for row in rows:
        lines.extend(
            [
                f"## {row['id']}",
                "",
                f"- Query: {row['query']}",
                f"- Relevant chunks: `{', '.join(row['relevant_chunk_ids'])}`",
                f"- Matched chunks: `{', '.join(row['matched_chunk_ids'])}`",
                f"- Chunk recall: `{row['relevant_chunk_recall_at_10']:.3f}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_decision(path: Path, report: dict[str, Any]) -> None:
    decision = "Phase 4 targeted rerank passed gate." if report["gate"]["phase4_passed"] else "Phase 4 targeted rerank did not pass gate; keep bm25_baseline."
    lines = [
        "# Phase 4 targeted rerank decision",
        "",
        f"- Status: `{'phase4_passed' if report['gate']['phase4_passed'] else 'phase4_not_promoted'}`",
        f"- Best candidate variant: `{report['best_candidate_variant']}`",
        f"- Phase 4 candidates: `{len(report['phase4_candidate_ids'])}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "Do not change production/default retrieval in this task.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run Phase 4 targeted local rerank benchmark.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--triage", type=Path, default=Path("data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research/gold_v2_phase4_targeted_rerank"))
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    args = parser.parse_args(argv)
    report = run_benchmark(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        triage_path=args.triage,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
    )
    write_reports(report, args.out_dir)
    print(
        json.dumps(
            {
                "case_count": report["case_count"],
                "best_candidate_variant": report["best_candidate_variant"],
                "gate": report["gate"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
