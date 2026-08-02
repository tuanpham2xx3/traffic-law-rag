"""Evaluation-only RF11 identity adapter for RF15 legacy Gold citations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping


class CitationIdentityError(ValueError):
    """Raised when a citation cannot be proven as an exact/equivalent identity."""


def _text(value: Any) -> str:
    return " ".join(str(value or "").casefold().split())


def _content_hash(chunk: Mapping[str, Any]) -> str:
    return str(chunk.get("content_hash") or "").split("|", 1)[0]


def legal_unit_key(chunk: Mapping[str, Any]) -> str:
    path = chunk.get("article_path") if isinstance(chunk.get("article_path"), Mapping) else {}
    article = re.sub(r"\D+", "", _text(path.get("article")))
    clause = _text(path.get("clause"))
    point = _text(path.get("point"))
    parts = [str(chunk.get("doc_id") or "")]
    if article:
        parts.append(f"dieu_{article}")
    if clause and clause != "none":
        parts.append(f"khoan_{clause}")
    if point and point != "none":
        parts.append(f"diem_{'dd' if point in {'đ', 'dd'} else point}")
    return "::".join(item for item in parts if item)


@dataclass(frozen=True)
class CitationEquivalence:
    legacy_chunk_id: str
    canonical_chunk_id: str
    legal_unit_id: str
    legacy_corpus_fingerprint: str
    canonical_corpus_fingerprint: str
    source_revision: str
    effective_date_interval: str
    legacy_content_hash: str
    canonical_content_hash: str
    legal_review_ref: str

    def as_dict(self) -> dict[str, str]:
        return self.__dict__.copy()


def exact_provider_citation(citation_id: str, *, allowed_chunk_ids: Iterable[str]) -> str:
    citation_id = str(citation_id)
    if citation_id not in {str(item) for item in allowed_chunk_ids}:
        raise CitationIdentityError("provider citation must be an exact admitted canonical chunk_id")
    return citation_id


def build_evaluation_equivalences(
    *, legacy_chunks: Iterable[Mapping[str, Any]], canonical_chunks: Iterable[Mapping[str, Any]],
    legacy_corpus_fingerprint: str, canonical_corpus_fingerprint: str,
    source_revision: str, effective_date_interval: str, legal_review_ref: str,
) -> dict[str, CitationEquivalence]:
    if not all((legacy_corpus_fingerprint, canonical_corpus_fingerprint, source_revision, effective_date_interval, legal_review_ref)):
        raise CitationIdentityError("complete corpus/revision/effective-date/legal-review attestation is required")
    by_unit: dict[str, list[Mapping[str, Any]]] = {}
    for chunk in canonical_chunks:
        if chunk.get("chunk_id") and legal_unit_key(chunk) and _content_hash(chunk):
            by_unit.setdefault(legal_unit_key(chunk), []).append(chunk)
    mappings: dict[str, CitationEquivalence] = {}
    for legacy in legacy_chunks:
        legacy_id = str(legacy.get("chunk_id") or "")
        candidates = by_unit.get(legal_unit_key(legacy), [])
        if not legacy_id or not _content_hash(legacy) or len(candidates) != 1:
            continue
        canonical = candidates[0]
        mappings[legacy_id] = CitationEquivalence(
            legacy_chunk_id=legacy_id,
            canonical_chunk_id=str(canonical["chunk_id"]),
            legal_unit_id=legal_unit_key(legacy),
            legacy_corpus_fingerprint=legacy_corpus_fingerprint,
            canonical_corpus_fingerprint=canonical_corpus_fingerprint,
            source_revision=source_revision,
            effective_date_interval=effective_date_interval,
            legacy_content_hash=_content_hash(legacy),
            canonical_content_hash=_content_hash(canonical),
            legal_review_ref=legal_review_ref,
        )
    return mappings


def resolve_evaluation_citation(citation_id: str, *, equivalences: Mapping[str, CitationEquivalence]) -> CitationEquivalence | None:
    return equivalences.get(str(citation_id))
