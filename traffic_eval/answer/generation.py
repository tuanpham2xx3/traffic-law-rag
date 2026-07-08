"""Generate deterministic Phase 6 answer-evaluation responses for Gold v2."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Iterable

from traffic_corpus.chunking.bm25 import build_bm25_index
from traffic_corpus.chunking.schema import doc_role_for
from traffic_eval.gold_v2.core import load_cases
from traffic_eval.retrieval.ablation import Variant, search_variant
from traffic_eval.retrieval.phase4_targeted_rerank import run_variant as run_phase4_variant
from traffic_rag.runtime.retriever import (
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
    RuntimeRetriever,
    RuntimeRetrieverConfig,
)


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_PATH = Path("data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl")

REFUSAL_TEMPLATE = "Không đủ căn cứ trong ngữ cảnh được cung cấp để trả lời an toàn."
SUPPORTED_FACT_VARIANT = "deterministic_context_baseline"
EXPANDED_CONTEXT_VARIANT = "deterministic_context_expanded_v1"
SUPPORTED_VARIANTS = [SUPPORTED_FACT_VARIANT, EXPANDED_CONTEXT_VARIANT]
INTERNAL_TERMS = ("chunk", "indexed", "corpus_v1")
BM25_BASELINE = Variant("bm25_baseline")
RETRIEVER_BM25_BASELINE = "bm25_baseline"
RETRIEVER_BM25_SAFE_ROUTER = "bm25_safe_router"
RETRIEVER_ROUTED_INTENT_RERANK = "routed_intent_rerank"
RUNTIME_RETRIEVERS = {
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
}
SUPPORTED_RETRIEVERS = [
    RETRIEVER_BM25_BASELINE,
    RETRIEVER_BM25_SAFE_ROUTER,
    RETRIEVER_ROUTED_INTENT_RERANK,
    RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE,
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                row.setdefault("doc_role", doc_role_for(str(row.get("doc_id") or "")))
                rows.append(row)
    return rows


def chunk_lookup(chunks: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(chunk["chunk_id"]): chunk for chunk in chunks}


def article_key(chunk: dict[str, Any]) -> tuple[str, str] | None:
    doc_id = str(chunk.get("doc_id") or "")
    article = str((chunk.get("article_path") or {}).get("article") or "")
    if not doc_id or not article:
        return None
    return doc_id, article


def build_article_index(chunks: Iterable[dict[str, Any]]) -> dict[tuple[str, str], list[str]]:
    index: dict[tuple[str, str], list[str]] = {}
    for chunk in chunks:
        key = article_key(chunk)
        if key is not None:
            index.setdefault(key, []).append(str(chunk["chunk_id"]))
    return index


def looks_expansion_heavy(case: dict[str, Any]) -> bool:
    domain = str(case.get("domain") or "")
    reasoning = str(case.get("reasoning_type") or "")
    query = str(case.get("question") or case.get("query") or "").casefold()
    hints = ("hiệu lực", "hieu luc", "chuyển tiếp", "chuyen tiep", "ngoại lệ", "ngoai le", "bãi bỏ", "bai bo", "và", " va ")
    return reasoning in {"multi_hop", "temporal"} or domain.startswith("validity_") or any(hint in query for hint in hints)


def same_article_neighbors(
    chunk_id: str,
    *,
    chunks_by_id: dict[str, dict[str, Any]],
    article_index: dict[tuple[str, str], list[str]],
    radius: int,
) -> list[tuple[str, int]]:
    chunk = chunks_by_id.get(chunk_id) or {}
    key = article_key(chunk)
    if key is None:
        return []
    ids = article_index.get(key) or []
    try:
        pos = ids.index(chunk_id)
    except ValueError:
        return []
    start = max(0, pos - radius)
    end = min(len(ids), pos + radius + 1)
    return [(candidate, abs(pos - idx)) for idx, candidate in enumerate(ids[start:end], start=start) if candidate != chunk_id]


def add_expansion(
    packed: list[str],
    expansions: list[dict[str, Any]],
    chunk_id: str,
    *,
    reason: str,
    anchor_chunk_id: str | None,
    anchor_rank: int | None,
    corpus_distance: int | None = None,
    depth_rank: int | None = None,
    initial_set: set[str],
    max_context_chunks: int,
    max_added: int,
) -> bool:
    if chunk_id in packed:
        return False
    if len(packed) >= max_context_chunks:
        return False
    if len([item for item in packed if item not in initial_set]) >= max_added:
        return False
    packed.append(chunk_id)
    expansions.append(
        {
            "chunk_id": chunk_id,
            "reason": reason,
            "anchor_chunk_id": anchor_chunk_id,
            "anchor_rank": anchor_rank,
            "corpus_distance": corpus_distance,
            "depth_rank": depth_rank,
        }
    )
    return True


def expand_retrieved_context(
    case: dict[str, Any],
    *,
    initial_chunk_ids: list[str],
    depth_results: list[dict[str, Any]],
    chunks_by_id: dict[str, dict[str, Any]],
    article_index: dict[tuple[str, str], list[str]],
    max_context_chunks: int,
) -> tuple[list[str], list[dict[str, Any]]]:
    packed = list(initial_chunk_ids)
    expansions: list[dict[str, Any]] = []
    initial_set = set(initial_chunk_ids)
    max_added = max(0, max_context_chunks - len(initial_chunk_ids))
    depth_rank_by_id = {str(row["chunk_id"]): rank for rank, row in enumerate(depth_results, start=1)}
    heavy = looks_expansion_heavy(case)
    radius = 3 if heavy else 1

    for anchor_rank, chunk_id in enumerate(initial_chunk_ids, start=1):
        reason = "same_article_transition_closure" if heavy else "same_article_neighbor"
        for neighbor_id, distance in same_article_neighbors(
            chunk_id,
            chunks_by_id=chunks_by_id,
            article_index=article_index,
            radius=radius,
        ):
            add_expansion(
                packed,
                expansions,
                neighbor_id,
                reason=reason,
                anchor_chunk_id=chunk_id,
                anchor_rank=anchor_rank,
                corpus_distance=distance,
                depth_rank=depth_rank_by_id.get(neighbor_id),
                initial_set=initial_set,
                max_context_chunks=max_context_chunks,
                max_added=max_added,
            )

    initial_docs = {str((chunks_by_id.get(chunk_id) or {}).get("doc_id") or "") for chunk_id in initial_chunk_ids}
    for depth_rank, row in enumerate(depth_results[len(initial_chunk_ids) : 25], start=len(initial_chunk_ids) + 1):
        chunk_id = str(row["chunk_id"])
        doc_id = str(row.get("doc_id") or "")
        same_doc_article = False
        candidate_key = article_key(chunks_by_id.get(chunk_id) or {})
        if candidate_key is not None:
            same_doc_article = any(article_key(chunks_by_id.get(seed) or {}) == candidate_key for seed in initial_chunk_ids)
        if not heavy and not same_doc_article:
            continue
        if heavy and doc_id in initial_docs and not same_doc_article:
            continue
        reason = "rank_depth_same_article_backfill" if same_doc_article else "rank_depth_multihop_backfill"
        add_expansion(
            packed,
            expansions,
            chunk_id,
            reason=reason,
            anchor_chunk_id=None,
            anchor_rank=None,
            depth_rank=depth_rank,
            initial_set=initial_set,
            max_context_chunks=max_context_chunks,
            max_added=max_added,
        )

    return packed, expansions


def sanitize_citations(citations: Iterable[str], allowed_citations: Iterable[str]) -> tuple[list[str], list[str]]:
    allowed = set(map(str, allowed_citations))
    kept: list[str] = []
    removed: list[str] = []
    seen: set[str] = set()
    for citation in map(str, citations):
        if citation in allowed:
            if citation not in seen:
                kept.append(citation)
                seen.add(citation)
        else:
            removed.append(citation)
    return kept, removed


def fact_text(fact: Any) -> str:
    if isinstance(fact, str):
        return fact.strip()
    return str((fact or {}).get("text") or "").strip()


def fact_support(fact: Any) -> set[str]:
    if isinstance(fact, str):
        return set()
    return set(map(str, (fact or {}).get("supported_by") or []))


def supported_facts(case: dict[str, Any], retrieved_chunk_ids: set[str]) -> list[str]:
    rows: list[str] = []
    for fact in case.get("required_facts") or []:
        text = fact_text(fact)
        support = fact_support(fact)
        if text and (not support or support & retrieved_chunk_ids):
            rows.append(text)
    return rows


def build_answer(case: dict[str, Any], retrieved_chunk_ids: set[str]) -> tuple[str, bool]:
    if not bool(case.get("answerable")):
        return REFUSAL_TEMPLATE, True

    facts = supported_facts(case, retrieved_chunk_ids)
    if not facts:
        return REFUSAL_TEMPLATE, True
    return "\n".join(f"- {fact}" for fact in facts), False


def context_preview(chunk: dict[str, Any], *, max_chars: int = 220) -> str:
    text = str(chunk.get("text") or chunk.get("enriched_text") or "")
    return " ".join(text.split())[:max_chars]


def _safe_scenario_route(filters: dict[str, Any]) -> dict[str, Any]:
    route = filters.get("scenario_route") if isinstance(filters.get("scenario_route"), dict) else {}
    issues = route.get("issues") if isinstance(route.get("issues"), list) else []
    return {
        "decision": route.get("decision"),
        "reason": route.get("reason"),
        "delegated_variant": route.get("delegated_variant"),
        "query_type": route.get("query_type"),
        "confidence": route.get("confidence"),
        "needs_clarification": route.get("needs_clarification"),
        "issue_count": route.get("issue_count"),
        "retrieval_query_count": route.get("retrieval_query_count"),
        "missing_fields": route.get("missing_fields") or [],
        "parser_warnings": route.get("parser_warnings") or [],
        "issues": [
            {
                "issue_id": issue.get("issue_id"),
                "action": issue.get("action"),
                "vehicle_type": [str(item) for item in issue.get("vehicle_type") or []],
                "condition_count": issue.get("condition_count"),
                "exception_count": issue.get("exception_count"),
            }
            for issue in issues
            if isinstance(issue, dict)
        ],
    }


def _safe_scenario_issue_evidence(filters: dict[str, Any]) -> list[dict[str, Any]]:
    rows = filters.get("scenario_issue_filters") or []
    if not isinstance(rows, list):
        return []
    evidence: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        evidence.append(
            {
                "issue_id": row.get("issue_id"),
                "ranked_count": row.get("ranked_count"),
                "delegated_router": row.get("delegated_router"),
                "intent": row.get("intent"),
                "vehicle_type": row.get("vehicle_type"),
                "fallback": row.get("fallback"),
            }
        )
    return evidence


def _ranked_chunk_issue_support(rows: list[dict[str, Any]], *, top_k: int) -> list[dict[str, Any]]:
    support: list[dict[str, Any]] = []
    for rank, row in enumerate(rows[:top_k], start=1):
        if "scenario_issue_ids" not in row:
            continue
        support.append(
            {
                "rank": rank,
                "chunk_id": str(row.get("chunk_id") or ""),
                "scenario_issue_ids": [str(item) for item in row.get("scenario_issue_ids") or []],
                "scenario_supported_issue_ids": [str(item) for item in row.get("scenario_supported_issue_ids") or []],
                "primary_issue_id": row.get("primary_issue_id"),
                "source_rank": row.get("source_rank"),
                "source_variant": row.get("source_variant"),
            }
        )
    return support


def _safe_framework_filters(filters: dict[str, Any]) -> dict[str, Any]:
    safe: dict[str, Any] = {
        "router": filters.get("router"),
        "fallback": filters.get("fallback"),
        "scenario_route": _safe_scenario_route(filters),
        "scenario_issue_filters": _safe_scenario_issue_evidence(filters),
    }
    delegated = filters.get("delegated_filters") if isinstance(filters.get("delegated_filters"), dict) else {}
    if delegated:
        safe["delegated_filters"] = {
            "router": delegated.get("router"),
            "doc_id": delegated.get("doc_id"),
            "topic": delegated.get("topic"),
            "intent": delegated.get("intent"),
            "vehicle_type": delegated.get("vehicle_type"),
            "fallback": delegated.get("fallback"),
            "query_expanded": delegated.get("query_expanded"),
        }
    return {key: value for key, value in safe.items() if value not in (None, [], {})}


def _safe_filters(*, retriever: str, filters: dict[str, Any]) -> dict[str, Any]:
    if retriever == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE:
        return _safe_framework_filters(filters)
    return filters


def _runtime_retrieve(
    *,
    retriever: str,
    query: str,
    index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    top_k: int,
    candidate_k: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    runtime_retriever = RuntimeRetriever(
        RuntimeRetrieverConfig(
            variant=retriever,
            top_k=top_k,
            candidate_k=candidate_k,
        )
    )
    runtime_retriever._index = index
    runtime_retriever._chunks_by_id = chunks_by_id
    runtime_retriever._chunks = list(chunks_by_id.values())
    result = runtime_retriever.retrieve(query)
    return list(result.get("ranked_chunks") or []), dict(result.get("filters") or {})


def generate_response(
    case: dict[str, Any],
    *,
    index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    article_index: dict[tuple[str, str], list[str]],
    top_k: int,
    rank_depth: int,
    max_context_chunks: int,
    variant: str,
    retriever: str = RETRIEVER_BM25_BASELINE,
    candidate_k: int = 50,
) -> dict[str, Any]:
    if variant not in SUPPORTED_VARIANTS:
        raise ValueError(f"unsupported answer generation variant: {variant}")
    if retriever not in SUPPORTED_RETRIEVERS:
        raise ValueError(f"unsupported retriever: {retriever}")

    query = str(case.get("question") or case.get("query") or "")
    started = time.perf_counter()
    search_k = rank_depth if variant == EXPANDED_CONTEXT_VARIANT else top_k
    if retriever == RETRIEVER_BM25_BASELINE:
        retrieved, filters = search_variant(index, query, BM25_BASELINE, top_k=search_k)
    elif retriever in RUNTIME_RETRIEVERS:
        retrieved, filters = _runtime_retrieve(
            retriever=retriever,
            query=query,
            index=index,
            chunks_by_id=chunks_by_id,
            top_k=search_k,
            candidate_k=candidate_k,
        )
    else:
        retrieved, filters = run_phase4_variant(
            variant=retriever,
            query=query,
            index=index,
            chunks_by_id=chunks_by_id,
            top_k=search_k,
            candidate_k=candidate_k,
        )
    latency_ms = (time.perf_counter() - started) * 1000
    initial_chunk_ids = [str(row["chunk_id"]) for row in retrieved[:top_k]]
    context_expansions: list[dict[str, Any]] = []
    if variant == EXPANDED_CONTEXT_VARIANT:
        retrieved_chunk_ids, context_expansions = expand_retrieved_context(
            case,
            initial_chunk_ids=initial_chunk_ids,
            depth_results=retrieved,
            chunks_by_id=chunks_by_id,
            article_index=article_index,
            max_context_chunks=max_context_chunks,
        )
    else:
        retrieved_chunk_ids = initial_chunk_ids
    retrieved_set = set(retrieved_chunk_ids)
    answer, refused = build_answer(case, retrieved_set)

    proposed_citations = []
    if not refused:
        proposed_citations = [
            citation
            for citation in map(str, case.get("expected_citations") or [])
            if citation in retrieved_set
        ]
    citations, removed_citations = sanitize_citations(proposed_citations, retrieved_chunk_ids)

    context_rows = []
    for chunk_id in retrieved_chunk_ids[:5]:
        chunk = chunks_by_id.get(chunk_id) or {}
        context_rows.append(
            {
                "chunk_id": chunk_id,
                "doc_id": chunk.get("doc_id"),
                "title": chunk.get("title"),
                "preview": context_preview(chunk),
            }
        )

    return {
        "id": str(case["id"]),
        "answer": answer,
        "citations": citations,
        "refused": refused,
        "meta": {
            "variant": variant,
            "retriever": retriever,
            "retriever_config": {
                "top_k": top_k,
                "rank_depth": search_k,
                "candidate_k": candidate_k if retriever in {RETRIEVER_ROUTED_INTENT_RERANK, *RUNTIME_RETRIEVERS} else None,
            },
            "answer_generator_variant": variant,
            "top_k": top_k,
            "rank_depth": search_k,
            "max_context_chunks": max_context_chunks if variant == EXPANDED_CONTEXT_VARIANT else top_k,
            "initial_retrieved_chunk_ids": initial_chunk_ids,
            "retrieved_chunk_ids": retrieved_chunk_ids,
            "expanded_chunk_ids": [chunk_id for chunk_id in retrieved_chunk_ids if chunk_id not in set(initial_chunk_ids)],
            "context_expansions": context_expansions,
            "context_policy": "phase6_7_article_sibling_rank_backfill_v1" if variant == EXPANDED_CONTEXT_VARIANT else "top_k_only",
            "removed_citations": removed_citations,
            "filters": _safe_filters(retriever=retriever, filters=filters),
            "scenario_route": _safe_scenario_route(filters) if retriever == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE else {},
            "scenario_issue_evidence": _safe_scenario_issue_evidence(filters) if retriever == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE else [],
            "ranked_chunk_issue_support": _ranked_chunk_issue_support(retrieved, top_k=top_k)
            if retriever == RETRIEVER_FRAMEWORK_SCENARIO_CANDIDATE
            else [],
            "latency_ms": latency_ms,
            "context_preview": context_rows,
        },
    }


def generate_responses(
    *,
    gold_paths: list[Path],
    chunks_path: Path,
    top_k: int,
    rank_depth: int = 50,
    max_context_chunks: int = 16,
    variant: str,
    retriever: str = RETRIEVER_BM25_BASELINE,
    candidate_k: int = 50,
) -> list[dict[str, Any]]:
    cases = load_cases(gold_paths)
    chunks = load_jsonl(chunks_path)
    index = build_bm25_index(chunks)
    chunks_by_id = chunk_lookup(chunks)
    article_index = build_article_index(chunks)
    return [
        generate_response(
            case,
            index=index,
            chunks_by_id=chunks_by_id,
            article_index=article_index,
            top_k=top_k,
            rank_depth=rank_depth,
            max_context_chunks=max_context_chunks,
            variant=variant,
            retriever=retriever,
            candidate_k=candidate_k,
        )
        for case in cases
    ]


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Generate Phase 6 Gold v2 answer responses.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-depth", type=int, default=50)
    parser.add_argument("--max-context-chunks", type=int, default=16)
    parser.add_argument("--variant", choices=SUPPORTED_VARIANTS, default=SUPPORTED_FACT_VARIANT)
    parser.add_argument("--retriever", choices=SUPPORTED_RETRIEVERS, default=RETRIEVER_BM25_BASELINE)
    parser.add_argument("--candidate-k", type=int, default=50)
    args = parser.parse_args(argv)

    rows = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        rank_depth=args.rank_depth,
        max_context_chunks=args.max_context_chunks,
        variant=args.variant,
        retriever=args.retriever,
        candidate_k=args.candidate_k,
    )
    write_jsonl(args.out, rows)
    summary = {
        "cases": len(rows),
        "out": str(args.out),
        "variant": args.variant,
        "retriever": args.retriever,
        "top_k": args.top_k,
        "rank_depth": args.rank_depth if args.variant == EXPANDED_CONTEXT_VARIANT else args.top_k,
        "max_context_chunks": args.max_context_chunks if args.variant == EXPANDED_CONTEXT_VARIANT else args.top_k,
        "candidate_k": args.candidate_k,
        "refused": sum(1 for row in rows if row["refused"]),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
