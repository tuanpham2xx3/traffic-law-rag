"""Targeted local rerank benchmark for Phase 4 candidates."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, strip_vietnamese_accents, tokenize
from traffic_eval.retrieval.ablation import Variant, evaluate_case, infer_doc_id, load_gold_cases, load_jsonl, search_variant, summarize_results
from traffic_eval.retrieval.graph_validity import chunk_ref, chunk_text, extract_article_refs


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
]
BM25_BASELINE = Variant("bm25_baseline")
BM25_SAFE_ROUTER = Variant("bm25_safe_router", safe_router=True)
PRODUCTION_CONTROL = "bm25_safe_router"
RESEARCH_REFERENCE = "bm25_baseline"
VARIANTS = [
    "bm25_baseline",
    "bm25_safe_router",
    "bm25_top50_no_rerank",
    "lexical_overlap_rerank",
    "phrase_overlap_rerank",
    "location_field_boost_rerank",
    "hybrid_lexical_location_rerank",
    "routed_phrase_rerank",
    "routed_location_rerank",
    "routed_hybrid_rerank",
    "routed_intent_rerank",
]
ROUND_1_VARIANTS = [
    "routed_phrase_rerank",
    "routed_location_rerank",
    "routed_hybrid_rerank",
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
    if variant == "routed_intent_rerank":
        variant = routed_intent_scorer(query)
    variant = {
        "routed_phrase_rerank": "phrase_overlap_rerank",
        "routed_location_rerank": "location_field_boost_rerank",
        "routed_hybrid_rerank": "hybrid_lexical_location_rerank",
    }.get(variant, variant)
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


def should_route_rerank(query: str) -> bool:
    folded = normalize(query)
    return bool(
        infer_doc_id(query)
        or extract_article_refs(query)
        or any(
            hint in folded
            for hint in (
                "dinh nghia",
                "duoc dinh nghia",
                "bao gom nhung gi",
                "ket cau ha tang",
                "thu tuc thu hoi",
                "chung nhan dang ky",
            )
        )
    )


def routed_intent_scorer(query: str) -> str:
    folded = normalize(query)
    if any(
        hint in folded
        for hint in (
            "hieu luc",
            "chuyen tiep",
            "bai bo",
            "thay the",
            "het han",
            "thu hoi giay phep",
        )
    ):
        return ""
    if "dinh nghia" in folded or "duoc dinh nghia" in folded:
        return "location_field_boost_rerank"
    if any(
        hint in folded
        for hint in (
            "bao gom nhung gi",
            "ket cau ha tang",
            "thu tuc thu hoi",
            "thu hoi chung nhan dang ky",
        )
    ):
        return "phrase_overlap_rerank"
    return ""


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
    if variant == "bm25_safe_router":
        return search_variant(index, query, BM25_SAFE_ROUTER, top_k=top_k)
    if variant == "routed_intent_rerank" and not routed_intent_scorer(query):
        rows, filters = search_variant(index, query, BM25_SAFE_ROUTER, top_k=top_k)
        filters["phase4"] = {"variant": variant, "routed": False, "candidate_k": candidate_k}
        return rows, filters
    if variant.startswith("routed_") and not should_route_rerank(query):
        rows, filters = search_variant(index, query, BM25_SAFE_ROUTER, top_k=top_k)
        filters["phase4"] = {"variant": variant, "routed": False, "candidate_k": candidate_k}
        return rows, filters
    candidates, filters = search_variant(index, query, BM25_SAFE_ROUTER, top_k=candidate_k)
    scored = []
    for rank, row in enumerate(candidates, start=1):
        chunk = chunks_by_id[str(row["chunk_id"])]
        score = rerank_score(variant, query, row, chunk, rank)
        scored.append({**row, "score": score, "bm25_rank": rank})
    scored.sort(key=lambda row: (-float(row["score"]), int(row["bm25_rank"]), str(row["chunk_id"])))
    filters["phase4"] = {
        "variant": variant,
        "routed": variant.startswith("routed_"),
        "candidate_k": candidate_k,
    }
    return scored[:top_k], filters


def _is_test_path(path: Path) -> bool:
    return path.stem.lower() in {"test", "legacy_test", "holdout", "fresh_holdout"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _git_metadata() -> dict[str, Any]:
    def run(*args: str) -> str | None:
        try:
            return subprocess.run(
                ["git", *args], check=True, capture_output=True, text=True
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None

    commit = run("rev-parse", "HEAD")
    status = run("status", "--porcelain")
    return {"commit": commit, "dirty": bool(status) if status is not None else None}


def _dependency_lock_metadata() -> list[dict[str, str]]:
    candidates = ("uv.lock", "poetry.lock", "Pipfile.lock", "requirements.txt", "pyproject.toml")
    return [
        {"path": name, "sha256": _sha256(Path(name))}
        for name in candidates
        if Path(name).is_file()
    ]


def build_run_metadata(*, input_paths: list[Path], command: list[str] | None) -> dict[str, Any]:
    return {
        "command": command,
        "python": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "gpu": os.environ.get("CUDA_VISIBLE_DEVICES"),
        "git": _git_metadata(),
        "dependency_locks": _dependency_lock_metadata(),
        "input_sha256": {str(path): _sha256(path) for path in input_paths},
    }


def _case_key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row.get("dataset", "")), str(row["id"])


def build_gate(
    *,
    results: list[dict[str, Any]],
    summary: dict[str, dict[str, Any]],
    candidate_variant: str,
    candidate_summary: dict[str, dict[str, Any]],
    candidate_ids: set[str],
) -> dict[str, Any]:
    baseline = summary[PRODUCTION_CONTROL]
    candidate = summary[candidate_variant]
    control_rows = {
        _case_key(row): row for row in results if row["variant"] == PRODUCTION_CONTROL
    }
    candidate_rows = {
        _case_key(row): row for row in results if row["variant"] == candidate_variant
    }
    regressions = sorted(
        f"{dataset}::{case_id}"
        for (dataset, case_id), control in control_rows.items()
        if control["all_relevant_at_10"]
        and not candidate_rows[(dataset, case_id)]["all_relevant_at_10"]
    )
    subset_candidate = candidate_summary[candidate_variant]
    subset_control = candidate_summary[PRODUCTION_CONTROL]
    newly_fixed = sorted(
        f"{dataset}::{case_id}"
        for (dataset, case_id), candidate_row in candidate_rows.items()
        if case_id in candidate_ids
        and candidate_row["all_relevant_at_10"]
        and not control_rows[(dataset, case_id)]["all_relevant_at_10"]
    )
    baseline_p95 = float(baseline.get("latency_ms_p95", 0.0))
    candidate_p95 = float(candidate.get("latency_ms_p95", 0.0))
    latency_ratio = candidate_p95 / baseline_p95 if baseline_p95 else 0.0
    gate = {
        "baseline_variant": PRODUCTION_CONTROL,
        "research_reference_variant": RESEARCH_REFERENCE,
        "candidate_variant": candidate_variant,
        "candidate_subset_cases": len(candidate_ids),
        "candidate_subset_improved": subset_candidate.get("mean_relevant_chunk_recall_at_10", 0.0)
        > subset_control.get("mean_relevant_chunk_recall_at_10", 0.0),
        "newly_fixed_count": len(newly_fixed),
        "newly_fixed_cases": newly_fixed,
        "candidate_fix_gate": len(newly_fixed) >= 3,
        "overall_all_recall_not_lower": candidate["all_recall_at_10"] >= baseline["all_recall_at_10"],
        "overall_chunk_recall_not_lower": candidate["mean_relevant_chunk_recall_at_10"] >= baseline["mean_relevant_chunk_recall_at_10"],
        "overall_doc_recall_not_lower": candidate["mean_supporting_doc_recall_at_10"] >= baseline["mean_supporting_doc_recall_at_10"],
        "overall_mrr_not_lower": candidate["mrr_at_10"] >= baseline["mrr_at_10"],
        "overall_empty_result_not_higher": candidate["empty_result_rate"] <= baseline["empty_result_rate"],
        "new_regression_count": len(regressions),
        "new_regression_cases": regressions,
        "zero_new_regressions": not regressions,
        "latency_p95_ms": candidate_p95,
        "latency_p95_ratio": latency_ratio,
        "latency_gate": candidate_p95 <= 250.0 and latency_ratio <= 2.0,
    }
    required = (
        "candidate_subset_improved",
        "candidate_fix_gate",
        "overall_all_recall_not_lower",
        "overall_chunk_recall_not_lower",
        "overall_doc_recall_not_lower",
        "overall_mrr_not_lower",
        "overall_empty_result_not_higher",
        "zero_new_regressions",
        "latency_gate",
    )
    gate["phase4_passed"] = all(gate[key] for key in required)
    return gate


def run_benchmark(
    *,
    chunks_path: Path,
    gold_paths: list[Path],
    triage_path: Path | None,
    top_k: int,
    candidate_k: int,
    allow_test: bool = False,
    candidate_variant: str | None = None,
    command: list[str] | None = None,
    variants: list[str] | None = None,
) -> dict[str, Any]:
    test_paths = [path for path in gold_paths if _is_test_path(path)]
    if test_paths and not allow_test:
        raise ValueError(
            "test/holdout Gold is blocked during development; pass allow_test=True "
            "only for explicit diagnostics"
        )
    chunks = load_jsonl(chunks_path)
    chunks_by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    index = build_bm25_index(chunks)
    cases = load_gold_cases(gold_paths)
    candidate_ids = load_rerank_candidate_ids(triage_path)

    active_variants = [RESEARCH_REFERENCE, PRODUCTION_CONTROL, *(variants or [name for name in VARIANTS if name not in {RESEARCH_REFERENCE, PRODUCTION_CONTROL}])]
    active_variants = list(dict.fromkeys(active_variants))
    unknown = sorted(set(active_variants) - set(VARIANTS))
    if unknown:
        raise ValueError(f"unknown variants: {unknown}")
    results: list[dict[str, Any]] = []
    for variant in active_variants:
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
    for variant in active_variants:
        rows = [row for row in results if row["variant"] == variant]
        subset = [row for row in rows if row["phase4_candidate"]]
        summary[variant] = summarize_results(rows)
        candidate_summary[variant] = summarize_results(subset) if subset else {"cases": 0}

    research_candidates = [name for name in active_variants if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}]
    selection_rows = [
        row for row in results if row["dataset"] == "validation" and row["variant"] in research_candidates
    ]
    selection_dataset = "validation"
    if not selection_rows:
        selection_rows = [
            row for row in results if row["dataset"] != "test" and row["variant"] in research_candidates
        ]
        selection_dataset = "development_fallback"
    selection_summary = {
        name: summarize_results([row for row in selection_rows if row["variant"] == name])
        for name in research_candidates
    }
    if candidate_variant is not None and candidate_variant not in research_candidates:
        raise ValueError(f"candidate_variant must be a research candidate: {candidate_variant}")
    best_candidate_variant = candidate_variant or choose_best_variant(selection_summary)
    best_variant = choose_best_variant(summary)
    diagnostic_datasets = {path.stem for path in test_paths}
    gate_results = [row for row in results if row["dataset"] not in diagnostic_datasets]
    gate_summary = {
        name: summarize_results([row for row in gate_results if row["variant"] == name])
        for name in active_variants
    }
    gate_candidate_summary = {
        name: summarize_results(
            [
                row
                for row in gate_results
                if row["variant"] == name and row["phase4_candidate"]
            ]
        )
        for name in active_variants
    }
    gate = build_gate(
        results=gate_results,
        summary=gate_summary,
        candidate_variant=best_candidate_variant,
        candidate_summary=gate_candidate_summary,
        candidate_ids=candidate_ids,
    )
    gate["promotion_eligible_cases"] = len(
        {_case_key(row) for row in gate_results if row["variant"] == PRODUCTION_CONTROL}
    )
    gate["diagnostic_test_cases_excluded"] = len(cases) - gate["promotion_eligible_cases"]
    if not gate["promotion_eligible_cases"]:
        gate["phase4_passed"] = False
    input_paths = [chunks_path, *gold_paths]
    if triage_path and triage_path.exists():
        input_paths.append(triage_path)
    return {
        "phase": "phase4_targeted_rerank",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "triage_path": str(triage_path) if triage_path else None,
        "top_k": top_k,
        "candidate_k": candidate_k,
        "case_count": len(cases),
        "phase4_candidate_ids": sorted(candidate_ids),
        "variants": active_variants,
        "controls": {
            "production_promotion": PRODUCTION_CONTROL,
            "research_reference_only": RESEARCH_REFERENCE,
        },
        "split_discipline": {
            "loaded_datasets": sorted({case["dataset"] for case in cases}),
            "selection_dataset": selection_dataset,
            "test_loaded": bool(test_paths),
            "test_promotion_eligible": False,
        },
        "config": {
            "top_k": top_k,
            "candidate_k": candidate_k,
            "allow_test": allow_test,
            "candidate_variant_override": candidate_variant,
        },
        "run_metadata": build_run_metadata(input_paths=input_paths, command=command),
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
    decision = (
        "Phase 4 targeted rerank passed gate."
        if report["gate"]["phase4_passed"]
        else "Phase 4 targeted rerank did not pass gate; keep bm25_safe_router as the production control."
    )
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
    parser.add_argument("--allow-legacy-test", action="store_true", help="Load test only for diagnostics; it never selects or promotes.")
    parser.add_argument("--candidate-variant", choices=[name for name in VARIANTS if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}])
    parser.add_argument("--variants", nargs="+", choices=[name for name in VARIANTS if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}])
    parser.add_argument("--ci", action="store_true", help="Return exit code 1 when the promotion gate fails.")
    args = parser.parse_args(argv)
    command = [sys.executable, __file__, *(argv if argv is not None else sys.argv[1:])]
    report = run_benchmark(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        triage_path=args.triage,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        allow_test=args.allow_legacy_test,
        candidate_variant=args.candidate_variant,
        command=command,
        variants=args.variants,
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
    return 1 if args.ci and not report["gate"]["phase4_passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
