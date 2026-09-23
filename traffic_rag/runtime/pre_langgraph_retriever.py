"""Conservative retrieval primitives evaluated before LangGraph orchestration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import parse_legal_location, search, strip_vietnamese_accents


_COMPLETION_CUES = (
    "bao gom", "gom nhung", "gom day du", "nhung hinh thuc", "dong thoi",
    "cac can cu", "cac loai", "nhung loai", "truong hop nao", "co quan nao",
)


@dataclass(frozen=True)
class LegalScope:
    doc_id: str | None
    location_filters: dict[str, str]
    confidence: str
    ambiguous: bool
    reason: str


def _document_family_exists(index: dict[str, Any], doc_id: str) -> bool:
    return any(
        str(row.get("doc_id") or "") == doc_id
        or str(row.get("doc_id") or "").startswith(f"{doc_id}-")
        for row in index.get("documents", [])
    )


def resolve_legal_scope(query: str, index: dict[str, Any]) -> LegalScope:
    """Resolve only explicit, corpus-backed legal scope from a user query."""

    parsed = parse_legal_location(query)
    location = parsed.get("parsed_location") or {}
    candidate_doc_id = str(location.get("doc_id") or "") or None
    doc_id = (
        candidate_doc_id
        if candidate_doc_id and _document_family_exists(index, candidate_doc_id)
        else None
    )
    ambiguous = bool(parsed.get("ambiguous"))
    location_filters: dict[str, str] = {}
    # In validity/repeal/transition questions, an article mentioned in the
    # question is commonly the *subject* of an effective-date provision stored
    # elsewhere. Lock the governing document, never that referenced article.
    if doc_id and parsed.get("lockable") and not ambiguous and not parsed.get("validity_query"):
        for key in ("article", "clause", "point"):
            value = location.get(key)
            if value is not None:
                location_filters[key] = str(value)
    return LegalScope(
        doc_id=doc_id,
        location_filters=location_filters,
        confidence="explicit" if doc_id else "none",
        ambiguous=ambiguous,
        reason=str(parsed.get("reason") or "no_legal_scope"),
    )


def search_document_locked(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int,
    query_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Search strict location, relax to document, then fail open to full corpus."""

    scope = resolve_legal_scope(query, index)
    trace = {**asdict(scope), "applied": False, "fallback": None}
    filters: dict[str, Any] = {
        "router": "bm25_text_normalized_location_locked",
        "query_strategy": "normalized_rerank",
        "scope_lock": trace,
    }
    if scope.doc_id and scope.location_filters:
        rows = search(
            index,
            query,
            top_k=top_k,
            doc_id=scope.doc_id,
            query_strategy="normalized_rerank",
            query_date=query_date,
            **scope.location_filters,
        )
        if rows:
            trace["applied"] = True
            return rows, filters
        trace["fallback"] = "document_scope"
    if scope.doc_id:
        rows = search(
            index,
            query,
            top_k=top_k,
            doc_id=scope.doc_id,
            query_strategy="normalized_rerank",
            query_date=query_date,
        )
        if rows:
            trace["applied"] = True
            return rows, filters
        trace["fallback"] = "full_corpus"
    rows = search(
        index,
        query,
        top_k=top_k,
        query_strategy="normalized_rerank",
        query_date=query_date,
    )
    return rows, filters


def complete_structural_evidence(
    index: dict[str, Any],
    query: str,
    rows: list[dict[str, Any]],
    *,
    top_k: int,
    reserve_slots: int = 2,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Append bounded direct siblings for explicitly exhaustive questions."""

    folded = strip_vietnamese_accents(query).lower()
    trace: dict[str, Any] = {"applied": False, "added_chunk_ids": []}
    if not any(cue in folded for cue in _COMPLETION_CUES) or not rows or reserve_slots <= 0:
        return rows[:top_k], trace
    documents = list(index.get("documents") or [])
    positions = {str(doc.get("chunk_id")): idx for idx, doc in enumerate(documents)}
    selected_ids = {str(row.get("chunk_id")) for row in rows}
    candidates: list[tuple[int, int, dict[str, Any]]] = []
    for seed_rank, row in enumerate(rows[:5]):
        seed_id = str(row.get("chunk_id"))
        seed_pos = positions.get(seed_id)
        if seed_pos is None:
            continue
        seed = documents[seed_pos]
        parent_keys = ("doc_id", "article", "clause") if seed.get("point") else ("doc_id", "article")
        if not seed.get("article"):
            continue
        for idx, candidate in enumerate(documents):
            candidate_id = str(candidate.get("chunk_id"))
            if candidate_id in selected_ids or not all(candidate.get(key) == seed.get(key) for key in parent_keys):
                continue
            # Direct siblings only: points beside points, clauses beside clauses.
            if bool(candidate.get("point")) != bool(seed.get("point")):
                continue
            candidates.append((seed_rank, abs(idx - seed_pos), candidate))
    candidates.sort(key=lambda value: (value[0], value[1], str(value[2].get("chunk_id"))))
    additions: list[dict[str, Any]] = []
    seen = set(selected_ids)
    for _rank, _distance, candidate in candidates:
        chunk_id = str(candidate["chunk_id"])
        if chunk_id in seen:
            continue
        seen.add(chunk_id)
        additions.append({**candidate, "score": 0.0, "retriever": "structural_sibling"})
        if len(additions) >= min(reserve_slots, top_k):
            break
    if not additions:
        return rows[:top_k], trace
    keep = max(0, top_k - len(additions))
    expanded = [*rows[:keep], *additions]
    trace.update({"applied": True, "added_chunk_ids": [row["chunk_id"] for row in additions]})
    return expanded, trace
