from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.conversation_memory import ConversationMemoryRepository, ConversationMemoryWrite


def client(handler) -> SupabaseRestClient:
    return SupabaseRestClient(
        url="https://example.supabase.co",
        service_role_key="secret-service-key",
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.asyncio
async def test_active_memory_lookup_is_owner_scoped() -> None:
    owner, conversation, memory_id = uuid4(), uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/conversation_memories")
        assert request.url.params["user_id"] == f"eq.{owner}"
        assert request.url.params["conversation_id"] == f"eq.{conversation}"
        assert request.url.params["status"] == "eq.active"
        assert request.headers["authorization"] == "Bearer secret-service-key"
        assert "secret-service-key" not in str(request.url)
        return httpx.Response(
            200,
            json=[
                {
                    "memory_id": str(memory_id),
                    "conversation_id": str(conversation),
                    "user_id": str(owner),
                    "status": "active",
                }
            ],
        )

    result = await ConversationMemoryRepository(client(handler)).get_active_memory(
        user_id=owner,
        conversation_id=conversation,
    )

    assert result is not None
    assert result["memory_id"] == str(memory_id)


@pytest.mark.asyncio
async def test_write_memory_uses_single_owner_checked_rpc() -> None:
    owner, conversation, memory_id, source_message = (uuid4() for _ in range(4))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/write_owned_conversation_memory")
        payload = json.loads(request.content)
        assert payload["p_user_id"] == str(owner)
        assert payload["p_conversation_id"] == str(conversation)
        assert payload["p_memory_id"] == str(memory_id)
        assert payload["p_expected_previous_version"] is None
        assert payload["p_source_links"] == [
            {"source_message_id": str(source_message), "relation": "verified_answer"}
        ]
        return httpx.Response(200, json=[{"memory_id": str(memory_id), "status": "active"}])

    result = await ConversationMemoryRepository(client(handler)).write_memory(
        ConversationMemoryWrite(
            memory_id=memory_id,
            user_id=owner,
            conversation_id=conversation,
            compactor_version="deterministic-memory-v1",
            source_corpus_fingerprint="corpus",
            covered_from_sequence=1,
            covered_until_sequence=2,
            memory_ciphertext="encrypted-memory",
            memory_key_version=1,
            memory_token_count=42,
            source_links=((source_message, "verified_answer"),),
        )
    )

    assert result["status"] == "active"


@pytest.mark.asyncio
async def test_dispute_memory_by_message_is_owner_scoped() -> None:
    owner, source_message = uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/mark_conversation_memories_disputed_by_message")
        payload = json.loads(request.content)
        assert payload == {"p_user_id": str(owner), "p_source_message_id": str(source_message)}
        return httpx.Response(200, json=1)

    count = await ConversationMemoryRepository(client(handler)).mark_disputed_by_message(
        user_id=owner,
        source_message_id=source_message,
    )

    assert count == 1
