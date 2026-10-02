"""Build an isolated review index containing row-level table facts."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from traffic_corpus.chunking.bm25 import build_bm25_index, write_bm25
from traffic_corpus.chunking.schema import doc_role_for, implements_laws_for, topics_for


REPORT_NAME = "table_fact_chunks_report.json"
APPROVED_REVIEW_STATUSES = {"verified", "verified_visual", "verified_manual_source"}
KNOWN_TABLE_TYPES = {
    "code_directory",
    "form_catalog",
    "form_legend",
    "form_schema",
    "generic_table",
    "inspection_checklist_form",
    "organization_directory",
}
PRODUCTION_CHUNK_DIR = Path("data/laws/chunks").resolve()
FORM_GLYPH_REPLACEMENTS = {
    "\uf06f": "[ ]",  # Wingdings empty checkbox
    "\uf0a8": "[ ]",  # private-use checkbox variant
    "\uf0a3": "[ ]",  # private-use checkbox variant
    "\uf0a0": "[ ]",  # private-use checkbox variant
}


def normalize_form_symbols(value: Any) -> Any:
    """Make OCR/font checkbox glyphs readable without changing source values."""

    if not isinstance(value, str):
        return value
    normalized = value
    for glyph, replacement in FORM_GLYPH_REPLACEMENTS.items():
        normalized = normalized.replace(glyph, replacement)
    return re.sub(r"\[ \](?=\S)", "[ ] ", normalized)


def _page_span(fact: dict[str, Any]) -> tuple[Any, Any]:
    page_start = fact.get("page_start")
    page_end = fact.get("page_end")
    pages = [page for page in (fact.get("pages") or []) if page is not None]
    if page_start is None and pages:
        page_start = min(pages)
    if page_end is None and pages:
        page_end = max(pages)
    return page_start, page_end


def _content_hash(fact: dict[str, Any], *, page_start: Any, page_end: Any) -> str:
    """Hash fact content and source identity using a canonical serialization."""

    payload = {
        "doc_id": fact.get("doc_id"),
        "fact_id": fact.get("fact_id"),
        "table_id": fact.get("table_id"),
        "row_key": fact.get("row_key"),
        "table_type": fact.get("table_type"),
        "page_start": page_start,
        "page_end": page_end,
        "fact_text": fact.get("fact_text"),
        "embedding_text": fact.get("embedding_text"),
        "source_cells": fact.get("source_cells"),
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _enriched_text(fact: dict[str, Any], *, page_start: Any, page_end: Any) -> str:
    doc_id = str(fact.get("doc_id") or "")
    caption = str(fact.get("caption") or fact.get("table_id") or "")
    if page_start is None:
        page_text = ""
    elif page_end is None or page_end == page_start:
        page_text = f"PDF page {page_start}"
    else:
        page_text = f"PDF pages {page_start}-{page_end}"
    context = " | ".join(value for value in (doc_id, caption, page_text) if value)
    embedding_text = str(fact.get("embedding_text") or fact.get("fact_text") or "").strip()
    return "\n".join(value for value in (context, embedding_text) if value)


def fact_to_chunk(fact: dict[str, Any]) -> dict[str, Any]:
    """Convert one table-fact sidecar row into a corpus-compatible chunk row."""

    fact_id = str(fact.get("fact_id") or "").strip()
    normalized_fact_id = normalize_form_symbols(fact_id)
    doc_id = str(fact.get("doc_id") or "").strip()
    if not fact_id:
        raise ValueError("table fact is missing fact_id")
    if not doc_id:
        raise ValueError(f"table fact {fact_id!r} is missing doc_id")

    page_start, page_end = _page_span(fact)
    text = normalize_form_symbols(str(fact.get("fact_text") or ""))
    row = dict(fact)
    table_type = str(fact.get("table_type") or "")
    if table_type not in KNOWN_TABLE_TYPES:
        raise ValueError(f"table fact {fact_id!r} has unknown table_type: {table_type or '<missing>'}")
    normalized_embedding = normalize_form_symbols(
        str(fact.get("embedding_text") or fact.get("fact_text") or "")
    ).strip()
    row["source_cells"] = {
        normalize_form_symbols(str(key)): normalize_form_symbols(value)
        for key, value in (fact.get("source_cells") or {}).items()
    }
    row.update(
        {
            "fact_id": normalized_fact_id,
            "table_id": normalize_form_symbols(str(fact.get("table_id") or "")),
            "caption": normalize_form_symbols(fact.get("caption")),
            "row_key": normalize_form_symbols(fact.get("row_key")),
            "subject": normalize_form_symbols(fact.get("subject")),
            "chunk_id": f"table::{normalized_fact_id}",
            "doc_id": doc_id,
            "level": "table_fact",
            "fact_kind": "form_schema" if table_type == "form_schema" else "row_fact",
            "text": text,
            "embedding_text": normalized_embedding,
            "enriched_text": _enriched_text(
                {**fact, "embedding_text": normalized_embedding}, page_start=page_start, page_end=page_end
            ),
            "content_hash": _content_hash(
                {**fact, "fact_text": text, "embedding_text": normalized_embedding, "source_cells": row["source_cells"]},
                page_start=page_start,
                page_end=page_end,
            ),
            "page_start": page_start,
            "page_end": page_end,
        }
    )
    row.setdefault("official_symbol", None)
    row.setdefault("title", None)
    row.setdefault("source_md", None)
    row.setdefault("article_path", {})
    row.setdefault("heading_chain", [])
    row.setdefault("topics", topics_for(doc_id))
    row.setdefault("implements_laws", implements_laws_for(doc_id))
    row.setdefault("doc_role", doc_role_for(doc_id))
    return row


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: expected a JSON object")
            rows.append(value)
    return rows


def _duplicate_chunk_ids(rows: list[dict[str, Any]]) -> list[str]:
    chunk_ids = [str(row.get("chunk_id") or "").strip() for row in rows]
    if any(not chunk_id for chunk_id in chunk_ids):
        raise ValueError("all corpus rows must have a non-empty chunk_id")
    counts = Counter(chunk_ids)
    return sorted(chunk_id for chunk_id, count in counts.items() if count > 1)


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def build_review_index(*, base_chunks: Path, facts_path: Path, out_dir: Path) -> dict[str, Any]:
    """Append table facts to a copied base corpus and build review-only artifacts."""

    base_chunks = Path(base_chunks)
    facts_path = Path(facts_path)
    out_dir = Path(out_dir)
    chunks_path = out_dir / "corpus_v1_chunks.jsonl"
    bm25_path = out_dir / "corpus_v1_bm25.json"
    report_path = out_dir / REPORT_NAME

    try:
        out_dir.resolve().relative_to(PRODUCTION_CHUNK_DIR)
    except ValueError:
        pass
    else:
        raise ValueError(f"review outputs must stay outside production chunk directory: {PRODUCTION_CHUNK_DIR}")

    input_paths = {base_chunks.resolve(), facts_path.resolve()}
    output_paths = {chunks_path.resolve(), bm25_path.resolve(), report_path.resolve()}
    collisions = input_paths & output_paths
    if collisions:
        raise ValueError(f"review outputs must not overwrite inputs: {sorted(map(str, collisions))}")

    base_rows = _load_jsonl(base_chunks)
    fact_rows = _load_jsonl(facts_path)
    rejected = [
        str(fact.get("fact_id") or "<missing>")
        for fact in fact_rows
        if str(fact.get("review_status") or "") not in APPROVED_REVIEW_STATUSES
    ]
    if rejected:
        raise ValueError(
            "table facts must have an approved review_status "
            f"({', '.join(sorted(APPROVED_REVIEW_STATUSES))}); rejected: {', '.join(rejected[:10])}"
        )
    table_fact_rows = [fact_to_chunk(fact) for fact in fact_rows]
    combined_rows = [dict(row) for row in base_rows] + table_fact_rows
    duplicates = _duplicate_chunk_ids(combined_rows)
    if duplicates:
        raise ValueError(f"duplicate chunk IDs: {', '.join(duplicates)}")

    bm25 = build_bm25_index(combined_rows)
    report: dict[str, Any] = {
        "schema_version": "table-fact-review-index-v1",
        "base_chunks": len(base_rows),
        "table_fact_chunks": len(table_fact_rows),
        "total_chunks": len(combined_rows),
        "base_chunks_path": str(base_chunks),
        "facts_path": str(facts_path),
        "chunks_path": str(chunks_path),
        "bm25_path": str(bm25_path),
        "production_data_modified": False,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(chunks_path, combined_rows)
    write_bm25(bm25_path, bm25)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report
