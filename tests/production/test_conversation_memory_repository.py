from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.conversation_memory import (
    ConversationMemoryConflict,
    ConversationMemoryRepository,
    ConversationMemoryWrite,
)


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
        assert request.url.path.endswith("/rpc/write_owned_conversation_memory_v2")
        payload = json.loads(request.content)
        assert payload["p_user_id"] == str(owner)
        assert payload["p_conversation_id"] == str(conversation)
        assert payload["p_memory_id"] == str(memory_id)
        assert payload["p_mode"] == "append"
        assert payload["p_source_verifier_version"] == "verifier-v1"
        assert payload["p_expected_head_id"] is None
        assert payload["p_expected_head_version"] is None
        assert payload["p_expected_invalidation_generation"] == 0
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
            source_verifier_version="verifier-v1",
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
async def test_write_maps_serialization_conflict_to_typed_error() -> None:
    owner, conversation, memory_id = uuid4(), uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"code": "40001", "message": "conflict"})

    with pytest.raises(ConversationMemoryConflict) as caught:
        await ConversationMemoryRepository(client(handler)).write_memory(
            ConversationMemoryWrite(
                memory_id=memory_id,
                user_id=owner,
                conversation_id=conversation,
                compactor_version="v1",
                source_corpus_fingerprint="corpus",
                source_verifier_version="verifier",
                covered_from_sequence=1,
                covered_until_sequence=2,
                memory_ciphertext="ciphertext",
                memory_key_version=1,
                memory_token_count=1,
                source_links=(),
            )
        )
    assert caught.value.error_code == "40001"


@pytest.mark.asyncio
async def test_claim_jobs_returns_typed_rows_and_bounded_contract() -> None:
    owner, conversation, job_id = uuid4(), uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/claim_memory_rebuild_jobs")
        assert json.loads(request.content) == {
            "p_lease_owner": "worker-1",
            "p_limit": 100,
            "p_lease_seconds": 5,
        }
        return httpx.Response(
            200,
            json=[{
                "job_id": str(job_id), "user_id": str(owner),
                "conversation_id": str(conversation), "trigger_kind": "stale_corpus",
                "trigger_identity": "dedupe", "target_corpus_fingerprint": "new",
                "target_verifier_version": "v2", "invalidation_generation": 0,
                "status": "running", "attempts": 1, "lease_owner": "worker-1",
            }],
        )

    jobs = await ConversationMemoryRepository(client(handler)).claim_rebuild_jobs(
        lease_owner="worker-1", limit=999, lease_seconds=1
    )
    assert jobs[0].job_id == str(job_id)
    assert jobs[0].lease_owner == "worker-1"


@pytest.mark.asyncio
async def test_invalidations_lookup_is_owner_scoped() -> None:
    owner, conversation = uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/conversation_memory_invalidations")
        assert request.url.params["user_id"] == f"eq.{owner}"
        assert request.url.params["conversation_id"] == f"eq.{conversation}"
        assert request.url.params["active"] == "eq.true"
        return httpx.Response(200, json=[])

    rows = await ConversationMemoryRepository(client(handler)).list_active_invalidations(
        user_id=owner, conversation_id=conversation
    )
    assert rows == ()
