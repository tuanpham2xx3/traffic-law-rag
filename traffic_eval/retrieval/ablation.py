"""Run deterministic retrieval ablations for Traffic-RAG gold sets."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import yaml

from traffic_corpus.chunking.bm25 import build_bm25_index, search, strip_vietnamese_accents
from traffic_corpus.chunking.schema import doc_role_for


DEFAULT_GOLD_PATHS = [
    Path("tests/fixtures/retrieval-gold-set.yaml"),
    Path("tests/fixtures/rag-answer-gold-set.yaml"),
    Path("tests/fixtures/validity-gold-set.yaml"),
    Path("tests/fixtures/multihop-gold-set.yaml"),
]

DOC_HINTS = [
    ("08-VBHN-BTC-2023", ["van ban hop nhat 08", "08/vbhn-btc", "08-vbhn-btc"]),
    ("ND-166-2024", ["nghi dinh 166", "nd 166", "nd-166", "166/2024/nd", "166/2024"]),
    ("TT-11-2024-BGTVT", ["thong tu 11", "tt 11", "tt-11", "11/2024/tt"]),
    ("TT-238-2016-TT-BTC", ["thong tu 238", "tt 238", "tt-238", "238/2016/tt"]),
    ("TT-40-2025-BXD", ["thong tu 40", "tt 40", "tt-40", "40/2025/tt"]),
    ("TT-55-2022-TT-BTC", ["thong tu 55", "tt 55", "tt-55", "55/2022/tt"]),
    ("ND-168-2024", ["nghi dinh 168", "nd 168", "nd-168", "168/2024/nd", "168/2024"]),
    ("ND-165-2024", ["nghi dinh 165", "nd 165", "nd-165", "165/2024/nd", "165/2024"]),
    ("TT-79-2024-BCA", ["thong tu 79", "tt 79", "tt-79", "79/2024/tt", "79/2024"]),
    ("TT-65-2024-BCA", ["thong tu 65", "tt 65", "tt-65", "65/2024/tt", "65/2024"]),
    ("TT-47-2024-BGTVT", ["thong tu 47", "tt 47", "tt-47", "47/2024/tt", "47/2024"]),
    ("LAW-TTATGTDB-2024", ["luat trat tu an toan giao thong duong bo", "luat ttatgtdb", "ttatgtdb", "36/2024/qh"]),
    ("LAW-DUONGBO-2024", ["luat duong bo", "duong bo 2024", "35/2024/qh"]),
]

TOPIC_HINTS = [
    ("license_points_recovery", ["phuc hoi diem", "tru het diem", "kiem tra kien thuc", "gplx bi tru het diem"]),
    ("vehicle_registration_plates", ["dang ky xe", "bien so", "thu hoi chung nhan dang ky", "chung nhan dang ky xe"]),
    ("inspection_procedures", ["kiem dinh", "dang kiem", "khi thai", "co so dang kiem"]),
    ("road_infrastructure", ["ha tang duong bo", "cong trinh duong bo", "bao tri", "hong co nguy co mat an toan", "duong bo bao gom"]),
    ("penalty_points", ["muc phat", "phat tien", "nong do con", "qua toc do", "khong chap hanh", "tuoc", "tru diem"]),
    ("rules_of_road", ["dung xe", "do xe", "ham duong bo", "xe uu tien", "quy tac giao thong"]),
    ("procedures", ["thu tuc", "bao tri ket cau", "kiem tra bao duong", "sua chua dinh ky"]),
]

EXPANSIONS = [
    ("gplx", "giay phep lai xe"),
    ("giay phep lai xe", "GPLX"),
    ("phuc hoi diem", "kiem tra kien thuc phap luat phuc hoi diem giay phep lai xe"),
    ("tru het diem", "bi tru het diem giay phep lai xe khong duoc dieu khien phuong tien"),
    ("dang ky xe", "cap chung nhan dang ky xe bien so xe chu xe"),
    ("bien so", "bien so xe dinh danh"),
    ("thu hoi", "thu hoi chung nhan dang ky xe bien so xe"),
    ("kiem dinh khi thai", "dang kiem khi thai co so dang kiem"),
    ("khi thai", "kiem dinh khi thai xe mo to xe gan may"),
    ("muc phat", "phat tien xu phat vi pham hanh chinh"),
    ("nong do con", "miligam 100 mililit mau 0,4 miligam 1 lit khi tho"),
    ("qua toc do", "chay qua toc do quy dinh"),
    ("bao tri", "kiem tra bao duong sua chua dinh ky sua chua dot xuat quan trac danh gia an toan"),
    ("hieu luc", "co hieu luc thi hanh ngay thang nam"),
    ("bai bo", "bai bo thay the het hieu luc"),
    ("thay the", "thay the bai bo hieu luc"),
]


@dataclass(frozen=True)
class Variant:
    name: str
    expand_query: bool = False
    doc_filter: bool = False
    topic_filter: bool = False
    rrf_expanded: bool = False
    rrf_filter_full: bool = False
    safe_router: bool = False


VARIANTS = [
    Variant("bm25_baseline"),
    Variant("bm25_query_expansion", expand_query=True),
    Variant("bm25_doc_hint_filter", doc_filter=True),
    Variant("bm25_topic_filter", topic_filter=True),
    Variant("bm25_doc_topic_filter", doc_filter=True, topic_filter=True),
    Variant("bm25_filter_rrf_full", doc_filter=True, topic_filter=True, rrf_filter_full=True),
    Variant("bm25_rrf_original_expanded", rrf_expanded=True),
    Variant("bm25_expansion_doc_topic_filter", expand_query=True, doc_filter=True, topic_filter=True),
    Variant("bm25_safe_router", safe_router=True),
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                row.setdefault("doc_role", doc_role_for(row["doc_id"]))
                rows.append(row)
    return rows


def load_gold_cases(paths: Iterable[Path]) -> list[dict[str, Any]]:
    cases = []
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        dataset = path.stem
        for case in raw.get("cases") or []:
            relevant = case.get("relevant_chunk_ids") or []
            if not relevant:
                continue
            query = case.get("question") or case.get("query")
            if not query:
                continue
            cases.append(
                {
                    "id": case["id"],
                    "dataset": dataset,
                    "query": str(query),
                    "category": case.get("category", "uncategorized"),
                    "difficulty": case.get("difficulty"),
                    "expected_doc_ids": case.get("expected_doc_ids") or [],
                    "relevant_chunk_ids": relevant,
                }
            )
    seen: set[tuple[str, str]] = set()
    for case in cases:
        key = (case["dataset"], case["id"])
        if key in seen:
            raise ValueError(f"duplicate case id in dataset: {case['dataset']}::{case['id']}")
        seen.add(key)
    return cases


def normalize(text: str) -> str:
    return strip_vietnamese_accents(text)


def infer_doc_id(query: str) -> str | None:
    folded = normalize(query)
    for doc_id, aliases in DOC_HINTS:
        if any(alias in folded for alias in aliases):
            return doc_id
    return None


def infer_topic(query: str) -> str | None:
    folded = normalize(query)
    if "chua bi tru het diem" in folded or "12 thang khong bi tru" in folded:
        return "penalty_points"
    for topic, aliases in TOPIC_HINTS:
        if any(alias in folded for alias in aliases):
            return topic
    return None


def looks_multihop(query: str) -> bool:
    folded = normalize(query)
    hints = [
        "luat va thong tu",
        "can cu luat",
        "can cu chung",
        "dua tren luat",
        "luat nao va thong tu",
        "tu khi nao va",
        "sau bao lau va",
        "chuyen tiep",
        "van can dap ung",
        "cung nhau",
        "so sanh",
    ]
    return any(hint in folded for hint in hints)


def expand_query(query: str) -> str:
    folded = normalize(query)
    additions = [expansion for trigger, expansion in EXPANSIONS if trigger in folded]
    if not additions:
        return query
    return " ".join([query, *additions])


def rrf_merge(result_sets: list[list[dict[str, Any]]], *, top_k: int,
              weights: list[float] | None = None) -> list[dict[str, Any]]:
    if weights is None:
        weights = [1.0] * len(result_sets)
    if len(weights) != len(result_sets) or any(weight <= 0 for weight in weights):
        raise ValueError("RRF weights must be positive and match the result sets")
    scores: dict[str, float] = {}
    rows: dict[str, dict[str, Any]] = {}
    for results, weight in zip(result_sets, weights):
        for rank, row in enumerate(results, start=1):
            chunk_id = str(row["chunk_id"])
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (60 + rank)
            rows.setdefault(chunk_id, row)
    ranked = []
    for chunk_id, score in scores.items():
        ranked.append({**rows[chunk_id], "score": score})
    ranked.sort(key=lambda row: (-float(row["score"]), str(row["chunk_id"])))
    return ranked[:top_k]


def search_variant(index: dict[str, Any], query: str, variant: Variant, *, top_k: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if variant.safe_router:
        if looks_multihop(query):
            effective_query = expand_query(query)
            filters: dict[str, Any] = {"router": "multihop_no_filter_expanded"}
            return search(index, effective_query, top_k=top_k), filters
        doc_id = infer_doc_id(query)
        topic = infer_topic(query)
        filters = {"router": "singlehop_filter", "doc_id": doc_id, "topic": topic}
        results = search(index, query, top_k=top_k, doc_id=doc_id, topic=topic)
        if not results and (doc_id or topic):
            filters["fallback"] = "full_corpus_empty_filter_result"
            results = search(index, query, top_k=top_k)
        return results, filters

    doc_id = infer_doc_id(query) if variant.doc_filter else None
    topic = infer_topic(query) if variant.topic_filter else None
    effective_query = expand_query(query) if variant.expand_query else query
    filters = {"doc_id": doc_id, "topic": topic}

    if variant.rrf_filter_full:
        filtered = search(index, effective_query, top_k=top_k * 2, doc_id=doc_id, topic=topic)
        full = search(index, effective_query, top_k=top_k * 2)
        results = rrf_merge([filtered, full], top_k=top_k) if (doc_id or topic) else full[:top_k]
    elif variant.rrf_expanded:
        original = search(index, query, top_k=top_k * 2, doc_id=doc_id, topic=topic)
        expanded = search(index, expand_query(query), top_k=top_k * 2, doc_id=doc_id, topic=topic)
        results = rrf_merge([original, expanded], top_k=top_k)
    else:
        results = search(index, effective_query, top_k=top_k, doc_id=doc_id, topic=topic)

    if not results and (doc_id or topic):
        filters["fallback"] = "full_corpus_empty_filter_result"
        results = search(index, effective_query, top_k=top_k)

    return results, filters


def evaluate_case(case: dict[str, Any], results: list[dict[str, Any]], *, top_k: int, elapsed_ms: float, filters: dict[str, Any]) -> dict[str, Any]:
    relevant = set(case["relevant_chunk_ids"])
    expected_docs = set(case["expected_doc_ids"])
    matched_chunk_ids = [str(row["chunk_id"]) for row in results[:top_k]]
    matched_doc_ids = [str(row["doc_id"]) for row in results[:top_k]]
    matched_relevant = relevant.intersection(matched_chunk_ids)
    rank = None
    for idx, chunk_id in enumerate(matched_chunk_ids, start=1):
        if chunk_id in relevant:
            rank = idx
            break
    return {
        "id": case["id"],
        "dataset": case["dataset"],
        "query": case["query"],
        "category": case["category"],
        "difficulty": case.get("difficulty"),
        "expected_doc_ids": sorted(expected_docs),
        "relevant_chunk_ids": sorted(relevant),
        "matched_doc_ids": matched_doc_ids,
        "matched_chunk_ids": matched_chunk_ids,
        "rank": rank,
        "any_relevant_at_10": rank is not None,
        "all_relevant_at_10": bool(relevant and relevant <= set(matched_chunk_ids)),
        "relevant_chunk_recall_at_10": len(matched_relevant) / len(relevant) if relevant else 1.0,
        "supporting_doc_recall_at_10": len(expected_docs.intersection(matched_doc_ids)) / len(expected_docs) if expected_docs else 1.0,
        "empty_result": not bool(results),
        "latency_ms": elapsed_ms,
        "filters": filters,
    }


def summarize_results(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cases = len(rows)
    reciprocal_ranks = [1 / row["rank"] if row.get("rank") else 0.0 for row in rows]
    return {
        "cases": cases,
        "any_recall_at_10": sum(1 for row in rows if row["any_relevant_at_10"]) / cases if cases else 1.0,
        "all_recall_at_10": sum(1 for row in rows if row["all_relevant_at_10"]) / cases if cases else 1.0,
        "mean_relevant_chunk_recall_at_10": statistics.fmean(row["relevant_chunk_recall_at_10"] for row in rows) if rows else 1.0,
        "mean_supporting_doc_recall_at_10": statistics.fmean(row["supporting_doc_recall_at_10"] for row in rows) if rows else 1.0,
        "mrr_at_10": statistics.fmean(reciprocal_ranks) if rows else 1.0,
        "empty_result_rate": sum(1 for row in rows if row["empty_result"]) / cases if cases else 0.0,
        "latency_ms_avg": statistics.fmean(row["latency_ms"] for row in rows) if rows else 0.0,
        "latency_ms_p95": percentile([row["latency_ms"] for row in rows], 0.95),
    }


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * q)))
    return ordered[index]


def run_ablation(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    top_k: int,
) -> dict[str, Any]:
    chunks = load_jsonl(chunks_path)
    index = build_bm25_index(chunks)
    cases = load_gold_cases(gold_paths)
    chunk_ids = {chunk["chunk_id"] for chunk in chunks}
    missing = sorted({chunk_id for case in cases for chunk_id in case["relevant_chunk_ids"] if chunk_id not in chunk_ids})
    if missing:
        raise ValueError(f"gold set contains missing chunk ids: {missing[:10]}")

    variant_results: dict[str, list[dict[str, Any]]] = {}
    for variant in VARIANTS:
        rows = []
        for case in cases:
            started = time.perf_counter()
            results, filters = search_variant(index, case["query"], variant, top_k=top_k)
            elapsed_ms = (time.perf_counter() - started) * 1000
            row = evaluate_case(case, results, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
            row["variant"] = variant.name
            rows.append(row)
        variant_results[variant.name] = rows

    summary = {}
    by_dataset = {}
    by_category = {}
    for variant_name, rows in variant_results.items():
        summary[variant_name] = summarize_results(rows)
        by_dataset[variant_name] = {}
        by_category[variant_name] = {}
        for dataset in sorted({row["dataset"] for row in rows}):
            by_dataset[variant_name][dataset] = summarize_results([row for row in rows if row["dataset"] == dataset])
        for category in sorted({row["category"] for row in rows}):
            by_category[variant_name][category] = summarize_results([row for row in rows if row["category"] == category])

    best_variant = max(
        summary,
        key=lambda name: (
            summary[name]["all_recall_at_10"],
            summary[name]["mean_relevant_chunk_recall_at_10"],
            summary[name]["mrr_at_10"],
            -summary[name]["latency_ms_avg"],
        ),
    )
    return {
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "top_k": top_k,
        "chunk_count": len(chunks),
        "case_count": len(cases),
        "variants": [variant.__dict__ for variant in VARIANTS],
        "best_variant": best_variant,
        "summary": summary,
        "by_dataset": by_dataset,
        "by_category": by_category,
        "results": [row for rows in variant_results.values() for row in rows],
    }


def write_report(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "corpus_v1_research_ablation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    write_summary(out_dir / "corpus_v1_research_ablation_summary.md", report)
    write_failures(out_dir / "corpus_v1_research_ablation_failures.md", report)
    write_csv(out_dir / "corpus_v1_research_ablation_cases.csv", report)


def fmt(value: float) -> str:
    return f"{value:.3f}"


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Corpus v1 research ablation summary",
        "",
        f"- Chunk count: `{report['chunk_count']}`",
        f"- Gold cases: `{report['case_count']}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Best local variant: `{report['best_variant']}`",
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
    lines.extend(["", "## By Dataset", ""])
    for variant, datasets in sorted(report["by_dataset"].items()):
        lines.extend([f"### {variant}", "", "| Dataset | Cases | All Recall@10 | Mean Chunk Recall@10 | Doc Recall@10 | MRR@10 |", "|---|---:|---:|---:|---:|---:|"])
        for dataset, metrics in sorted(datasets.items()):
            lines.append(
                f"| `{dataset}` | {metrics['cases']} | {fmt(metrics['all_recall_at_10'])} | {fmt(metrics['mean_relevant_chunk_recall_at_10'])} | {fmt(metrics['mean_supporting_doc_recall_at_10'])} | {fmt(metrics['mrr_at_10'])} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Decision",
            "",
            f"- Local zero-dependency winner: `{report['best_variant']}`.",
            "- Dense retrieval, vector DB, neural reranker, LLM rewrite/HyDE and GraphRAG are not marked as production-ready by this run because they require separate model/service experiments.",
            "- Use this report as the regression baseline before adding external embedding or reranking dependencies.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_failures(path: Path, report: dict[str, Any]) -> None:
    best = report["best_variant"]
    rows = [row for row in report["results"] if row["variant"] == best and not row["all_relevant_at_10"]]
    lines = ["# Corpus v1 research ablation failures", "", f"Best variant: `{best}`", ""]
    if not rows:
        lines.append("No failures for the best variant.")
    for row in rows:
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
    rows = report["results"]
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
        for row in rows:
            writer.writerow({field: row.get(field) for field in fieldnames})


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run Traffic-RAG deterministic retrieval research ablations.")
    parser.add_argument("--chunks", type=Path, default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"))
    parser.add_argument("--gold", type=Path, nargs="*", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/research"))
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args(argv)

    report = run_ablation(chunks_path=args.chunks, gold_paths=args.gold, top_k=args.top_k)
    write_report(report, args.out_dir)
    print(
        json.dumps(
            {
                "case_count": report["case_count"],
                "best_variant": report["best_variant"],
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
