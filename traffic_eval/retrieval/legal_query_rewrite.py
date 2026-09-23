"""Guarded query rewriting for retrieval experiments.

The model output is treated as untrusted input: a rewrite may improve lexical
recall, but it cannot introduce legal numbers or silently replace the original
query branch.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Iterable

from traffic_rag.runtime.pre_langgraph_retriever import search_document_locked


_NUMBER_RE = re.compile(r"(?<!\w)\d+(?:[./-]\d+)*(?!\w)", re.UNICODE)


@dataclass(frozen=True)
class LegalQueryRewrite:
    source_query_sha256: str
    rewritten_query: str
    equivalent_terms: tuple[str, ...] = ()
    status: str = "ok"

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "LegalQueryRewrite":
        return cls(
            source_query_sha256=str(value.get("source_query_sha256") or ""),
            rewritten_query=str(value.get("rewritten_query") or "").strip(),
            equivalent_terms=tuple(str(term).strip() for term in value.get("equivalent_terms") or () if str(term).strip()),
            status=str(value.get("status") or "ok"),
        )


@dataclass(frozen=True)
class RewriteValidation:
    accepted: bool
    reasons: tuple[str, ...]


def query_sha256(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


def _numbers(values: Iterable[str]) -> set[str]:
    return {token for value in values for token in _NUMBER_RE.findall(value)}


def validate_rewrite(query: str, record: LegalQueryRewrite) -> RewriteValidation:
    reasons: list[str] = []
    if record.status != "ok":
        reasons.append("rewrite_status_not_ok")
    if record.source_query_sha256 != query_sha256(query):
        reasons.append("source_query_hash_mismatch")
    if not record.rewritten_query:
        reasons.append("empty_rewritten_query")
    if len(record.equivalent_terms) > 8:
        reasons.append("too_many_equivalent_terms")
    original_numbers = _numbers((query,))
    rewritten_numbers = _numbers((record.rewritten_query, *record.equivalent_terms))
    if rewritten_numbers - original_numbers:
        reasons.append("invented_number_tokens")
    return RewriteValidation(accepted=not reasons, reasons=tuple(reasons))


def reciprocal_rank_fuse(
    original: list[dict[str, Any]],
    rewritten: list[dict[str, Any]],
    *,
    top_k: int,
    rank_constant: int = 60,
) -> list[dict[str, Any]]:
    """Fuse ranks while retaining the exact-query rank-one result as anchor."""

    by_id: dict[str, dict[str, Any]] = {}
    scores: dict[str, float] = {}
    for weight, rows in ((1.25, original), (1.0, rewritten)):
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["chunk_id"])
            by_id.setdefault(chunk_id, dict(row))
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (rank_constant + rank)
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
    if original:
        anchor = str(original[0]["chunk_id"])
        ordered = [anchor, *(chunk_id for chunk_id in ordered if chunk_id != anchor)]
    result: list[dict[str, Any]] = []
    for chunk_id in ordered[:top_k]:
        row = dict(by_id[chunk_id])
        row["score"] = scores[chunk_id]
        row["retriever"] = "guarded_query_rewrite_rrf"
        result.append(row)
    return result


def search_with_optional_rewrite(
    index: dict[str, Any],
    query: str,
    record: LegalQueryRewrite | None,
    *,
    top_k: int,
    query_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    original, original_trace = search_document_locked(index, query, top_k=top_k, query_date=query_date)
    trace: dict[str, Any] = {
        "router": "guarded_query_rewrite",
        "rewrite_applied": False,
        "original": original_trace,
    }
    if record is None:
        trace["rewrite_rejection_reasons"] = ["rewrite_missing"]
        return original, trace
    validation = validate_rewrite(query, record)
    if not validation.accepted:
        trace["rewrite_rejection_reasons"] = list(validation.reasons)
        return original, trace
    expanded = " ".join((record.rewritten_query, *record.equivalent_terms)).strip()
    rewritten, rewritten_trace = search_document_locked(index, expanded, top_k=top_k, query_date=query_date)
    trace.update({"rewrite_applied": True, "rewritten": rewritten_trace})
    return reciprocal_rank_fuse(original, rewritten, top_k=top_k), trace
