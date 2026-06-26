"""Run Phase 5 graph/validity retrieval experiments on Gold v2."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from chunking.bm25 import build_bm25_index
from research.graph_validity import GraphValidityIndex, merge_ranked_rows
from research.retrieval_ablation import Variant, evaluate_case, infer_doc_id, load_gold_cases, load_jsonl, search_variant, summarize_results
from research.validity_metadata import DEFAULT_VALIDITY_METADATA_PATH, apply_validity_metadata, load_validity_metadata


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
]
BM25_BASELINE = Variant("bm25_baseline")
VARIANTS = [
    "bm25_baseline",
    "bm25_plus_same_article_neighbors",
    "bm25_plus_cross_ref_regex",
    "bm25_plus_validity_effective",
    "bm25_plus_doc_role_validity",
    "bm25_graph_validity_combo",
]


def load_phase5_candidate_ids(path: Path | None) -> set[str]:
    if not path or not path.exists():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(row["case_id"])
        for row in raw.get("rows") or []
        if row.get("final_action") == "phase5_graph_validity_candidate"
    }


def run_variant(
    *,
    variant: str,
    case: dict[str, Any],
    index: dict[str, Any],
    graph: GraphValidityIndex,
    top_k: int,
    candidate_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    query = str(case["query"])
    if variant == "bm25_baseline":
        return search_variant(index, query, BM25_BASELINE, top_k=top_k)

    base_rows, filters = search_variant(index, query, BM25_BASELINE, top_k=candidate_k)
    seed_rows = base_rows[:top_k]
    seed_docs = [str(row.get("doc_id")) for row in seed_rows if row.get("doc_id")]
    inferred_doc = infer_doc_id(query)
    if inferred_doc and inferred_doc not in seed_docs:
        seed_docs.insert(0, inferred_doc)
    expansions: list[tuple[str, str]] = []

    if variant in {"bm25_plus_same_article_neighbors", "bm25_graph_validity_combo"}:
        for row in seed_rows:
            expansions.extend((chunk_id, "same_article") for chunk_id in graph.same_article_neighbors(str(row["chunk_id"])))
            expansions.extend((chunk_id, "related") for chunk_id in graph.related_chunks(str(row["chunk_id"])))

    if variant in {"bm25_plus_cross_ref_regex", "bm25_graph_validity_combo"}:
        expansions.extend((chunk_id, "query_article") for chunk_id in graph.query_article_expansion(query, seed_docs))

    if variant in {"bm25_plus_validity_effective", "bm25_plus_doc_role_validity", "bm25_graph_validity_combo"}:
        expansions.extend((chunk_id, "validity") for chunk_id in graph.validity_expansion(query, seed_docs))

    if variant in {"bm25_plus_doc_role_validity", "bm25_graph_validity_combo"}:
        expansions.extend((chunk_id, "keyword") for chunk_id in graph.keyword_expansion(query))

    rows = merge_ranked_rows(base_rows=base_rows, expansion_ids=expansions, graph=graph, query=query, top_k=top_k)
    filters["phase5"] = {
        "candidate_k": candidate_k,
        "expansion_count": len(expansions),
        "variant": variant,
    }
    return rows, filters


def summarize_subset(rows: list[dict[str, Any]], candidate_ids: set[str]) -> dict[str, Any]:
    subset = [row for row in rows if row["id"] in candidate_ids]
    return summarize_results(subset) if subset else {"cases": 0}


def run_benchmark(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    metadata_path: Path,
    triage_path: Path | None,
    top_k: int,
    candidate_k: int,
) -> dict[str, Any]:
    raw_chunks = load_jsonl(chunks_path)
    chunks = apply_validity_metadata(raw_chunks, load_validity_metadata(metadata_path))
    index = build_bm25_index(chunks)
    graph = GraphValidityIndex(chunks)
    cases = load_gold_cases(gold_paths)
    candidate_ids = load_phase5_candidate_ids(triage_path)

    results: list[dict[str, Any]] = []
    for variant in VARIANTS:
        for case in cases:
            started = time.perf_counter()
            rows, filters = run_variant(
                variant=variant,
                case=case,
                index=index,
                graph=graph,
                top_k=top_k,
                candidate_k=candidate_k,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, rows, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
            result["variant"] = variant
            result["phase5_candidate"] = result["id"] in candidate_ids
            results.append(result)

    summary = {}
    candidate_summary = {}
    for variant in VARIANTS:
        rows = [row for row in results if row["variant"] == variant]
        summary[variant] = summarize_results(rows)
        candidate_summary[variant] = summarize_subset(rows, candidate_ids)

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
    gate["phase5_passed"] = all(value for key, value in gate.items() if key.endswith("_not_lower") or key.endswith("_improved"))
    return {
        "phase": "phase5_graph_validity",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "metadata_path": str(metadata_path),
        "triage_path": str(triage_path) if triage_path else None,
        "top_k": top_k,
        "candidate_k": candidate_k,
        "chunk_count": len(chunks),
        "case_count": len(cases),
        "phase5_candidate_ids": sorted(candidate_ids),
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
            summary[name].get("mean_supporting_doc_recall_at_10", 0.0),
            summary[name].get("mrr_at_10", 0.0),
            -summary[name].get("latency_ms_avg", 0.0),
        ),
    )


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_reports(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "phase5_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_summary(out_dir / "phase5_summary.md", report)
    write_cases_csv(out_dir / "phase5_cases.csv", report)
    write_failures(out_dir / "phase5_failures.md", report)
    write_decision(out_dir / "decision.md", report)


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 5 graph/validity summary",
        "",
        f"- Gold cases: `{report['case_count']}`",
        f"- Phase 5 candidates: `{len(report['phase5_candidate_ids'])}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Candidate-k: `{report['candidate_k']}`",
        f"- Best overall variant: `{report['best_variant']}`",
        f"- Best candidate variant: `{report['best_candidate_variant']}`",
        f"- Phase 5 gate passed: `{report['gate']['phase5_passed']}`",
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
    lines.extend(["", "## Phase 5 Candidate Subset", "", "| Variant | Cases | All R@10 | Chunk R@10 | Doc R@10 | MRR@10 |", "|---|---:|---:|---:|---:|---:|"])
    for variant, metrics in report["candidate_summary"].items():
        lines.append(
            f"| `{variant}` | {metrics.get('cases', 0)} | {fmt(metrics.get('all_recall_at_10', 0.0))} | {fmt(metrics.get('mean_relevant_chunk_recall_at_10', 0.0))} | {fmt(metrics.get('mean_supporting_doc_recall_at_10', 0.0))} | {fmt(metrics.get('mrr_at_10', 0.0))} |"
        )
    lines.extend(["", "## Gate", "", "| Gate | Value |", "|---|---:|"])
    for key, value in report["gate"].items():
        lines.append(f"| `{key}` | `{value}` |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_cases_csv(path: Path, report: dict[str, Any]) -> None:
    fieldnames = [
        "variant",
        "id",
        "phase5_candidate",
        "all_relevant_at_10",
        "relevant_chunk_recall_at_10",
        "supporting_doc_recall_at_10",
        "rank",
        "latency_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({field: row.get(field) for field in fieldnames})


def write_failures(path: Path, report: dict[str, Any]) -> None:
    best = report["best_candidate_variant"]
    rows = [row for row in report["results"] if row["variant"] == best and row["phase5_candidate"] and not row["all_relevant_at_10"]]
    lines = ["# Phase 5 candidate failures", "", f"Best candidate variant: `{best}`", ""]
    if not rows:
        lines.append("No Phase 5 candidate failures for best variant.")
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
    decision = "Phase 5 research variant passed gate." if report["gate"]["phase5_passed"] else "Phase 5 research variant did not pass gate; keep as research evidence and continue with targeted fixes."
    lines = [
        "# Phase 5 graph/validity decision",
        "",
        f"- Status: `{'phase5_passed' if report['gate']['phase5_passed'] else 'phase5_not_promoted'}`",
        f"- Best candidate variant: `{report['best_candidate_variant']}`",
        f"- Phase 5 candidates: `{len(report['phase5_candidate_ids'])}`",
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
    parser = argparse.ArgumentParser(description="Run Phase 5 graph/validity retrieval benchmark.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--metadata", type=Path, default=DEFAULT_VALIDITY_METADATA_PATH)
    parser.add_argument("--triage", type=Path, default=Path("data/laws/eval/research/gold_v2_answer_phase6_triage/triage_report.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research/gold_v2_phase5_graph_validity"))
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    args = parser.parse_args(argv)

    report = run_benchmark(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        metadata_path=args.metadata,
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
