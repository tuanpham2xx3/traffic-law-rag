"""Build deterministic RF11 legal evidence packs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from .location_resolver import classify_intent, resolve_locations
from .schema import EvidencePack, EvidenceWarning
from .store import DEFAULT_CORPUS, DEFAULT_INDEX_DIR, load_corpus_by_chunk_id, load_legal_indexes
from .subtree_fetcher import chunk_ids_for_units, expand_legal_units


def _fingerprint(value: Mapping[str, Any]) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


def _pack_context(allowed_chunk_ids: list[str], corpus_by_id: Mapping[str, Mapping[str, Any]], *, max_context: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for chunk_id in allowed_chunk_ids[:max_context]:
        chunk = corpus_by_id.get(chunk_id) or {}
        rows.append(
            {
                "chunk_id": chunk_id,
                "doc_id": chunk.get("doc_id"),
                "legal_path": chunk.get("article_path"),
                "heading_chain": chunk.get("heading_chain") or [],
                "level": chunk.get("level"),
                "text": chunk.get("text") or chunk.get("enriched_text") or "",
                "validity": chunk.get("validity"),
                "effective_date": chunk.get("effective_date") or (chunk.get("validity") or {}).get("effective_date")
                if isinstance(chunk.get("validity"), dict)
                else chunk.get("effective_date"),
            }
        )
    return rows


def build_evidence_pack(
    *,
    query: str,
    retrieved_chunk_ids: list[str],
    legal_indexes: Mapping[str, Any] | None = None,
    corpus_by_id: Mapping[str, Mapping[str, Any]] | None = None,
    max_units: int = 80,
    max_context: int = 24,
) -> EvidencePack:
    legal_indexes = legal_indexes or load_legal_indexes(DEFAULT_INDEX_DIR)
    corpus_by_id = corpus_by_id or load_corpus_by_chunk_id(DEFAULT_CORPUS)
    warnings: list[EvidenceWarning] = []
    intent = classify_intent(query)
    retrieved_chunk_ids = list(dict.fromkeys(map(str, retrieved_chunk_ids)))
    resolved = resolve_locations(
        query=query,
        retrieved_chunk_ids=retrieved_chunk_ids,
        unit_index=legal_indexes["unit_index"],
        location_index=legal_indexes["location_index"],
        warnings=warnings,
    )
    primary = [item.legal_unit_id for item in resolved]
    expanded, required = expand_legal_units(
        primary_legal_units=primary,
        intent=intent,
        parent_child_index=legal_indexes["parent_child_index"],
        warnings=warnings,
        max_units=max_units,
    )
    legal_chunk_ids = chunk_ids_for_units(expanded, legal_indexes["location_index"])
    allowed_chunk_ids = list(dict.fromkeys([*legal_chunk_ids, *retrieved_chunk_ids]))
    missing = [chunk_id for chunk_id in allowed_chunk_ids if chunk_id not in corpus_by_id]
    if missing:
        warnings.append(
            EvidenceWarning(
                code="allowed_chunk_missing_from_corpus",
                message="Some allowed chunk ids were not found in the corpus lookup.",
                detail={"chunk_ids": missing[:20], "count": len(missing)},
            )
        )
    pack_context = _pack_context(allowed_chunk_ids, corpus_by_id, max_context=max_context)
    base = {
        "query": query,
        "intent": intent,
        "primary_legal_units": primary,
        "expanded_legal_units": expanded,
        "required_legal_units": required,
        "allowed_chunk_ids": allowed_chunk_ids,
    }
    fingerprint = _fingerprint(base)
    return EvidencePack(
        pack_id=f"rf11-pack-{fingerprint}",
        query=query,
        intent=intent,
        primary_legal_units=primary,
        expanded_legal_units=expanded,
        required_legal_units=required,
        allowed_chunk_ids=allowed_chunk_ids,
        pack_context=pack_context,
        warnings=warnings,
        pack_fingerprint=fingerprint,
    )

