"""Adapter around existing chat-history rows.

This module does not create storage. It normalizes rows already loaded through
the existing backend history/cipher path into RF12 in-process state.
"""

from __future__ import annotations

import re
from typing import Any

from .schema import ConversationState, ConversationTurn, LegalContextSeed, sha256_text


LEGAL_CHUNK_RE = re.compile(r"::(?:dieu|khoan|diem)_", re.IGNORECASE)


def _int_or_none(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def legal_unit_id_from_chunk_id(chunk_id: str) -> str:
    parts = [part for part in str(chunk_id or "").split("::") if part]
    if len(parts) > 1 and parts[-1].isdigit():
        parts = parts[:-1]
    return "::".join(parts)


def _citation_ids(row: dict[str, Any]) -> tuple[str, ...]:
    value = row.get("citation_ids") or []
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(str(item) for item in value if str(item or ""))


def _is_legal_seed_turn(turn: ConversationTurn) -> bool:
    if turn.role != "assistant":
        return False
    if turn.source_verdict not in {"passed", "verified"}:
        return False
    return any(LEGAL_CHUNK_RE.search(chunk_id) for chunk_id in turn.citation_ids)


def build_conversation_state(
    *,
    user_id: str,
    conversation_id: str,
    rows: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    pending_clarification: dict[str, Any] | None = None,
    memory_identity: dict[str, Any] | None = None,
) -> ConversationState:
    turns = []
    for row in rows:
        role = str(row.get("role") or "")
        if role not in {"user", "assistant", "memory"}:
            continue
        turns.append(
            ConversationTurn(
                role=role,
                content=str(row.get("content") or ""),
                sequence_number=_int_or_none(row.get("sequence_number")),
                message_id=str(row.get("message_id") or "") or None,
                source_verdict=str(row.get("source_verdict") or "") or None,
                status=str(row.get("status") or "") or None,
                citation_ids=_citation_ids(row),
            )
        )
    turns.sort(key=lambda item: (item.sequence_number is None, item.sequence_number or 0, item.message_id or ""))
    last_seed = None
    for turn in turns:
        if not _is_legal_seed_turn(turn):
            continue
        seed_chunk_ids = tuple(dict.fromkeys(turn.citation_ids))
        legal_unit_ids = tuple(dict.fromkeys(legal_unit_id_from_chunk_id(item) for item in seed_chunk_ids))
        last_seed = LegalContextSeed(
            seed_chunk_ids=seed_chunk_ids,
            legal_unit_ids=legal_unit_ids,
            source_sequence_number=turn.sequence_number,
            source_message_id_hash=sha256_text(turn.message_id or ""),
        )
    return ConversationState(
        conversation_id=str(conversation_id),
        user_id_hash=sha256_text(user_id),
        turns=tuple(turns),
        last_legal_seed=last_seed,
        pending_clarification=pending_clarification,
        memory_identity=memory_identity,
    )
