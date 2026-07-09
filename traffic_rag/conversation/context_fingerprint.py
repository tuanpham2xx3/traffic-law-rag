"""Privacy-safe context fingerprints for RF12 cache identity."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _sorted_strings(values: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    return sorted(str(item) for item in (values or []) if str(item or ""))


def build_context_fingerprint(
    *,
    conversation_id: str,
    resolved_legal_units: list[str] | tuple[str, ...] | set[str] | None = None,
    seed_chunk_ids: list[str] | tuple[str, ...] | set[str] | None = None,
    pending_clarification: dict[str, Any] | None = None,
    memory_identity: dict[str, Any] | None = None,
) -> str:
    material = {
        "conversation_id_sha256": sha256_text(conversation_id),
        "resolved_legal_units": _sorted_strings(resolved_legal_units),
        "seed_chunk_ids": _sorted_strings(seed_chunk_ids),
        "pending_clarification": pending_clarification or {},
        "memory_identity": memory_identity or {},
    }
    return sha256_text(canonical_json(material))


def build_context_fingerprint_from_messages(context: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> str:
    seed_chunk_ids: set[str] = set()
    resolved_legal_units: set[str] = set()
    memory_identity: dict[str, Any] = {}
    conversation_markers = []
    for item in context or []:
        if not isinstance(item, dict):
            continue
        sequence_number = item.get("sequence_number")
        role = str(item.get("role") or "")
        source_verdict = str(item.get("source_verdict") or "")
        if role == "memory":
            memory_identity = {
                key: item.get(key)
                for key in ("message_id", "memory_version", "covered_until_sequence", "source_verdict")
                if item.get(key) not in (None, "", [], {})
            }
        citations = item.get("citation_ids") or []
        if isinstance(citations, (list, tuple)):
            for citation in citations:
                chunk_id = str(citation or "")
                if not chunk_id:
                    continue
                seed_chunk_ids.add(chunk_id)
                parts = [part for part in chunk_id.split("::") if part]
                if len(parts) > 1 and parts[-1].isdigit():
                    parts = parts[:-1]
                resolved_legal_units.add("::".join(parts))
        conversation_markers.append(
            {
                "role": role,
                "sequence_number": sequence_number,
                "source_verdict": source_verdict,
                "message_id_sha256": sha256_text(str(item.get("message_id") or "")),
            }
        )
    return build_context_fingerprint(
        conversation_id=sha256_text(canonical_json(conversation_markers)),
        resolved_legal_units=resolved_legal_units,
        seed_chunk_ids=seed_chunk_ids,
        memory_identity=memory_identity,
    )
