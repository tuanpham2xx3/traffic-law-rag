"""Lightweight graph and validity expansion helpers for Phase 5 retrieval."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents, tokenize


ARTICLE_RE = re.compile(r"(?:điều|dieu)\s+(\d+)", re.IGNORECASE)
CLAUSE_ARTICLE_RE = re.compile(r"(?:khoản|khoan)\s+(\d+)\s+(?:điều|dieu)\s+(\d+)", re.IGNORECASE)
POINT_CLAUSE_ARTICLE_RE = re.compile(
    r"(?:điểm|diem)\s+([a-zA-ZđĐ]+)\s+(?:khoản|khoan)\s+(\d+)\s+(?:điều|dieu)\s+(\d+)",
    re.IGNORECASE,
)

VALIDITY_HINTS = [
    "hieu luc",
    "thi hanh",
    "chuyen tiep",
    "bai bo",
    "thay the",
    "het han",
    "thu hoi",
    "con hieu luc",
    "ap dung",
]

REGISTRATION_CONDITION_HINTS = [
    "nguon goc",
    "quyen so huu",
    "nghia vu tai chinh",
    "cap moi chung nhan dang ky",
]


@dataclass(frozen=True)
class ChunkRef:
    doc_id: str
    article: str | None = None
    clause: str | None = None
    point: str | None = None


def normalize(value: str) -> str:
    return strip_vietnamese_accents(value)


def article_number(value: Any) -> str | None:
    text = normalize(str(value or ""))
    match = re.search(r"\b(?:dieu)\s*(\d+)\b", text)
    return match.group(1) if match else None


def normalize_point(value: Any) -> str | None:
    raw = str(value or "").strip()
    if raw in {"đ", "Đ"}:
        return "dd"
    text = normalize(str(value or "")).strip()
    if not text:
        return None
    if text == "d":
        return "d"
    return text.replace(" ", "_")


def chunk_ref(chunk: dict[str, Any]) -> ChunkRef:
    path = chunk.get("article_path") or {}
    return ChunkRef(
        doc_id=str(chunk.get("doc_id") or ""),
        article=article_number(path.get("article")),
        clause=str(path.get("clause")) if path.get("clause") else None,
        point=normalize_point(path.get("point")),
    )


def doc_article_key(chunk: dict[str, Any]) -> tuple[str, str] | None:
    ref = chunk_ref(chunk)
    if not ref.doc_id or not ref.article:
        return None
    return (ref.doc_id, ref.article)


def doc_clause_key(chunk: dict[str, Any]) -> tuple[str, str, str] | None:
    ref = chunk_ref(chunk)
    if not ref.doc_id or not ref.article or not ref.clause:
        return None
    return (ref.doc_id, ref.article, ref.clause)


def chunk_text(chunk: dict[str, Any]) -> str:
    parts = [
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        " ".join(chunk.get("heading_chain") or []),
        chunk.get("enriched_text") or chunk.get("text") or "",
    ]
    validity = chunk.get("validity") or {}
    if validity:
        parts.append(" ".join(str(value) for value in validity.values()))
    return "\n".join(str(part) for part in parts if part)


def extract_article_refs(text: str) -> set[str]:
    folded = normalize(text)
    refs = {match.group(1) for match in ARTICLE_RE.finditer(folded)}
    refs.update(match.group(2) for match in CLAUSE_ARTICLE_RE.finditer(folded))
    refs.update(match.group(3) for match in POINT_CLAUSE_ARTICLE_RE.finditer(folded))
    return refs


class GraphValidityIndex:
    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        self.chunks = chunks
        self.by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
        self.by_doc_article: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.by_doc_clause: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        self.validity_chunk_ids: list[str] = []
        self.folded_text_by_id: dict[str, str] = {}
        for chunk in chunks:
            chunk_id = str(chunk["chunk_id"])
            folded = normalize(chunk_text(chunk))
            self.folded_text_by_id[chunk_id] = folded
            article_key = doc_article_key(chunk)
            if article_key:
                self.by_doc_article[article_key].append(chunk_id)
            clause_key = doc_clause_key(chunk)
            if clause_key:
                self.by_doc_clause[clause_key].append(chunk_id)
            if self.is_validity_chunk(chunk, folded):
                self.validity_chunk_ids.append(chunk_id)

    def is_validity_chunk(self, chunk: dict[str, Any], folded: str | None = None) -> bool:
        folded = folded if folded is not None else normalize(chunk_text(chunk))
        if chunk.get("validity"):
            return True
        return any(hint in folded for hint in VALIDITY_HINTS)

    def same_article_neighbors(self, chunk_id: str, *, limit: int = 12) -> list[str]:
        chunk = self.by_id.get(chunk_id)
        if not chunk:
            return []
        key = doc_article_key(chunk)
        if not key:
            return []
        return [candidate for candidate in self.by_doc_article.get(key, []) if candidate != chunk_id][:limit]

    def validity_expansion(self, query: str, seed_doc_ids: Iterable[str], *, limit: int = 20) -> list[str]:
        folded_query = normalize(query)
        if not any(hint in folded_query for hint in VALIDITY_HINTS):
            return []
        seed_docs = set(map(str, seed_doc_ids))
        rows = []
        for chunk_id in self.validity_chunk_ids:
            chunk = self.by_id[chunk_id]
            if seed_docs and chunk.get("doc_id") not in seed_docs:
                continue
            rows.append(chunk_id)
        return rows[:limit]

    def query_article_expansion(self, query: str, seed_doc_ids: Iterable[str], *, limit: int = 20) -> list[str]:
        refs = extract_article_refs(query)
        if not refs:
            return []
        seed_docs = set(map(str, seed_doc_ids))
        rows: list[str] = []
        for doc_id in seed_docs:
            for article in refs:
                rows.extend(self.by_doc_article.get((doc_id, article), []))
        return rows[:limit]

    def keyword_expansion(self, query: str, *, limit: int = 20) -> list[str]:
        folded_query = normalize(query)
        query_tokens = set(tokenize(query))
        hints: list[str] = []
        if any(hint in folded_query for hint in REGISTRATION_CONDITION_HINTS):
            hints.extend(REGISTRATION_CONDITION_HINTS)
        if "co quan" in folded_query and "kiem tra" in folded_query and ("phuc hoi diem" in folded_query or "gplx" in folded_query):
            hints.extend(["co quan co tham quyen", "kiem tra kien thuc", "phuc hoi diem"])
        if not hints:
            return []

        selected: list[str] = []
        seen: set[str] = set()
        for hint in hints:
            scored = []
            for chunk_id, folded in self.folded_text_by_id.items():
                if hint not in folded:
                    continue
                chunk_tokens = set(tokenize(self.folded_text_by_id[chunk_id]))
                overlap = len(query_tokens & chunk_tokens)
                primary_law_boost = 1 if str(self.by_id[chunk_id].get("doc_role") or "") == "primary_law" else 0
                scored.append((primary_law_boost, overlap, chunk_id))
            scored.sort(key=lambda row: (-row[0], -row[1], row[2]))
            for _boost, _overlap, chunk_id in scored[:4]:
                if chunk_id not in seen:
                    selected.append(chunk_id)
                    seen.add(chunk_id)
                if len(selected) >= limit:
                    return selected
        return selected

    def related_chunks(self, chunk_id: str) -> list[str]:
        chunk = self.by_id.get(chunk_id) or {}
        validity = chunk.get("validity") or {}
        rows = list(map(str, chunk.get("related_chunk_ids") or validity.get("related_chunk_ids") or []))
        return [row for row in rows if row in self.by_id]


def merge_ranked_rows(
    *,
    base_rows: list[dict[str, Any]],
    expansion_ids: Iterable[tuple[str, str]],
    graph: GraphValidityIndex,
    query: str,
    top_k: int,
) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for rank, row in enumerate(base_rows, start=1):
        chunk_id = str(row["chunk_id"])
        rows[chunk_id] = {
            **row,
            "score": 0.0,
            "bm25_score": float(row.get("score") or 0.0),
            "phase5_sources": ["bm25"],
            "phase5_rank": rank,
        }
    for chunk_id, reason in expansion_ids:
        if chunk_id not in graph.by_id:
            continue
        row = rows.setdefault(
            chunk_id,
            {
                "chunk_id": chunk_id,
                "doc_id": graph.by_id[chunk_id].get("doc_id"),
                "topics": graph.by_id[chunk_id].get("topics") or [],
                "doc_role": graph.by_id[chunk_id].get("doc_role"),
                "score": 0.0,
                "phase5_sources": [],
                "phase5_rank": 9999,
            },
        )
        if reason not in row["phase5_sources"]:
            row["phase5_sources"].append(reason)
        row["score"] = max(float(row.get("score") or 0.0), expansion_score(reason))

    scored = []
    for row in rows.values():
        chunk = graph.by_id[str(row["chunk_id"])]
        score = phase5_score(query, chunk, row)
        scored.append({**row, "score": score})
    scored.sort(key=lambda row: (-float(row["score"]), int(row.get("phase5_rank") or 9999), str(row["chunk_id"])))
    return scored[:top_k]


def expansion_score(reason: str) -> float:
    return {
        "keyword": 8.0,
        "validity": 7.0,
        "query_article": 6.0,
        "related": 5.0,
        "same_article": 4.0,
    }.get(reason, 1.0)


def phase5_score(query: str, chunk: dict[str, Any], row: dict[str, Any]) -> float:
    folded_query = normalize(query)
    folded_text = normalize(chunk_text(chunk))
    query_tokens = set(tokenize(query))
    text_tokens = set(tokenize(chunk_text(chunk)))
    overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
    source_score = float(row.get("score") or 0.0)
    rank_score = 5.0 / (float(row.get("phase5_rank") or 9999) + 5.0)
    score = source_score + (2.5 * overlap) + rank_score
    if row.get("phase5_sources") and any(src != "bm25" for src in row["phase5_sources"]):
        score += 0.5
    if any(hint in folded_query for hint in VALIDITY_HINTS) and ("hieu luc" in folded_text or chunk.get("validity")):
        score += 2.0
    if any(hint in folded_query for hint in REGISTRATION_CONDITION_HINTS) and any(hint in folded_text for hint in REGISTRATION_CONDITION_HINTS):
        score += 2.0
    return score
