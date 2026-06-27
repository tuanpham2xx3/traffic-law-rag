"""Build blind H1 source packs from explicit legal terms.

This module performs a literal corpus scan.  It does not import or invoke any
retriever, score BM25/vector similarity, or inspect C1/C2 evaluation outputs.
The resulting candidates are reading aids for A2/A4, not gold labels.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml


FORBIDDEN_PATH_PARTS = {
    "eval",
    "research",
    "retrieval_report",
    "retrieval_failures",
    "bm25",
    "c1",
    "c2",
}


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def assert_blind_corpus_path(path: Path) -> None:
    lowered_parts = {_normalize(part) for part in path.parts}
    stem = _normalize(path.stem)
    if lowered_parts & FORBIDDEN_PATH_PARTS or any(term in stem for term in FORBIDDEN_PATH_PARTS):
        raise ValueError(f"refusing non-corpus or retrieval-derived input: {path}")
    if path.suffix.lower() != ".jsonl" or "chunk" not in stem:
        raise ValueError("source pack input must be a raw corpus chunk JSONL")


def load_chunks(path: Path) -> list[dict[str, Any]]:
    assert_blind_corpus_path(path)
    chunks = []
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            if not record.get("chunk_id") or not record.get("doc_id") or "text" not in record:
                raise ValueError(f"invalid corpus chunk at line {line_number}")
            chunks.append(record)
    return chunks


def load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def briefs_from(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("briefs", "records", "entries"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError("brief file must be a list or contain briefs/records/entries")


def explicit_terms(brief: Mapping[str, Any]) -> list[str]:
    raw = brief.get("legal_terms", brief.get("source_terms"))
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{brief.get('brief_id')}: non-empty legal_terms/source_terms required")
    terms = []
    for value in raw:
        if not isinstance(value, str) or len(_normalize(value)) < 2:
            raise ValueError(f"{brief.get('brief_id')}: invalid explicit legal term")
        normalized = _normalize(value)
        if normalized not in terms:
            terms.append(normalized)
    return terms


def _searchable_text(chunk: Mapping[str, Any]) -> str:
    article_path = chunk.get("article_path") or {}
    fields: Iterable[Any] = (
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        chunk.get("text"),
        chunk.get("enriched_text"),
        " ".join(str(value) for value in article_path.values() if value),
        " ".join(chunk.get("heading_chain") or []),
    )
    return _normalize("\n".join(str(field) for field in fields if field))


def _public_chunk(chunk: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: chunk.get(key)
        for key in (
            "chunk_id",
            "doc_id",
            "official_symbol",
            "title",
            "article_path",
            "heading_chain",
            "level",
            "text",
            "source_md",
            "content_hash",
        )
    }


def build_source_pack(
    brief: Mapping[str, Any],
    chunks: list[Mapping[str, Any]],
    *,
    neighbor_window: int = 1,
    max_matches: int = 50,
) -> dict[str, Any]:
    if neighbor_window < 0 or neighbor_window > 3:
        raise ValueError("neighbor_window must be between 0 and 3")
    if max_matches < 1:
        raise ValueError("max_matches must be positive")
    brief_id = brief.get("brief_id")
    if not brief_id:
        raise ValueError("brief_id is required")
    terms = explicit_terms(brief)
    mode = brief.get("term_match", "any")
    if mode not in {"any", "all"}:
        raise ValueError(f"{brief_id}: term_match must be any or all")
    allowed_docs = brief.get("source_doc_ids")
    if allowed_docs is not None and (
        not isinstance(allowed_docs, list) or not all(isinstance(item, str) for item in allowed_docs)
    ):
        raise ValueError(f"{brief_id}: source_doc_ids must be a list")
    allowed_docs_set = set(allowed_docs or [])

    positions_by_doc: dict[str, list[int]] = defaultdict(list)
    for index, chunk in enumerate(chunks):
        positions_by_doc[str(chunk["doc_id"])].append(index)
    position_in_doc = {
        global_index: local_index
        for indices in positions_by_doc.values()
        for local_index, global_index in enumerate(indices)
    }

    matches = []
    for index, chunk in enumerate(chunks):
        if allowed_docs_set and chunk["doc_id"] not in allowed_docs_set:
            continue
        haystack = _searchable_text(chunk)
        matched = [term for term in terms if term in haystack]
        qualifies = bool(matched) if mode == "any" else len(matched) == len(terms)
        if not qualifies:
            continue
        doc_positions = positions_by_doc[str(chunk["doc_id"])]
        local_position = position_in_doc[index]
        context_indices = doc_positions[
            max(0, local_position - neighbor_window) : local_position + neighbor_window + 1
        ]
        matches.append(
            {
                "matched_chunk": _public_chunk(chunk),
                "matched_terms": matched,
                "context_chunks": [_public_chunk(chunks[item]) for item in context_indices],
            }
        )
        if len(matches) >= max_matches:
            break

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for match in matches:
        grouped[str(match["matched_chunk"]["doc_id"])].append(match)
    return {
        "brief_id": brief_id,
        "method": "literal_explicit_legal_term_scan",
        "blind_to_retrieval": True,
        "not_gold_labels": True,
        "terms": terms,
        "term_match": mode,
        "source_doc_ids": sorted(allowed_docs_set),
        "neighbor_window": neighbor_window,
        "match_count": len(matches),
        "documents": [
            {"doc_id": doc_id, "matches": grouped[doc_id]} for doc_id in sorted(grouped)
        ],
        "review_instructions": [
            "Read every matched chunk and its adjacent context.",
            "Verify the authoritative source and effective date independently.",
            "Do not treat inclusion in this pack as proof that a chunk is gold.",
        ],
    }


def build_packs(
    briefs: list[Mapping[str, Any]],
    chunks: list[Mapping[str, Any]],
    *,
    neighbor_window: int = 1,
    max_matches: int = 50,
) -> dict[str, Any]:
    ids = [brief.get("brief_id") for brief in briefs]
    if len(ids) != len(set(ids)) or any(not item for item in ids):
        raise ValueError("brief IDs must be present and unique")
    return {
        "method": "literal_explicit_legal_term_scan",
        "blind_to_retrieval": True,
        "packs": [
            build_source_pack(
                brief, chunks, neighbor_window=neighbor_window, max_matches=max_matches
            )
            for brief in briefs
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--briefs", type=Path, required=True)
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path("data/laws/chunks/corpus_v1_chunks.jsonl"),
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--neighbor-window", type=int, default=1)
    parser.add_argument("--max-matches", type=int, default=50)
    args = parser.parse_args()
    packs = build_packs(
        briefs_from(load_yaml(args.briefs)),
        load_chunks(args.corpus),
        neighbor_window=args.neighbor_window,
        max_matches=args.max_matches,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(packs, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
