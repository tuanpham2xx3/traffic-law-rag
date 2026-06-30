from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from traffic_rag.integrations.supabase import SupabaseError, SupabaseRestClient
from traffic_rag.repositories.chat_history import ChatHistoryRepository, FirstMessage


def client(handler) -> SupabaseRestClient:
    return SupabaseRestClient(
        url="https://example.supabase.co",
        service_role_key="secret-service-key",
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.asyncio
async def test_list_is_always_owner_scoped_and_credential_stays_in_header():
    owner = uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["user_id"] == f"eq.{owner}"
        assert request.url.params["deleted_at"] == "is.null"
        assert request.headers["authorization"] == "Bearer secret-service-key"
        assert "secret-service-key" not in str(request.url)
        return httpx.Response(200, json=[{"conversation_id": str(uuid4())}])

    result = await ChatHistoryRepository(client(handler)).list_conversations(user_id=owner)
    assert len(result) == 1


@pytest.mark.asyncio
async def test_first_message_uses_single_idempotent_rpc():
    owner, request_id, message_id, conversation_id = (uuid4() for _ in range(4))
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.url.path.endswith("/rpc/create_conversation_with_first_message")
        payload = json.loads(request.content)
        assert payload["p_user_id"] == str(owner)
        assert payload["p_idempotency_key"] == "retry-key"
        return httpx.Response(
            200, json=[{"conversation_id": str(conversation_id), "message_id": str(message_id)}]
        )

    result = await ChatHistoryRepository(client(handler)).create_with_first_message(
        user_id=owner,
        message=FirstMessage(
            idempotency_key="retry-key",
            request_id=request_id,
            message_id=message_id,
            content_ciphertext="encrypted",
            content_key_version=1,
        ),
    )
    assert calls == 1
    assert result["conversation_id"] == str(conversation_id)


@pytest.mark.asyncio
async def test_cross_owner_lookup_cannot_omit_owner_predicate():
    owner, conversation = uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["user_id"] == f"eq.{owner}"
        assert request.url.params["conversation_id"] == f"eq.{conversation}"
        return httpx.Response(200, json=[])

    result = await ChatHistoryRepository(client(handler)).get_conversation(
        user_id=owner, conversation_id=conversation
    )
    assert result is None


@pytest.mark.asyncio
async def test_supabase_outage_fails_closed_without_leaking_response_body():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="sensitive upstream details")

    with pytest.raises(SupabaseError, match=r"failed \(503\)"):
        await ChatHistoryRepository(client(handler)).list_conversations(user_id=uuid4())


def test_invalid_owner_id_is_rejected_before_network():
    repository = ChatHistoryRepository(client(lambda _: httpx.Response(200, json=[])))
    with pytest.raises(ValueError, match="user_id must be a UUID"):
        import asyncio

        asyncio.run(repository.list_conversations(user_id="attacker-controlled"))
