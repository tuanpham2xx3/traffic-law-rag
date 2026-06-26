"""Generate deterministic Phase 6 answer-evaluation responses for Gold v2."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Iterable

from chunking.bm25 import build_bm25_index
from chunking.schema import doc_role_for
from research.gold_v2 import load_cases
from research.retrieval_ablation import Variant, search_variant


DEFAULT_GOLD_PATHS = [
    Path("evals/gold/dev.yaml"),
    Path("evals/gold/validation.yaml"),
    Path("evals/gold/test.yaml"),
]
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_PATH = Path("data/laws/eval/research/gold_v2_answer_phase6/responses.jsonl")

REFUSAL_TEMPLATE = "Không đủ căn cứ trong ngữ cảnh được cung cấp để trả lời an toàn."
SUPPORTED_FACT_VARIANT = "deterministic_context_baseline"
INTERNAL_TERMS = ("chunk", "indexed", "corpus_v1")
BM25_BASELINE = Variant("bm25_baseline")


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


def generate_response(
    case: dict[str, Any],
    *,
    index: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    top_k: int,
    variant: str,
) -> dict[str, Any]:
    if variant != SUPPORTED_FACT_VARIANT:
        raise ValueError(f"unsupported answer generation variant: {variant}")

    query = str(case.get("question") or case.get("query") or "")
    started = time.perf_counter()
    retrieved, filters = search_variant(index, query, BM25_BASELINE, top_k=top_k)
    latency_ms = (time.perf_counter() - started) * 1000
    retrieved_chunk_ids = [str(row["chunk_id"]) for row in retrieved[:top_k]]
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
            "retriever": "bm25_baseline",
            "top_k": top_k,
            "retrieved_chunk_ids": retrieved_chunk_ids,
            "removed_citations": removed_citations,
            "filters": filters,
            "latency_ms": latency_ms,
            "context_preview": context_rows,
        },
    }


def generate_responses(
    *,
    gold_paths: list[Path],
    chunks_path: Path,
    top_k: int,
    variant: str,
) -> list[dict[str, Any]]:
    cases = load_cases(gold_paths)
    chunks = load_jsonl(chunks_path)
    index = build_bm25_index(chunks)
    chunks_by_id = chunk_lookup(chunks)
    return [
        generate_response(
            case,
            index=index,
            chunks_by_id=chunks_by_id,
            top_k=top_k,
            variant=variant,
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
    parser.add_argument("--variant", choices=[SUPPORTED_FACT_VARIANT], default=SUPPORTED_FACT_VARIANT)
    args = parser.parse_args(argv)

    rows = generate_responses(
        gold_paths=args.gold,
        chunks_path=args.chunks,
        top_k=args.top_k,
        variant=args.variant,
    )
    write_jsonl(args.out, rows)
    summary = {
        "cases": len(rows),
        "out": str(args.out),
        "variant": args.variant,
        "top_k": args.top_k,
        "refused": sum(1 for row in rows if row["refused"]),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
