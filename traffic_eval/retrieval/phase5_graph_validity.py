"""Run Phase 5 graph/validity retrieval experiments on Gold v2."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, tokenize
from traffic_eval.retrieval.ablation import Variant, evaluate_case, infer_doc_id, load_gold_cases, load_jsonl, search_variant, summarize_results
from traffic_eval.retrieval.graph_validity import GraphValidityIndex, chunk_text, merge_ranked_rows, normalize
from traffic_corpus.validity import DEFAULT_VALIDITY_METADATA_PATH, apply_validity_metadata, load_validity_metadata


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
]
PRODUCTION_CONTROL = "bm25_safe_router"
RESEARCH_REFERENCE = "bm25_baseline"
BM25_BASELINE = Variant("bm25_baseline")
BM25_SAFE_ROUTER = Variant("bm25_safe_router", safe_router=True)
VARIANTS = [
    "bm25_baseline",
    "bm25_safe_router",
    "bm25_plus_same_article_neighbors",
    "bm25_plus_cross_ref_regex",
    "bm25_plus_validity_effective",
    "bm25_plus_doc_role_validity",
    "bm25_graph_validity_combo",
    "routed_validity_budget2",
    "routed_article_budget2",
    "routed_typed_budget2",
    "routed_rankdepth_typed_budget2",
]
ROUND_1_VARIANTS = [
    "routed_validity_budget2",
    "routed_article_budget2",
    "routed_typed_budget2",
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
    control_index: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    query = str(case["query"])
    if variant == "bm25_baseline":
        return search_variant(control_index or index, query, BM25_BASELINE, top_k=top_k)
    if variant == "bm25_safe_router":
        return search_variant(control_index or index, query, BM25_SAFE_ROUTER, top_k=top_k)

    base_rows, filters = search_variant(index, query, BM25_SAFE_ROUTER, top_k=candidate_k)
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

    if variant in {
        "bm25_plus_cross_ref_regex",
        "bm25_graph_validity_combo",
        "routed_article_budget2",
        "routed_typed_budget2",
    }:
        expansions.extend((chunk_id, "query_article") for chunk_id in graph.query_article_expansion(query, seed_docs))

    if variant in {
        "bm25_plus_validity_effective",
        "bm25_plus_doc_role_validity",
        "bm25_graph_validity_combo",
        "routed_validity_budget2",
        "routed_typed_budget2",
    }:
        expansions.extend((chunk_id, "validity") for chunk_id in graph.validity_expansion(query, seed_docs))

    if variant in {
        "bm25_plus_doc_role_validity",
        "bm25_graph_validity_combo",
        "routed_typed_budget2",
    }:
        expansions.extend((chunk_id, "keyword") for chunk_id in graph.keyword_expansion(query))

    if variant == "routed_rankdepth_typed_budget2" and _is_typed_phase5_query(query):
        expansions.extend(
            (str(row["chunk_id"]), "rankdepth_typed")
            for row in _rankdepth_typed_candidates(
                query=query,
                rows=base_rows[top_k:],
                graph=graph,
                limit=6,
            )
        )

    if variant.startswith("routed_"):
        expansions = _select_budgeted_expansions(
            expansions=expansions,
            graph=graph,
            query=query,
            base_ids={str(row["chunk_id"]) for row in seed_rows},
            budget=2,
        )
        rows = _merge_budgeted_rows(
            seed_rows=seed_rows,
            expansions=expansions,
            graph=graph,
            top_k=top_k,
        )
    else:
        rows = merge_ranked_rows(base_rows=base_rows, expansion_ids=expansions, graph=graph, query=query, top_k=top_k)
    base_ids = {str(row["chunk_id"]) for row in base_rows[:top_k]}
    expansion_by_id: dict[str, list[str]] = {}
    for chunk_id, reason in expansions:
        expansion_by_id.setdefault(str(chunk_id), [])
        if reason not in expansion_by_id[str(chunk_id)]:
            expansion_by_id[str(chunk_id)].append(reason)
    selected_expansions = []
    for row in rows:
        chunk_id = str(row["chunk_id"])
        if chunk_id in base_ids or chunk_id not in expansion_by_id:
            continue
        reasons = expansion_by_id[chunk_id]
        selected_expansions.append(
            {
                "chunk_id": chunk_id,
                "expansion_reason": reasons,
                "edge_type": reasons,
                "confidence": max(_expansion_confidence(reason) for reason in reasons),
                "provenance": {
                    "source": "graph_validity_index",
                    "seed_doc_ids": seed_docs,
                    "metadata_backed": bool((graph.by_id.get(chunk_id) or {}).get("validity")),
                },
            }
        )
    filters["phase5"] = {
        "candidate_k": candidate_k,
        "expansion_count": len(expansions),
        "selected_expansion_count": len(selected_expansions),
        "selected_expansions": selected_expansions,
        "routed": bool(expansions),
        "variant": variant,
    }
    return rows, filters


def _select_budgeted_expansions(
    *,
    expansions: list[tuple[str, str]],
    graph: GraphValidityIndex,
    query: str,
    base_ids: set[str],
    budget: int,
) -> list[tuple[str, str]]:
    query_tokens = set(tokenize(query))
    best: dict[str, tuple[float, str]] = {}
    for chunk_id, reason in expansions:
        if chunk_id in base_ids or chunk_id not in graph.by_id:
            continue
        text_tokens = set(tokenize(chunk_text(graph.by_id[chunk_id])))
        overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
        score = _expansion_confidence(reason) + overlap
        current = best.get(chunk_id)
        if current is None or score > current[0]:
            best[chunk_id] = (score, reason)
    ranked = sorted(best.items(), key=lambda item: (-item[1][0], item[0]))
    return [(chunk_id, value[1]) for chunk_id, value in ranked[:budget]]


def _merge_budgeted_rows(
    *,
    seed_rows: list[dict[str, Any]],
    expansions: list[tuple[str, str]],
    graph: GraphValidityIndex,
    top_k: int,
) -> list[dict[str, Any]]:
    expansion_rows = [
        {
            "chunk_id": chunk_id,
            "doc_id": graph.by_id[chunk_id].get("doc_id"),
            "topics": graph.by_id[chunk_id].get("topics") or [],
            "doc_role": graph.by_id[chunk_id].get("doc_role"),
            "score": _expansion_confidence(reason),
            "phase5_sources": [reason],
            "phase5_rank": 0,
        }
        for chunk_id, reason in expansions
    ]
    expansion_ids = {str(row["chunk_id"]) for row in expansion_rows}
    retained = [row for row in seed_rows if str(row["chunk_id"]) not in expansion_ids]
    return [*expansion_rows, *retained][:top_k]


def _expansion_confidence(reason: str) -> float:
    return {
        "validity": 1.0,
        "query_article": 0.95,
        "related": 0.9,
        "same_article": 0.8,
        "keyword": 0.75,
        "rankdepth_typed": 0.85,
    }.get(reason, 0.0)


def _is_typed_phase5_query(query: str) -> bool:
    folded = normalize(query)
    return any(
        hint in folded
        for hint in (
            "hieu luc",
            "chuyen tiep",
            "het han",
            "thu hoi",
            "phuc hoi diem",
            "kiem tra kien thuc",
            "nguon goc",
            "quyen so huu",
            "nghia vu tai chinh",
            "ben cho thue",
            "tu lai",
        )
    )


def _rankdepth_typed_candidates(
    *,
    query: str,
    rows: list[dict[str, Any]],
    graph: GraphValidityIndex,
    limit: int,
) -> list[dict[str, Any]]:
    query_tokens = set(tokenize(query))
    folded_query = normalize(query)
    scored = []
    for rank, row in enumerate(rows, start=11):
        chunk = graph.by_id.get(str(row["chunk_id"]))
        if not chunk:
            continue
        text = normalize(chunk_text(chunk))
        text_tokens = set(tokenize(chunk_text(chunk)))
        overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
        typed_bonus = 0.0
        for hint in (
            "hieu luc",
            "chuyen tiep",
            "het han",
            "thu hoi",
            "phuc hoi diem",
            "kiem tra kien thuc",
            "nguon goc",
            "quyen so huu",
            "nghia vu tai chinh",
        ):
            if hint in folded_query and hint in text:
                typed_bonus += 0.35
        score = overlap + typed_bonus + (0.2 / rank)
        scored.append((score, str(row["chunk_id"]), row))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in scored[:limit]]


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
    allow_legacy_test: bool = False,
    variants: list[str] | None = None,
    candidate_variant: str | None = None,
) -> dict[str, Any]:
    _validate_gold_paths(gold_paths, allow_legacy_test=allow_legacy_test)
    raw_chunks = load_jsonl(chunks_path)
    metadata = load_validity_metadata(metadata_path)
    candidate_chunks = apply_validity_metadata(raw_chunks, metadata)
    control_index = build_bm25_index(raw_chunks)
    candidate_index = build_bm25_index(candidate_chunks)
    graph = GraphValidityIndex(candidate_chunks)
    cases = load_gold_cases(gold_paths)
    candidate_ids = load_phase5_candidate_ids(triage_path)

    active_variants = [
        RESEARCH_REFERENCE,
        PRODUCTION_CONTROL,
        *(variants or [name for name in VARIANTS if name not in {RESEARCH_REFERENCE, PRODUCTION_CONTROL}]),
    ]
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
                case=case,
                index=candidate_index,
                graph=graph,
                top_k=top_k,
                candidate_k=candidate_k,
                control_index=control_index,
            )
            elapsed_ms = (time.perf_counter() - started) * 1000
            result = evaluate_case(case, rows, top_k=top_k, elapsed_ms=elapsed_ms, filters=filters)
            result["variant"] = variant
            result["phase5_candidate"] = result["id"] in candidate_ids
            results.append(result)

    summary = {}
    candidate_summary = {}
    for variant in active_variants:
        rows = [row for row in results if row["variant"] == variant]
        summary[variant] = summarize_results(rows)
        candidate_summary[variant] = summarize_subset(rows, candidate_ids)

    best_variant = choose_best_variant(summary)
    candidate_variants = [name for name in active_variants if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}]
    validation_results = [row for row in results if row["dataset"] == "validation"]
    selection_rows = validation_results or results
    selection_summary = {
        name: summarize_results([row for row in selection_rows if row["variant"] == name])
        for name in candidate_variants
    }
    if candidate_variant is not None and candidate_variant not in candidate_variants:
        raise ValueError(f"candidate_variant must be active: {candidate_variant}")
    best_candidate_variant = candidate_variant or choose_best_variant(selection_summary)
    baseline = summary[PRODUCTION_CONTROL]
    candidate = summary[best_candidate_variant]
    regressions = _new_regressions(results, PRODUCTION_CONTROL, best_candidate_variant)
    noise = _noise_report(results, best_candidate_variant)
    control_rows = {
        (row["dataset"], row["id"]): row
        for row in results
        if row["variant"] == PRODUCTION_CONTROL
    }
    candidate_rows = {
        (row["dataset"], row["id"]): row
        for row in results
        if row["variant"] == best_candidate_variant
    }
    newly_fixed = sorted(
        f"{dataset}::{case_id}"
        for (dataset, case_id), row in candidate_rows.items()
        if case_id in candidate_ids
        and row["all_relevant_at_10"]
        and not control_rows[(dataset, case_id)]["all_relevant_at_10"]
    )
    subset_gain = (
        candidate_summary[best_candidate_variant].get("mean_relevant_chunk_recall_at_10", 0.0)
        - candidate_summary[PRODUCTION_CONTROL].get("mean_relevant_chunk_recall_at_10", 0.0)
    )
    latency_ratio = (
        candidate["latency_ms_p95"] / baseline["latency_ms_p95"]
        if baseline["latency_ms_p95"]
        else 0.0
    )
    gate: dict[str, Any] = {
        "baseline_variant": PRODUCTION_CONTROL,
        "research_reference_variant": RESEARCH_REFERENCE,
        "candidate_variant": best_candidate_variant,
        "selection_split": "validation" if validation_results else "provided_non_test_data",
        "candidate_subset_cases": len(candidate_ids),
        "candidate_subset_improved": candidate_summary[best_candidate_variant].get("mean_relevant_chunk_recall_at_10", 0.0)
        > candidate_summary[PRODUCTION_CONTROL].get("mean_relevant_chunk_recall_at_10", 0.0),
        "candidate_subset_chunk_recall_gain": subset_gain,
        "candidate_subset_gain_gate": subset_gain >= 0.20,
        "newly_fixed_count": len(newly_fixed),
        "newly_fixed_cases": newly_fixed,
        "candidate_fix_gate": len(newly_fixed) >= 2,
        "overall_all_recall_not_lower": candidate["all_recall_at_10"] >= baseline["all_recall_at_10"],
        "overall_chunk_recall_not_lower": candidate["mean_relevant_chunk_recall_at_10"] >= baseline["mean_relevant_chunk_recall_at_10"],
        "overall_doc_recall_not_lower": candidate["mean_supporting_doc_recall_at_10"] >= baseline["mean_supporting_doc_recall_at_10"],
        "overall_mrr_not_lower": candidate["mrr_at_10"] >= baseline["mrr_at_10"],
        "overall_empty_result_not_higher": candidate["empty_result_rate"] <= baseline["empty_result_rate"],
        "new_regression_count": len(regressions),
        "zero_new_regressions": not regressions,
        "noise_mean_within_budget": noise["mean_added_chunks_per_routed_query"] <= 2,
        "noise_p95_within_budget": noise["p95_added_chunks_per_routed_query"] <= 4,
        "expansion_provenance_complete": noise["provenance_complete"],
        "latency_p95_ms": candidate["latency_ms_p95"],
        "latency_p95_ratio": latency_ratio,
        "latency_gate": candidate["latency_ms_p95"] <= 250.0 and latency_ratio <= 2.0,
    }
    gate["phase5_passed"] = all(
        value
        for key, value in gate.items()
        if key.endswith(("_not_lower", "_not_higher", "_improved", "_within_budget", "_complete", "_gate"))
        or key == "zero_new_regressions"
    )
    return {
        "phase": "phase5_graph_validity",
        "chunks_path": str(chunks_path),
        "gold_paths": [str(path) for path in gold_paths],
        "metadata_path": str(metadata_path),
        "triage_path": str(triage_path) if triage_path else None,
        "top_k": top_k,
        "candidate_k": candidate_k,
        "chunk_count": len(raw_chunks),
        "control_corpus": "raw_chunks_without_validity_overrides",
        "candidate_corpus": "independent_copy_with_validity_overrides",
        "metadata": {
            "documents": len(metadata.get("documents") or {}),
            "chunks": len(metadata.get("chunks") or {}),
            "sha256": _sha256_file(metadata_path),
        },
        "runtime": {
            "python": sys.version,
            "platform": platform.platform(),
        },
        "config": {
            "top_k": top_k,
            "candidate_k": candidate_k,
            "allow_legacy_test": allow_legacy_test,
            "production_control": PRODUCTION_CONTROL,
            "research_reference": RESEARCH_REFERENCE,
        },
        "case_count": len(cases),
        "phase5_candidate_ids": sorted(candidate_ids),
        "variants": active_variants,
        "best_variant": best_variant,
        "best_candidate_variant": best_candidate_variant,
        "gate": gate,
        "summary": summary,
        "candidate_summary": candidate_summary,
        "selection_summary": selection_summary,
        "new_regressions": regressions,
        "expansion_noise": noise,
        "results": results,
    }


def _validate_gold_paths(paths: list[Path], *, allow_legacy_test: bool) -> None:
    legacy = [path for path in paths if path.as_posix().lower().endswith("evals/gold/test.yaml")]
    if legacy and not allow_legacy_test:
        raise ValueError("legacy test split is diagnostics-only; pass allow_legacy_test=True explicitly")


def _sha256_file(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _new_regressions(results: list[dict[str, Any]], control: str, candidate: str) -> list[dict[str, str]]:
    controls = {(row["dataset"], row["id"]): row for row in results if row["variant"] == control}
    regressions = []
    for row in results:
        key = (row["dataset"], row["id"])
        if row["variant"] == candidate and controls[key]["all_relevant_at_10"] and not row["all_relevant_at_10"]:
            regressions.append({"dataset": str(row["dataset"]), "id": str(row["id"])})
    return regressions


def _noise_report(results: list[dict[str, Any]], candidate: str) -> dict[str, Any]:
    routed = []
    expansions = []
    for row in results:
        if row["variant"] != candidate:
            continue
        phase5 = (row.get("filters") or {}).get("phase5") or {}
        if phase5.get("routed"):
            routed.append(int(phase5.get("selected_expansion_count") or 0))
        expansions.extend(phase5.get("selected_expansions") or [])
    complete = all(
        item.get("edge_type") and item.get("confidence") is not None and item.get("provenance")
        for item in expansions
    )
    return {
        "routed_queries": len(routed),
        "added_chunks": routed,
        "mean_added_chunks_per_routed_query": statistics.fmean(routed) if routed else 0.0,
        "p95_added_chunks_per_routed_query": _percentile(routed, 0.95),
        "selected_expansions": expansions,
        "provenance_complete": complete,
    }


def _percentile(values: list[int], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return float(ordered[min(len(ordered) - 1, round((len(ordered) - 1) * q))])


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
    (out_dir / "expansion_noise.json").write_text(
        json.dumps(report["expansion_noise"], ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (out_dir / "ci_gate.json").write_text(
        json.dumps({"passed": report["gate"]["phase5_passed"], "gate": report["gate"]}, indent=2, sort_keys=True),
        encoding="utf-8",
    )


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
    parser.add_argument("--allow-legacy-test", action="store_true", help="Load legacy test for diagnostics only.")
    parser.add_argument("--variants", nargs="+", choices=[name for name in VARIANTS if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}])
    parser.add_argument("--candidate-variant", choices=[name for name in VARIANTS if name not in {PRODUCTION_CONTROL, RESEARCH_REFERENCE}])
    parser.add_argument("--ci", action="store_true", help="Return a non-zero status when the promotion gate fails.")
    args = parser.parse_args(argv)

    report = run_benchmark(
        chunks_path=args.chunks,
        gold_paths=args.gold,
        metadata_path=args.metadata,
        triage_path=args.triage,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        allow_legacy_test=args.allow_legacy_test,
        variants=args.variants,
        candidate_variant=args.candidate_variant,
    )
    report.setdefault("runtime", {})["command"] = [
        sys.executable,
        str(Path(__file__)),
        *(argv if argv is not None else sys.argv[1:]),
    ]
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
    return 0 if report["gate"]["phase5_passed"] or not args.ci else 1


if __name__ == "__main__":
    raise SystemExit(main())
