"""Phase 4 reranker and graph-guided retrieval experiments."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, search, strip_vietnamese_accents, tokenize
from traffic_eval.retrieval.embedding_vector_ablation import (
    DEFAULT_E5_BATCH_SIZE,
    DEFAULT_E5_CACHE_DIR,
    DEFAULT_E5_MAX_SEQ_LENGTH,
    DEFAULT_E5_MODEL,
    DEFAULT_E5_MODEL_CACHE_DIR,
    E5BuildConfig,
    build_vector_retriever,
    corpus_hash,
    searchable_vector_text,
    vector_search_safe,
)
from traffic_eval.retrieval.ablation import (
    DEFAULT_GOLD_PATHS,
    Variant,
    evaluate_case,
    expand_query,
    infer_doc_id,
    infer_topic,
    load_gold_cases,
    load_jsonl,
    looks_multihop,
    search_variant,
    summarize_results,
)
from traffic_corpus.validity import DEFAULT_VALIDITY_METADATA_PATH, apply_validity_metadata, load_validity_metadata


DEFAULT_VARIANTS = [
    "bm25_baseline",
    "bm25_safe_router",
    "rerank_bm25_safe_top50",
    "rerank_bm25_safe_full_top50",
    "graph_bm25_safe_full_top20",
]
BM25_BASELINE = Variant("bm25_baseline")
BM25_SAFE_ROUTER = Variant("bm25_safe_router", safe_router=True)


@dataclass(frozen=True)
class Phase4Config:
    top_k: int
    candidate_k: int = 50
    graph_seed_k: int = 20
    include_e5: bool = False
    e5_config: E5BuildConfig | None = None


class ChunkGraph:
    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        self.by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
        self.by_doc_article: dict[tuple[str, str], list[str]] = defaultdict(list)
        for chunk in chunks:
            path = chunk.get("article_path") or {}
            article = str(path.get("article") or "")
            if article:
                self.by_doc_article[(chunk["doc_id"], article)].append(chunk["chunk_id"])

    def expand(self, rows: list[dict[str, Any]], *, max_neighbors: int = 80) -> list[dict[str, Any]]:
        expanded: dict[str, dict[str, Any]] = {row["chunk_id"]: dict(row) for row in rows}
        for row in rows:
            chunk = self.by_id.get(row["chunk_id"])
            if not chunk:
                continue
            for chunk_id in chunk.get("related_chunk_ids") or []:
                self._add_neighbor(expanded, chunk_id, row, "validity_related")
            path = chunk.get("article_path") or {}
            article = str(path.get("article") or "")
            if article:
                for chunk_id in self.by_doc_article.get((chunk["doc_id"], article), [])[:max_neighbors]:
                    self._add_neighbor(expanded, chunk_id, row, "same_article")
            if len(expanded) >= max_neighbors:
                break
        return list(expanded.values())

    def _add_neighbor(self, expanded: dict[str, dict[str, Any]], chunk_id: str, seed: dict[str, Any], source: str) -> None:
        chunk = self.by_id.get(chunk_id)
        if not chunk:
            return
        row = expanded.setdefault(
            chunk_id,
            {
                "chunk_id": chunk_id,
                "doc_id": chunk["doc_id"],
                "topics": chunk.get("topics") or [],
                "doc_role": chunk.get("doc_role"),
                "score": 0.0,
                "retriever": "graph_expand",
                "source_ranks": {},
                "sources": [],
            },
        )
        row.setdefault("sources", []).append(source)
        row.setdefault("source_ranks", {})[source] = min(
            int(row.get("source_ranks", {}).get(source, 9999)),
            int(min(seed.get("source_ranks", {}).values() or [9999])),
        )


def searchable_phase4_text(chunk: dict[str, Any]) -> str:
    path = chunk.get("article_path") or {}
    parts = [
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        chunk.get("doc_role"),
        " ".join(chunk.get("topics") or []),
        " ".join(chunk.get("heading_chain") or []),
        " ".join(str(v) for v in path.values() if v),
        chunk.get("enriched_text") or chunk.get("text") or "",
    ]
    validity = chunk.get("validity") or {}
    if validity:
        parts.append(json.dumps(validity, ensure_ascii=False, sort_keys=True))
    return "\n".join(str(part) for part in parts if part)


def dedupe_candidates(result_sets: list[tuple[str, list[dict[str, Any]]]], chunk_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for source, results in result_sets:
        for rank, result in enumerate(results, start=1):
            chunk_id = str(result["chunk_id"])
            chunk = chunk_by_id.get(chunk_id)
            if not chunk:
                continue
            row = rows.setdefault(
                chunk_id,
                {
                    "chunk_id": chunk_id,
                    "doc_id": chunk["doc_id"],
                    "topics": chunk.get("topics") or [],
                    "doc_role": chunk.get("doc_role"),
                    "score": 0.0,
                    "retriever": "phase4_candidate",
                    "sources": [],
                    "source_ranks": {},
                    "source_scores": {},
                },
            )
            if source not in row["sources"]:
                row["sources"].append(source)
            row["source_ranks"][source] = min(int(row["source_ranks"].get(source, rank)), rank)
            row["source_scores"][source] = max(float(row["source_scores"].get(source, 0.0)), float(result.get("score") or 0.0))
    return list(rows.values())


def rerank_candidates(query: str, rows: list[dict[str, Any]], chunk_by_id: dict[str, dict[str, Any]], *, top_k: int) -> list[dict[str, Any]]:
    scored = []
    for row in rows:
        chunk = chunk_by_id[row["chunk_id"]]
        score = heuristic_rerank_score(query, row, chunk)
        scored.append({**row, "score": score, "retriever": "phase4_reranker"})
    scored.sort(key=lambda row: (-float(row["score"]), str(row["chunk_id"])))
    return scored[:top_k]


def heuristic_rerank_score(query: str, row: dict[str, Any], chunk: dict[str, Any]) -> float:
    folded_query = strip_vietnamese_accents(query)
    text = searchable_phase4_text(chunk)
    folded_text = strip_vietnamese_accents(text)
    query_tokens = set(tokenize(expand_query(query)))
    text_tokens = set(tokenize(text))
    overlap = len(query_tokens & text_tokens) / math.sqrt(max(len(query_tokens), 1))
    ranks = row.get("source_ranks") or {}
    source_rank_score = 0.0
    if "bm25_safe" in ranks:
        source_rank_score += 8.0 / (float(ranks["bm25_safe"]) + 2.0)
    if "bm25_full" in ranks:
        source_rank_score += 3.0 / (float(ranks["bm25_full"]) + 3.0)
    if "e5_safe" in ranks:
        source_rank_score += 2.0 / (float(ranks["e5_safe"]) + 4.0)
    if "validity_related" in ranks:
        source_rank_score += 1.2 / (float(ranks["validity_related"]) + 6.0)
    if "same_article" in ranks:
        source_rank_score += 0.6 / (float(ranks["same_article"]) + 8.0)
    for source, rank in ranks.items():
        if source not in {"bm25_safe", "bm25_full", "e5_safe", "validity_related", "same_article"}:
            source_rank_score += 2.0 / (float(rank) + 4.0)
    source_count_score = 0.05 * len(row.get("sources") or [])
    score = source_rank_score + (0.22 * overlap) + source_count_score

    doc_id = infer_doc_id(query)
    topic = infer_topic(query)
    if doc_id and chunk.get("doc_id") == doc_id:
        score += 0.18
    if topic and topic in (chunk.get("topics") or []):
        score += 0.12

    if any(term in folded_query for term in ["dinh nghia", "la gi", "duoc dinh nghia"]):
        if " la " in f" {folded_text} " or "la trang thai" in folded_text:
            score += 0.8
    if "xe uu tien" in folded_query and "xe uu tien gom" in folded_text:
        score += 0.9
    if any(term in folded_query for term in ["hieu luc", "ngay nao", "tu khi nao"]):
        if "effective_date" in folded_text or "hieu luc thi hanh" in folded_text:
            score += 0.65
    if any(term in folded_query for term in ["bai bo", "thay the", "sua doi", "bo sung"]):
        if any(term in folded_text for term in ["repeals", "replaces", "amends", "bai bo", "thay the"]):
            score += 0.7
    if any(term in folded_query for term in ["chuyen tiep", "con dung", "den het ngay", "het ngay"]):
        if "transition_until" in folded_text or "dieu khoan chuyen" in folded_text:
            score += 0.75
    if any(term in folded_query for term in ["het han", "het thoi han", "30 ngay", "thu hoi", "doi chung nhan"]):
        if any(term in folded_text for term in ["action_required", "30 ngay", "het thoi han", "thu hoi", "doi chung nhan"]):
            score += 0.65

    # Prefer article-level clauses over noisy appendix/table chunks when lexical evidence ties.
    level = str(chunk.get("level") or "")
    if level in {"clause", "point", "article"}:
        score += 0.04
    if chunk.get("validity"):
        score += 0.03
    return score


def bm25_safe_candidates(bm25_index: dict[str, Any], query: str, *, top_k: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    return search_variant(bm25_index, query, BM25_SAFE_ROUTER, top_k=top_k)


def bm25_full_candidates(bm25_index: dict[str, Any], query: str, *, top_k: int) -> list[dict[str, Any]]:
    effective_query = expand_query(query) if looks_multihop(query) else query
    return search(bm25_index, effective_query, top_k=top_k)


def run_phase4_variant(
    *,
    variant_name: str,
    case: dict[str, Any],
    bm25_index: dict[str, Any],
    chunk_by_id: dict[str, dict[str, Any]],
    graph: ChunkGraph,
    e5_retriever: Any | None,
    config: Phase4Config,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    query = case["query"]
    if variant_name == "bm25_baseline":
        return search_variant(bm25_index, query, BM25_BASELINE, top_k=config.top_k)
    if variant_name == "bm25_safe_router":
        return search_variant(bm25_index, query, BM25_SAFE_ROUTER, top_k=config.top_k)

    result_sets: list[tuple[str, list[dict[str, Any]]]] = []
    filters: dict[str, Any] = {}
    safe_rows, safe_filters = bm25_safe_candidates(bm25_index, query, top_k=config.candidate_k)
    result_sets.append(("bm25_safe", safe_rows))
    filters["bm25_safe"] = safe_filters

    if "safe_full" in variant_name or "graph_" in variant_name or "e5" in variant_name:
        result_sets.append(("bm25_full", bm25_full_candidates(bm25_index, query, top_k=config.candidate_k)))

    if "e5" in variant_name:
        if e5_retriever is None:
            return [], {"skipped": "e5_not_enabled"}
        e5_rows, e5_filters = vector_search_safe(e5_retriever, query, top_k=config.candidate_k)
        result_sets.append(("e5_safe", e5_rows))
        filters["e5"] = e5_filters

    rows = dedupe_candidates(result_sets, chunk_by_id)
    if variant_name.startswith("graph_"):
        seed_rows = sorted(rows, key=lambda row: min((row.get("source_ranks") or {}).values() or [9999]))[: config.graph_seed_k]
        rows = graph.expand(seed_rows)
        filters["graph"] = {"seed_k": config.graph_seed_k, "candidate_count": len(rows)}

    return rerank_candidates(query, rows, chunk_by_id, top_k=config.top_k), filters


def build_variants(include_e5: bool) -> list[str]:
    variants = list(DEFAULT_VARIANTS)
    if include_e5:
        variants.append("rerank_bm25_e5_safe_full_top50")
        variants.append("graph_bm25_e5_safe_full_top20")
    return variants


def run_ablation(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    metadata_path: Path,
    out_dir: Path,
    config: Phase4Config,
) -> dict[str, Any]:
    raw_chunks = load_jsonl(chunks_path)
    metadata = load_validity_metadata(metadata_path)
    chunks = apply_validity_metadata(raw_chunks, metadata)
    cases = load_gold_cases(gold_paths)
    chunk_ids = {chunk["chunk_id"] for chunk in chunks}
    missing = sorted({chunk_id for case in cases for chunk_id in case["relevant_chunk_ids"] if chunk_id not in chunk_ids})
    if missing:
        raise ValueError(f"gold set contains missing chunk ids: {missing[:10]}")

    chunk_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    bm25_index = build_bm25_index(chunks)
    graph = ChunkGraph(chunks)
    # E5 is only a candidate source here. Use the raw corpus cache so Phase 4
    # metadata experiments do not force a full neural re-encode.
    e5_retriever = build_vector_retriever("e5_base", raw_chunks, e5_config=config.e5_config) if config.include_e5 else None
    variants = build_variants(config.include_e5)

    results: list[dict[str, Any]] = []
    for variant_name in variants:
        for case in cases:
            started = time.perf_counter()
            rows, filters = run_phase4_variant(
                variant_name=variant_name,
                case=case,
                bm25_index=bm25_index,
                chunk_by_id=chunk_by_id,
                graph=graph,
                e5_retriever=e5_retriever,
                config=config,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, rows, top_k=config.top_k, elapsed_ms=elapsed_ms, filters=filters)
            result["variant"] = variant_name
            results.append(result)

    summary: dict[str, dict[str, Any]] = {}
    by_dataset: dict[str, dict[str, dict[str, Any]]] = {}
    by_category: dict[str, dict[str, dict[str, Any]]] = {}
    for variant_name in variants:
        rows = [row for row in results if row["variant"] == variant_name]
        summary[variant_name] = summarize_results(rows)
        by_dataset[variant_name] = {}
        by_category[variant_name] = {}
        for dataset in sorted({row["dataset"] for row in rows}):
            by_dataset[variant_name][dataset] = summarize_results([row for row in rows if row["dataset"] == dataset])
        for category in sorted({row["category"] for row in rows}):
            by_category[variant_name][category] = summarize_results([row for row in rows if row["category"] == category])

    best_variant = choose_best_variant(summary)
    baseline_variants = [name for name in ("bm25_baseline", "bm25_safe_router") if name in summary]
    true_baseline_variant = choose_best_variant({name: summary[name] for name in baseline_variants})
    phase4_candidates = [name for name in variants if name not in baseline_variants]
    best_phase4_candidate = choose_best_variant({name: summary[name] for name in phase4_candidates})
    baseline = summary[true_baseline_variant]
    candidate = summary[best_phase4_candidate]
    gate = {
        "baseline_variant": true_baseline_variant,
        "candidate_variant": best_phase4_candidate,
        "passes_all_recall_gate": candidate["all_recall_at_10"] > baseline["all_recall_at_10"],
        "passes_chunk_recall_gate": candidate["mean_relevant_chunk_recall_at_10"] > baseline["mean_relevant_chunk_recall_at_10"],
        "passes_doc_recall_gate": candidate["mean_supporting_doc_recall_at_10"] >= baseline["mean_supporting_doc_recall_at_10"],
        "passes_mrr_gate": candidate["mrr_at_10"] >= baseline["mrr_at_10"],
        "passes_empty_result_gate": candidate["empty_result_rate"] == 0.0,
    }
    gate["phase4_passed"] = all(value for key, value in gate.items() if key.startswith("passes_"))

    report = {
        "phase": "phase4_reranker_graph",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "metadata_path": str(metadata_path),
        "top_k": config.top_k,
        "candidate_k": config.candidate_k,
        "graph_seed_k": config.graph_seed_k,
        "include_e5": config.include_e5,
        "chunk_count": len(chunks),
        "metadata_chunk_count": len(metadata.get("chunks") or {}),
        "metadata_document_count": len(metadata.get("documents") or {}),
        "corpus_hash": corpus_hash(chunks),
        "case_count": len(cases),
        "variants": variants,
        "best_variant": best_variant,
        "best_phase4_candidate": best_phase4_candidate,
        "gate": gate,
        "summary": summary,
        "by_dataset": by_dataset,
        "by_category": by_category,
        "results": results,
    }
    write_report(report, out_dir)
    return report


def choose_best_variant(summary: dict[str, dict[str, Any]]) -> str:
    return max(
        summary,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mean_supporting_doc_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "phase4_retrieval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    write_summary(out_dir / "phase4_retrieval_summary.md", report)
    write_failures(out_dir / "phase4_retrieval_failures.md", report)
    write_csv(out_dir / "phase4_retrieval_cases.csv", report)


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 4 reranker/graph retrieval summary",
        "",
        f"- Chunk count: `{report['chunk_count']}`",
        f"- Gold cases: `{report['case_count']}`",
        f"- Corpus hash: `{report['corpus_hash']}`",
        f"- Metadata documents: `{report['metadata_document_count']}`",
        f"- Metadata chunks: `{report['metadata_chunk_count']}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Candidate-k: `{report['candidate_k']}`",
        f"- Graph seed-k: `{report['graph_seed_k']}`",
        f"- Include E5: `{report['include_e5']}`",
        f"- Best overall variant: `{report['best_variant']}`",
        f"- Best Phase 4 candidate: `{report['best_phase4_candidate']}`",
        f"- Phase 4 gate passed: `{report['gate']['phase4_passed']}`",
        "",
        "## Overall",
        "",
        "| Variant | Any Recall@10 | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 | Empty | Avg ms | P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for variant, metrics in sorted(report["summary"].items()):
        lines.append(
            "| {variant} | {any} | {all} | {chunk} | {doc} | {mrr} | {empty} | {avg} | {p95} |".format(
                variant=f"`{variant}`",
                any=fmt(metrics["any_recall_at_10"]),
                all=fmt(metrics["all_recall_at_10"]),
                chunk=fmt(metrics["mean_relevant_chunk_recall_at_10"]),
                doc=fmt(metrics["mean_supporting_doc_recall_at_10"]),
                mrr=fmt(metrics["mrr_at_10"]),
                empty=fmt(metrics["empty_result_rate"]),
                avg=fmt(metrics["latency_ms_avg"]),
                p95=fmt(metrics["latency_ms_p95"]),
            )
        )
    lines.extend(["", "## Gate", "", "| Gate | Passed |", "|---|---:|"])
    for key, value in report["gate"].items():
        lines.append(f"| `{key}` | `{value}` |")
    lines.extend(
        [
            "",
            "## Decision",
            "",
            f"- Keep `{report['gate']['baseline_variant']}` as the evaluated baseline unless `phase4_passed` is true.",
            "- Treat reranker/graph variants as research candidates until they pass the gate and have regression tests.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_failures(path: Path, report: dict[str, Any]) -> None:
    best = report["best_variant"]
    failures = [row for row in report["results"] if row["variant"] == best and not row["all_relevant_at_10"]]
    lines = ["# Phase 4 reranker/graph failures", "", f"Best variant: `{best}`", ""]
    if not failures:
        lines.append("No failures for the best variant.")
    for row in failures:
        lines.extend(
            [
                f"## {row['dataset']}::{row['id']}",
                "",
                f"- Category: `{row['category']}`",
                f"- Query: `{row['query']}`",
                f"- Expected docs: `{', '.join(row['expected_doc_ids'])}`",
                f"- Relevant chunks: `{', '.join(row['relevant_chunk_ids'])}`",
                f"- Matched docs: `{', '.join(row['matched_doc_ids'])}`",
                f"- Matched chunks: `{', '.join(row['matched_chunk_ids'])}`",
                f"- Relevant chunk recall: `{row['relevant_chunk_recall_at_10']:.3f}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_csv(path: Path, report: dict[str, Any]) -> None:
    fieldnames = [
        "variant",
        "dataset",
        "id",
        "category",
        "difficulty",
        "any_relevant_at_10",
        "all_relevant_at_10",
        "relevant_chunk_recall_at_10",
        "supporting_doc_recall_at_10",
        "rank",
        "latency_ms",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({field: row.get(field) for field in fieldnames})


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run Phase 4 reranker and graph-guided retrieval experiments.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--gold", type=Path, nargs="*", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_VALIDITY_METADATA_PATH)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research/phase4_reranker_demo"))
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--graph-seed-k", type=int, default=20)
    parser.add_argument("--include-e5", action="store_true")
    parser.add_argument("--e5-model", default=DEFAULT_E5_MODEL)
    parser.add_argument("--e5-cache-dir", type=Path, default=DEFAULT_E5_CACHE_DIR)
    parser.add_argument("--e5-model-cache-dir", type=Path, default=DEFAULT_E5_MODEL_CACHE_DIR)
    parser.add_argument("--e5-batch-size", type=int, default=DEFAULT_E5_BATCH_SIZE)
    parser.add_argument("--e5-max-seq-length", type=int, default=DEFAULT_E5_MAX_SEQ_LENGTH)
    parser.add_argument("--e5-device", default=None)
    parser.add_argument("--e5-local-files-only", action="store_true")
    parser.add_argument("--e5-no-progress", action="store_true")
    args = parser.parse_args(argv)

    e5_config = E5BuildConfig(
        model_name=args.e5_model,
        cache_dir=args.e5_cache_dir,
        model_cache_dir=args.e5_model_cache_dir,
        batch_size=args.e5_batch_size,
        max_seq_length=args.e5_max_seq_length,
        device=args.e5_device,
        local_files_only=args.e5_local_files_only,
        show_progress_bar=not args.e5_no_progress,
    )
    config = Phase4Config(
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        graph_seed_k=args.graph_seed_k,
        include_e5=args.include_e5,
        e5_config=e5_config,
    )
    report = run_ablation(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        metadata_path=args.metadata,
        out_dir=args.out_dir,
        config=config,
    )
    print(
        json.dumps(
            {
                "case_count": report["case_count"],
                "best_variant": report["best_variant"],
                "best_phase4_candidate": report["best_phase4_candidate"],
                "gate": report["gate"],
                "summary": report["summary"],
                "out_dir": str(args.out_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
