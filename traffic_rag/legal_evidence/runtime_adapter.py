"""Runtime-facing RF11 guard adapter.

The adapter is intentionally side-effect free: callers pass query, retrieval ids,
answer, and citations; the adapter returns the guarded decision and metadata.
"""

from __future__ import annotations

from typing import Any, Mapping

from .citation_auditor import audit_citations
from .evidence_pack_builder import build_evidence_pack
from .repair_policy import choose_repair_action


def rf11_cache_fingerprint(base_cache_key: str, pack_fingerprint: str | None) -> str:
    return f"{base_cache_key}:rf11:{pack_fingerprint or 'none'}"


def guard_answer(
    *,
    enabled: bool,
    query: str,
    retrieved_chunk_ids: list[str],
    answer: str,
    citations: list[str],
    attempts: int = 0,
    legal_indexes: Mapping[str, Any] | None = None,
    corpus_by_id: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    if not enabled:
        return {
            "enabled": False,
            "passed": True,
            "answer": answer,
            "citations": citations,
            "repair_action": "none",
            "evidence_pack": None,
            "audit": None,
        }
    pack = build_evidence_pack(
        query=query,
        retrieved_chunk_ids=retrieved_chunk_ids,
        legal_indexes=legal_indexes,
        corpus_by_id=corpus_by_id,
    )
    audit = audit_citations(answer=answer, citations=citations, evidence_pack=pack.as_dict())
    action = choose_repair_action(audit.as_dict(), attempts=attempts)
    return {
        "enabled": True,
        "passed": audit.passed,
        "answer": answer if audit.passed else "",
        "citations": citations if audit.passed else [],
        "repair_action": action,
        "evidence_pack": pack.as_dict(),
        "audit": audit.as_dict(),
        "pack_fingerprint": pack.pack_fingerprint,
    }

