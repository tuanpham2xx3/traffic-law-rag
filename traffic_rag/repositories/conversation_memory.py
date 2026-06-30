"""Owner-scoped conversation memory persistence for BE-14."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.chat_history import _uuid


@dataclass(frozen=True)
class ConversationMemoryWrite:
    memory_id: str | UUID
    user_id: str | UUID
    conversation_id: str | UUID
    compactor_version: str
    source_corpus_fingerprint: str
    covered_from_sequence: int
    covered_until_sequence: int
    memory_ciphertext: str
    memory_key_version: int
    memory_token_count: int
    source_links: tuple[Any, ...]
    expected_previous_version: int | None = None

    def rpc_payload(self) -> dict[str, Any]:
        return {
            "p_memory_id": _uuid(self.memory_id, "memory_id"),
            "p_user_id": _uuid(self.user_id, "user_id"),
            "p_conversation_id": _uuid(self.conversation_id, "conversation_id"),
            "p_compactor_version": self.compactor_version,
            "p_source_corpus_fingerprint": self.source_corpus_fingerprint,
            "p_covered_from_sequence": max(1, int(self.covered_from_sequence)),
            "p_covered_until_sequence": max(1, int(self.covered_until_sequence)),
            "p_memory_ciphertext": self.memory_ciphertext,
            "p_memory_key_version": max(1, int(self.memory_key_version)),
            "p_memory_token_count": max(0, int(self.memory_token_count)),
            "p_expected_previous_version": (
                None
                if self.expected_previous_version is None
                else max(0, int(self.expected_previous_version))
            ),
            "p_source_links": [_link_payload(link) for link in self.source_links],
        }


class ConversationMemoryRepository:
    def __init__(self, client: SupabaseRestClient) -> None:
        self.client = client

    async def get_active_memory(
        self, *, user_id: str | UUID, conversation_id: str | UUID
    ) -> dict[str, Any] | None:
        owner = _uuid(user_id, "user_id")
        conversation = _uuid(conversation_id, "conversation_id")
        result = await self.client.request(
            "GET",
            "conversation_memories",
            params={
                "user_id": self.client.eq(owner),
                "conversation_id": self.client.eq(conversation),
                "status": self.client.eq("active"),
                "select": (
                    "memory_id,conversation_id,user_id,memory_version,compactor_version,"
                    "source_corpus_fingerprint,covered_from_sequence,covered_until_sequence,"
                    "memory_ciphertext,memory_key_version,memory_token_count,status,created_at"
                ),
                "limit": "1",
            },
        )
        return result[0] if isinstance(result, list) and result else None

    async def write_memory(self, memory: ConversationMemoryWrite) -> dict[str, Any]:
        result = await self.client.rpc("write_owned_conversation_memory", memory.rpc_payload())
        if not isinstance(result, list) or not result:
            raise RuntimeError("conversation memory transaction returned no result")
        return result[0]

    async def mark_disputed_by_message(
        self, *, user_id: str | UUID, source_message_id: str | UUID
    ) -> int:
        result = await self.client.rpc(
            "mark_conversation_memories_disputed_by_message",
            {
                "p_user_id": _uuid(user_id, "user_id"),
                "p_source_message_id": _uuid(source_message_id, "source_message_id"),
            },
        )
        try:
            return int(result or 0)
        except (TypeError, ValueError):
            return 0


def _link_payload(link: Any) -> dict[str, str]:
    if isinstance(link, dict):
        message_id = link.get("source_message_id")
        relation = str(link.get("relation") or "")
    else:
        message_id, relation = link
    return {"source_message_id": _uuid(message_id, "source_message_id"), "relation": str(relation)}
