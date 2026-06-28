"""Triage Phase 6 answer-evaluation failures into actionable next steps."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_eval.answer.generation import BM25_BASELINE, load_jsonl
from traffic_eval.gold_v2.core import load_cases
from traffic_eval.retrieval.ablation import search_variant


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
]
DEFAULT_REPORT_PATH = Path("data/laws/eval/research/gold_v2_answer_phase6/answer_eval_report.json")
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_DIR = Path("data/laws/eval/research/gold_v2_answer_phase6_triage")

PHASE5_REASONING = {"multi_hop", "temporal"}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def case_map(cases: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(case["id"]): case for case in cases}


def rank_map(results: list[dict[str, Any]]) -> dict[str, int]:
    return {str(row["chunk_id"]): idx for idx, row in enumerate(results, start=1)}


def expected_rank_evidence(expected: Iterable[str], ranks: dict[str, int], *, top_k: int, rank_depth: int) -> dict[str, Any]:
    expected_ids = list(map(str, expected))
    expected_ranks = {chunk_id: ranks[chunk_id] for chunk_id in expected_ids if chunk_id in ranks}
    missing = [chunk_id for chunk_id in expected_ids if chunk_id not in expected_ranks]
    best_rank = min(expected_ranks.values()) if expected_ranks else None
    found_at_10 = any(rank <= top_k for rank in expected_ranks.values())
    found_at_20 = any(rank <= 20 for rank in expected_ranks.values())
    found_at_depth = any(rank <= rank_depth for rank in expected_ranks.values())
    return {
        "expected_ranks_top_depth": expected_ranks,
        "missing_expected_citations": missing,
        "best_expected_rank": best_rank,
        "expected_found_at_10": found_at_10,
        "expected_found_at_20": found_at_20,
        "expected_found_at_depth": found_at_depth,
    }


def is_phase5_shape(row: dict[str, Any]) -> bool:
    domain = str(row.get("domain") or "")
    reasoning = str(row.get("reasoning_type") or "")
    expected = row.get("expected_citations") or []
    expected_docs = row.get("expected_doc_ids") or []
    return (
        reasoning in PHASE5_REASONING
        or domain.startswith("validity_")
        or len(expected) >= 2
        or len(expected_docs) >= 2
    )


def classify_final_action(row: dict[str, Any]) -> tuple[str, str]:
    buckets = set(row.get("failure_buckets") or [])
    if not buckets:
        return "none", "no Phase 6 failure buckets"

    if not bool(row.get("answerable")) and row.get("refusal_correct") is True:
        return "none", "expected refusal was correct; fact/citation bucket is accepted evaluator artifact"

    if buckets == {"forbidden_claim"}:
        return "gold_case_or_evaluator_review", "forbidden-only failure; likely token-overlap or negation review"

    if "refusal_miss" in buckets:
        return "fix_refusal_policy", "unanswerable case was not refused"

    expected = set(map(str, row.get("expected_citations") or []))
    all_found_at_10 = bool(row.get("all_expected_support_top10"))
    partial_found_at_10 = bool(row.get("partial_expected_support_top10"))
    best_rank = row.get("best_expected_rank")
    in_rerank_band = isinstance(best_rank, int) and row["top_k"] < best_rank <= row["rank_depth"]

    if is_phase5_shape(row) and buckets & {"missing_fact", "missing_citation", "over_refusal"}:
        if all_found_at_10 and expected:
            return "fix_context_formatting_or_prompt", "all expected support is already in top-k for a complex case"
        if partial_found_at_10 and expected:
            return "partial_top10_support", "only partial expected support is in top-k; context packing or support expansion is needed"
        return "phase5_graph_validity_candidate", "complex reasoning or validity case is missing support/context"

    if expected and all_found_at_10:
        return "fix_context_formatting_or_prompt", "all expected support is already in top-k"

    if expected and partial_found_at_10:
        return "partial_top10_support", "only partial expected support is in top-k"

    if expected and in_rerank_band:
        return "phase4_rerank_candidate", f"best expected citation is rank {best_rank}, outside top-k but inside rank depth"

    if expected and best_rank is None:
        return "retrieval_query_gap", "expected citation not found within rank depth"

    if "wrong_citation" in buckets:
        return "fix_citation_sanitation", "unexpected citation emitted"

    return "manual_triage", "no deterministic rule matched"


def missed_docs(expected_docs: Iterable[str], retrieved_docs: Iterable[str]) -> list[str]:
    retrieved = set(map(str, retrieved_docs))
    return [doc_id for doc_id in map(str, expected_docs) if doc_id not in retrieved]


def triage_row(
    result_row: dict[str, Any],
    *,
    gold_case: dict[str, Any],
    ranks: dict[str, int],
    rank_depth_results: list[dict[str, Any]],
    top_k: int,
    rank_depth: int,
) -> dict[str, Any]:
    expected = list(map(str, result_row.get("expected_citations") or []))
    evidence = expected_rank_evidence(expected, ranks, top_k=top_k, rank_depth=rank_depth)
    retrieved_top10 = list(map(str, (result_row.get("meta") or {}).get("retrieved_chunk_ids") or []))[:top_k]
    retrieved_depth = [str(row["chunk_id"]) for row in rank_depth_results[:rank_depth]]
    retrieved_docs_top10 = [str(row.get("doc_id")) for row in rank_depth_results[:top_k] if row.get("doc_id")]
    expected_docs = list(map(str, gold_case.get("expected_doc_ids") or result_row.get("expected_doc_ids") or []))
    row = {
        "case_id": result_row["case_id"],
        "split": result_row.get("split"),
        "domain": result_row.get("domain"),
        "reasoning_type": result_row.get("reasoning_type"),
        "answerable": bool(result_row.get("answerable")),
        "question": result_row.get("question"),
        "failure_buckets": list(result_row.get("failure_buckets") or []),
        "phase6_suggested_action": result_row.get("suggested_next_action"),
        "expected_citations": expected,
        "actual_citations": list(map(str, result_row.get("actual_citations") or [])),
        "retrieved_top10": retrieved_top10,
        "retrieved_top_depth": retrieved_depth,
        "expected_doc_ids": expected_docs,
        "retrieved_docs_top10": retrieved_docs_top10,
        "missed_expected_docs_top10": missed_docs(expected_docs, retrieved_docs_top10),
        "top_k": top_k,
        "rank_depth": rank_depth,
        "required_fact_recall": result_row.get("required_fact_recall"),
        "citation_recall": result_row.get("citation_recall"),
        "citation_precision": result_row.get("citation_precision"),
        "refusal_correct": result_row.get("refusal_correct"),
        "forbidden_claim_rate": result_row.get("forbidden_claim_rate"),
        **evidence,
    }
    row["partial_expected_support_top10"] = bool(set(expected) & set(retrieved_top10))
    row["all_expected_support_top10"] = bool(expected and set(expected) <= set(retrieved_top10))
    final_action, final_reason = classify_final_action(row)
    row["final_action"] = final_action
    row["final_reason"] = final_reason
    return row


def run_triage(
    *,
    gold_paths: list[Path],
    report_path: Path,
    chunks_path: Path,
    top_k: int,
    rank_depth: int,
) -> dict[str, Any]:
    report = load_json(report_path)
    cases = case_map(load_cases(gold_paths))
    chunks = load_jsonl(chunks_path)
    index = build_bm25_index(chunks)

    rows: list[dict[str, Any]] = []
    for result_row in report.get("results") or []:
        case_id = str(result_row["case_id"])
        gold_case = cases[case_id]
        query = str(gold_case.get("question") or gold_case.get("query") or result_row.get("question") or "")
        rank_results, _filters = search_variant(index, query, BM25_BASELINE, top_k=rank_depth)
        rows.append(
            triage_row(
                result_row,
                gold_case=gold_case,
                ranks=rank_map(rank_results),
                rank_depth_results=rank_results,
                top_k=top_k,
                rank_depth=rank_depth,
            )
        )

    failed_rows = [row for row in rows if row["failure_buckets"]]
    return {
        "input_report": str(report_path),
        "gold_paths": [str(path) for path in gold_paths],
        "chunks_path": str(chunks_path),
        "top_k": top_k,
        "rank_depth": rank_depth,
        "case_count": len(rows),
        "failed_case_count": len(failed_rows),
        "final_action_counts": dict(Counter(row["final_action"] for row in rows)),
        "failed_final_action_counts": dict(Counter(row["final_action"] for row in failed_rows)),
        "phase6_suggested_action_counts": dict(Counter(str(row.get("phase6_suggested_action")) for row in rows)),
        "rows": rows,
    }


def fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "case_id",
        "split",
        "domain",
        "reasoning_type",
        "answerable",
        "failure_buckets",
        "phase6_suggested_action",
        "final_action",
        "final_reason",
        "best_expected_rank",
        "expected_found_at_10",
        "expected_found_at_20",
        "expected_found_at_depth",
        "expected_citations",
        "actual_citations",
        "expected_doc_ids",
        "missed_expected_docs_top10",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    field: ";".join(map(str, row.get(field) or []))
                    if field in {"failure_buckets", "expected_citations", "actual_citations", "expected_doc_ids", "missed_expected_docs_top10"}
                    else row.get(field)
                    for field in fieldnames
                }
            )


def action_rows(report: dict[str, Any], action: str) -> list[dict[str, Any]]:
    return [row for row in report["rows"] if row["final_action"] == action]


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Gold v2 Phase 6.5 failure triage summary",
        "",
        f"- Cases: `{report['case_count']}`",
        f"- Failed cases: `{report['failed_case_count']}`",
        f"- Top-k: `{report['top_k']}`",
        f"- Rank depth: `{report['rank_depth']}`",
        "",
        "## Final Actions",
        "",
        "| Final action | Cases |",
        "|---|---:|",
    ]
    for action, count in sorted(report["final_action_counts"].items()):
        lines.append(f"| `{action}` | {count} |")
    lines.extend(["", "## Failed Case Actions", "", "| Final action | Failed cases |", "|---|---:|"])
    for action, count in sorted(report["failed_final_action_counts"].items()):
        lines.append(f"| `{action}` | {count} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_candidate_report(path: Path, title: str, rows: list[dict[str, Any]]) -> None:
    lines = [f"# {title}", "", f"Cases: `{len(rows)}`", ""]
    if not rows:
        lines.append("No cases.")
    for row in rows:
        ranks = ", ".join(f"{key}={value}" for key, value in sorted((row.get("expected_ranks_top_depth") or {}).items()))
        lines.extend(
            [
                f"## {row['case_id']}",
                "",
                f"- Final reason: {row['final_reason']}",
                f"- Split: `{row['split']}`",
                f"- Domain: `{row['domain']}`",
                f"- Reasoning: `{row['reasoning_type']}`",
                f"- Question: {row.get('question')}",
                f"- Failure buckets: `{', '.join(row['failure_buckets'])}`",
                f"- Expected citations: `{', '.join(row['expected_citations'])}`",
                f"- Expected ranks top depth: `{ranks}`",
                f"- Best expected rank: `{row.get('best_expected_rank')}`",
                f"- Missed expected docs top10: `{', '.join(row.get('missed_expected_docs_top10') or [])}`",
                "",
            ]
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_decision(path: Path, report: dict[str, Any]) -> None:
    failed_counts = report["failed_final_action_counts"]
    next_action = "Phase 7 can be planned after creating backlogs for Phase 5, Phase 4, prompt/context and evaluator review."
    if failed_counts.get("phase5_graph_validity_candidate", 0):
        next_action = "Prioritize Phase 5 graph/validity because it is the largest confirmed failure group."
    lines = [
        "# Gold v2 Phase 6.5 failure triage decision",
        "",
        "## Status",
        "",
        "- Status: `phase6_5_failure_triage_complete`",
        f"- Cases triaged: `{report['case_count']}`",
        f"- Failed cases triaged: `{report['failed_case_count']}`",
        f"- Rank depth: `{report['rank_depth']}`",
        "",
        "## Failed Case Actions",
        "",
        "| Final action | Failed cases |",
        "|---|---:|",
    ]
    for action, count in sorted(failed_counts.items()):
        lines.append(f"| `{action}` | {count} |")
    lines.extend(
        [
            "",
            "## Decision",
            "",
            next_action,
            "",
            "Do not move directly to Phase 7 until these confirmed backlogs are either accepted or scheduled.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_reports(report: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "triage_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    write_csv(out_dir / "triage_cases.csv", report["rows"])
    write_summary(out_dir / "triage_summary.md", report)
    write_candidate_report(out_dir / "rerank_candidates.md", "Phase 4 rerank candidates", action_rows(report, "phase4_rerank_candidate"))
    write_candidate_report(out_dir / "phase5_candidates.md", "Phase 5 graph/validity candidates", action_rows(report, "phase5_graph_validity_candidate"))
    write_candidate_report(out_dir / "evaluator_review.md", "Gold/evaluator review candidates", action_rows(report, "gold_case_or_evaluator_review"))
    write_candidate_report(out_dir / "context_prompt_candidates.md", "Context formatting or prompt candidates", action_rows(report, "fix_context_formatting_or_prompt"))
    write_candidate_report(out_dir / "partial_top10_support.md", "Partial top-10 support candidates", action_rows(report, "partial_top10_support"))
    write_candidate_report(out_dir / "retrieval_query_gap.md", "Retrieval/query gap candidates", action_rows(report, "retrieval_query_gap"))
    write_decision(out_dir / "decision.md", report)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Triage Phase 6 answer-evaluation failures.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    args = parser.parse_args(argv)

    report = run_triage(
        gold_paths=args.gold,
        report_path=args.report,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
    )
    write_reports(report, args.out_dir)
    print(
        json.dumps(
            {
                "case_count": report["case_count"],
                "failed_case_count": report["failed_case_count"],
                "failed_final_action_counts": report["failed_final_action_counts"],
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
