"""Small zero-dependency BM25 baseline for chunk retrieval."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


BM25_TEXT_MODES = {"text_only", "enriched_text_lite", "enriched_text_full"}


TOKEN_RE = re.compile(r"[\wđĐ]+(?:-[\wđĐ]+)*", re.UNICODE)


def strip_vietnamese_accents(text: str) -> str:
    """Fold Vietnamese accents without adding an external dependency."""
    text = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(text):
        raw = match.group(0).lower()
        folded = strip_vietnamese_accents(raw)
        tokens.append(raw)
        if folded != raw:
            tokens.append(folded)
    return tokens


def _validity_bits(chunk: dict[str, Any]) -> list[str]:
    validity = chunk.get("validity") or {}
    conditional = chunk.get("conditional_validity") or validity.get("conditional_validity") or {}
    bits = [
        chunk.get("effective_date"),
        chunk.get("status_hint"),
        chunk.get("validity_note"),
        validity.get("effective_date"),
        validity.get("status_hint"),
        validity.get("validity_note"),
        "effective_date_verified" if chunk.get("effective_date_verified") else None,
    ]
    for key in ("amends", "amended_by"):
        for rel in validity.get(key) or []:
            if isinstance(rel, dict):
                bits.extend([key, rel.get("doc_id"), rel.get("effective_date"), rel.get("status_hint")])
    if conditional:
        bits.extend(["conditional_validity", conditional.get("condition"), "special_case" if conditional.get("special_case") else None])
        for item in conditional.get("schedule") or []:
            if isinstance(item, dict):
                bits.extend([item.get("applies_to"), item.get("effective_date")])
    return [str(bit) for bit in bits if bit]


def _metadata_bits(chunk: dict[str, Any]) -> list[Any]:
    path = chunk.get("article_path") or {}
    path_bits = [str(v) for v in path.values() if v]
    return [
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        chunk.get("doc_role"),
        " ".join(chunk.get("topics") or []),
        " ".join(chunk.get("heading_chain") or []),
        " ".join(path_bits),
    ]


def searchable_text(chunk: dict[str, Any], *, text_mode: str = "enriched_text_lite") -> str:
    if text_mode not in BM25_TEXT_MODES:
        raise ValueError(f"invalid BM25 text mode: {text_mode}")
    text = str(chunk.get("text") or "")
    if text_mode == "text_only":
        return text
    lite_text = text or str(chunk.get("enriched_text") or "")
    metadata = " ".join(str(v) for v in _metadata_bits(chunk) if v)
    if text_mode == "enriched_text_full":
        return "\n".join([metadata, metadata, str(chunk.get("enriched_text") or lite_text), " ".join(_validity_bits(chunk))])
    # Repeat metadata lightly so short legal/procedural chunks remain findable.
    return "\n".join([metadata, metadata, lite_text])


def build_bm25_index(chunks: list[dict[str, Any]], *, text_mode: str = "enriched_text_lite") -> dict[str, Any]:
    if text_mode not in BM25_TEXT_MODES:
        raise ValueError(f"invalid BM25 text mode: {text_mode}")
    docs = []
    df: dict[str, int] = defaultdict(int)
    term_freqs = []
    lengths = []
    for chunk in chunks:
        tokens = tokenize(searchable_text(chunk, text_mode=text_mode))
        tf = Counter(tokens)
        term_freqs.append(dict(tf))
        lengths.append(len(tokens))
        for term in tf:
            df[term] += 1
        docs.append(
            {
                "chunk_id": chunk["chunk_id"],
                "doc_id": chunk["doc_id"],
                "topics": chunk.get("topics", []),
                "doc_role": chunk.get("doc_role"),
                "length": len(tokens),
            }
        )
    n_docs = len(docs)
    avgdl = sum(lengths) / n_docs if n_docs else 0.0
    idf = {term: math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
    return {"doc_count": n_docs, "avgdl": avgdl, "documents": docs, "idf": idf, "tf": term_freqs, "text_mode": text_mode}


def search(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int = 10,
    doc_id: str | None = None,
    topic: str | None = None,
    doc_role: str | None = None,
) -> list[dict[str, Any]]:
    k1 = 1.5
    b = 0.75
    q_terms = tokenize(query)
    avgdl = float(index.get("avgdl") or 0.0) or 1.0
    idf = index.get("idf", {})
    results = []
    for i, doc in enumerate(index.get("documents", [])):
        if doc_id and doc.get("doc_id") != doc_id:
            continue
        if topic and topic not in (doc.get("topics") or []):
            continue
        if doc_role and doc.get("doc_role") != doc_role:
            continue
        tf = index.get("tf", [])[i]
        dl = float(doc.get("length") or 0.0)
        score = 0.0
        for term in q_terms:
            freq = float(tf.get(term, 0.0))
            if not freq:
                continue
            denom = freq + k1 * (1 - b + b * dl / avgdl)
            score += float(idf.get(term, 0.0)) * (freq * (k1 + 1) / denom)
        if score > 0:
            results.append({"score": score, **doc})
    results.sort(key=lambda r: (-r["score"], r["chunk_id"]))
    return results[:top_k]


def write_bm25(path: Path, index: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
