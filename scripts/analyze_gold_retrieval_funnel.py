"""Measure where reviewed Gold evidence drops out of the production retrieval funnel.

The runner is intentionally offline: it loads the frozen corpus and local models,
then records only identifiers and ranks.  It never exposes diagnostic internals
through the public API.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from traffic_rag.runtime.legal_candidate_gate import evaluate_legal_candidate_gate
from traffic_rag.runtime.legal_candidate_selector import select_claim_aware_evidence
from traffic_rag.runtime.legal_claims import build_evidence_claim_plan
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig


def canonical_location(chunk_id: str) -> str:
    """Normalize build-local chunk IDs and split PDF document suffixes."""
    parts = str(chunk_id).split("::")
    if not parts:
        return ""
    if parts[0].endswith(("-P1", "-P2")):
        parts[0] = parts[0][:-3]
    if len(parts) > 1 and parts[-1].isdigit():
        parts.pop()
    return "::".join(parts)


def location_hits(expected: Iterable[str], observed: Iterable[str]) -> set[str]:
    expected_locations = {canonical_location(value) for value in expected if value}
    observed_locations = {canonical_location(value) for value in observed if value}
    return expected_locations & observed_locations


def all_locations_hit(expected: Iterable[str], observed: Iterable[str]) -> bool:
    """Return whether every distinct expected legal location was observed."""
    expected_locations = {canonical_location(value) for value in expected if value}
    observed_locations = {canonical_location(value) for value in observed if value}
    return bool(expected_locations) and expected_locations <= observed_locations


def classify_failure(
    *,
    expected: Iterable[str],
    corpus_ids: Iterable[str],
    candidate_ids: Iterable[str],
    reranker_input_ids: Iterable[str],
    ranked_ids: Iterable[str],
    selected_ids: Iterable[str],
    cited_ids: Iterable[str] | None,
) -> str:
    expected = tuple(expected)
    if not expected:
        return "no_reference"
    if not location_hits(expected, corpus_ids):
        return "corpus_missing"
    if not location_hits(expected, candidate_ids):
        return "candidate_50_miss"
    if not location_hits(expected, reranker_input_ids):
        return "reranker_input_20_miss"
    if not location_hits(expected, ranked_ids):
        return "reranked_10_miss"
    if not location_hits(expected, selected_ids):
        return "selector_miss"
    if cited_ids is None:
        return "selected_not_generation_scored"
    if not location_hits(expected, cited_ids):
        return "citation_miss"
    return "success"


def _answer_citations(path: Path | None) -> dict[str, list[str]]:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(row.get("case_id")): [str(value) for value in row.get("citations") or []]
        for row in payload.get("rows") or []
    }


def _ids(rows: Iterable[dict[str, Any]]) -> list[str]:
    return [str(row.get("chunk_id")) for row in rows if row.get("chunk_id")]


def run(args: argparse.Namespace) -> dict[str, Any]:
    cases = json.loads(args.fixture.read_text(encoding="utf-8"))
    selected_case_ids = set(args.case_id or [])
    if selected_case_ids:
        cases = [case for case in cases if str(case.get("case_id")) in selected_case_ids]
    if args.max_cases is not None:
        cases = cases[: max(0, args.max_cases)]
    citations_by_case = _answer_citations(args.answer_report)
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(
        variant=args.variant,
        chunks_path=args.chunks,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        reranker_enabled=not args.no_reranker,
        reranker_model_path=args.reranker_model,
        reranker_candidate_k=args.reranker_candidate_k,
        reranker_threads=args.reranker_threads,
        hybrid_e5_enabled=args.hybrid_e5,
        e5_embeddings_path=args.e5_embeddings,
        e5_metadata_path=args.e5_metadata,
        e5_local_files_only=True,
    ))
    corpus_ids = list(retriever.chunks_by_id)
    rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()

    for index, case in enumerate(cases, start=1):
        case_id = str(case["case_id"])
        expected = [str(value) for value in case.get("expected_citations") or []]
        retrieval = retriever.retrieve(str(case["query"]))
        candidate_ids = [str(value) for value in retrieval.get("candidate_pool_ids") or []][: args.candidate_k]
        reranker_input_ids = candidate_ids[: args.reranker_candidate_k]
        ranked_ids = [str(value) for value in retrieval.get("retrieved_chunk_ids") or []][: args.top_k]
        context_chunks = [retriever.chunks_by_id[value] for value in ranked_ids if value in retriever.chunks_by_id]
        pool_chunks = [retriever.chunks_by_id[value] for value in candidate_ids if value in retriever.chunks_by_id]
        gate = evaluate_legal_candidate_gate(
            str(case["query"]), retrieval, context_chunks, candidate_pool_chunks=pool_chunks or None,
        )
        selector = select_claim_aware_evidence(
            str(case["query"]),
            retrieval,
            context_chunks,
            candidate_pool_chunks=pool_chunks or None,
            claim_plan=build_evidence_claim_plan(str(case["query"])),
            preferred_chunk_ids=gate.admitted_chunk_ids,
        )
        selected_ids = list(selector.admitted_chunk_ids)
        cited_ids = citations_by_case.get(case_id) if args.answer_report is not None else None
        bucket = classify_failure(
            expected=expected,
            corpus_ids=corpus_ids,
            candidate_ids=candidate_ids,
            reranker_input_ids=reranker_input_ids,
            ranked_ids=ranked_ids,
            selected_ids=selected_ids,
            cited_ids=cited_ids,
        )
        counts[bucket] += 1
        row = {
            "case_id": case_id,
            "query_group": case.get("query_group"),
            "expected_locations": sorted({canonical_location(value) for value in expected}),
            "candidate_50_hit": bool(location_hits(expected, candidate_ids)),
            "reranker_input_20_hit": bool(location_hits(expected, reranker_input_ids)),
            "reranked_10_hit": bool(location_hits(expected, ranked_ids)),
            "selector_hit": bool(location_hits(expected, selected_ids)),
            "citation_hit": None if cited_ids is None else bool(location_hits(expected, cited_ids)),
            "candidate_50_all_hit": all_locations_hit(expected, candidate_ids),
            "reranker_input_20_all_hit": all_locations_hit(expected, reranker_input_ids),
            "reranked_10_all_hit": all_locations_hit(expected, ranked_ids),
            "selector_all_hit": all_locations_hit(expected, selected_ids),
            "citation_all_hit": None if cited_ids is None else all_locations_hit(expected, cited_ids),
            "candidate_ids": candidate_ids,
            "reranker_input_ids": reranker_input_ids,
            "ranked_ids": ranked_ids,
            "selected_ids": selected_ids,
            "cited_ids": cited_ids,
            "reranker": retrieval.get("reranker"),
            "selector_passed": selector.passed,
            "selector_reason_code": selector.reason_code,
            "failure_stage": bucket,
        }
        rows.append(row)
        print(f"[{index}/{len(cases)}] {case_id} {bucket}", flush=True)

    referenced = [row for row in rows if row["expected_locations"]]
    def rate(key: str) -> float:
        return round(sum(bool(row[key]) for row in referenced) / len(referenced), 4) if referenced else 0.0

    report = {
        "schema_version": "gold-retrieval-funnel-v1",
        "fixture": str(args.fixture),
        "chunks": str(args.chunks),
        "answer_report": str(args.answer_report) if args.answer_report else None,
        "retrieval_depths": {
            "candidate_k": args.candidate_k,
            "reranker_candidate_k": args.reranker_candidate_k,
            "top_k": args.top_k,
        },
        "case_count": len(rows),
        "referenced_case_count": len(referenced),
        "stage_rates": {
            "candidate_50_recall": rate("candidate_50_hit"),
            "reranker_input_20_recall": rate("reranker_input_20_hit"),
            "reranked_10_recall": rate("reranked_10_hit"),
            "selector_recall": rate("selector_hit"),
            "citation_recall": None if args.answer_report is None else rate("citation_hit"),
        },
        "stage_all_rates": {
            "candidate_50_all_recall": rate("candidate_50_all_hit"),
            "reranker_input_20_all_recall": rate("reranker_input_20_all_hit"),
            "reranked_10_all_recall": rate("reranked_10_all_hit"),
            "selector_all_recall": rate("selector_all_hit"),
            "citation_all_recall": None if args.answer_report is None else rate("citation_all_hit"),
        },
        "failure_counts": dict(sorted(counts.items())),
        "rows": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--answer-report", type=Path)
    parser.add_argument("--max-cases", type=int)
    parser.add_argument("--case-id", action="append", default=[])
    parser.add_argument("--variant", default="bm25_safe_router")
    parser.add_argument("--reranker-model", type=Path, default=Path("models/legal-reranker-int8/model-int8.onnx"))
    parser.add_argument("--reranker-threads", type=int, default=2)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--reranker-candidate-k", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--no-reranker", action="store_true")
    parser.add_argument("--hybrid-e5", action="store_true")
    parser.add_argument("--e5-embeddings", type=Path, default=Path("data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.npz"))
    parser.add_argument("--e5-metadata", type=Path, default=Path("data/laws/workspace_v2/vectors/e5_base/e5_base_781356946feee0f2.json"))
    args = parser.parse_args()
    report = run(args)
    print(json.dumps({key: report[key] for key in ("case_count", "referenced_case_count", "stage_rates", "stage_all_rates", "failure_counts")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
