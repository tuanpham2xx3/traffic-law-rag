"""Typed RF12 conversation context records.

Plaintext may exist in these in-process records, but artifact helpers expose
only hashes and route/source metadata.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any


def sha256_text(value: str) -> str:
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ConversationTurn:
    role: str
    content: str
    sequence_number: int | None = None
    message_id: str | None = None
    source_verdict: str | None = None
    status: str | None = None
    citation_ids: tuple[str, ...] = ()

    def safe_artifact(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "content_sha256": sha256_text(self.content),
            "sequence_number": self.sequence_number,
            "message_id_sha256": sha256_text(self.message_id or ""),
            "source_verdict": self.source_verdict,
            "status": self.status,
            "citation_ids": list(self.citation_ids),
        }


@dataclass(frozen=True)
class LegalContextSeed:
    seed_chunk_ids: tuple[str, ...] = ()
    legal_unit_ids: tuple[str, ...] = ()
    source_sequence_number: int | None = None
    source_message_id_hash: str | None = None

    def safe_artifact(self) -> dict[str, Any]:
        return {
            "seed_chunk_ids": list(self.seed_chunk_ids),
            "legal_unit_ids": list(self.legal_unit_ids),
            "source_sequence_number": self.source_sequence_number,
            "source_message_id_hash": self.source_message_id_hash,
        }


@dataclass(frozen=True)
class ConversationState:
    conversation_id: str
    user_id_hash: str
    turns: tuple[ConversationTurn, ...] = ()
    last_legal_seed: LegalContextSeed | None = None
    pending_clarification: dict[str, Any] | None = None
    memory_identity: dict[str, Any] | None = None

    def safe_artifact(self) -> dict[str, Any]:
        return {
            "conversation_id_hash": sha256_text(self.conversation_id),
            "user_id_hash": self.user_id_hash,
            "turns": [turn.safe_artifact() for turn in self.turns],
            "last_legal_seed": self.last_legal_seed.safe_artifact() if self.last_legal_seed else None,
            "pending_clarification": self.pending_clarification,
            "memory_identity": self.memory_identity,
        }


@dataclass(frozen=True)
class FollowupResolution:
    is_followup: bool
    resolved: bool
    needs_clarification: bool
    reason: str
    seed: LegalContextSeed | None = None
    matched_hints: tuple[str, ...] = field(default_factory=tuple)

    def safe_artifact(self) -> dict[str, Any]:
        return {
            "is_followup": self.is_followup,
            "resolved": self.resolved,
            "needs_clarification": self.needs_clarification,
            "reason": self.reason,
            "seed": self.seed.safe_artifact() if self.seed else None,
            "matched_hints": list(self.matched_hints),
        }
