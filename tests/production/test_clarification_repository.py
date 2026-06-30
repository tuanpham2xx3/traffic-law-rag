from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.clarification import ClarificationRepository


def client(handler) -> SupabaseRestClient:
    return SupabaseRestClient(
        url="https://example.supabase.co",
        service_role_key="secret-service-key",
        transport=httpx.MockTransport(handler),
    )


def row(*, owner, conversation, message, clarification_id, version=1):
    return {
        "clarification_id": str(clarification_id),
        "user_id": str(owner),
        "conversation_id": str(conversation),
        "original_message_id": str(message),
        "intent": "speeding_penalty",
        "intent_catalog_version": "clarification-catalog-v1",
        "collected_slots_ciphertext": "encrypted",
        "collected_slots_key_version": 1,
        "missing_slots": ["vehicle_type"],
        "current_slot": "vehicle_type",
        "round_count": 1,
        "status": "pending",
        "version": version,
        "final_request_id": None,
    }


@pytest.mark.asyncio
async def test_get_active_pending_is_owner_conversation_scoped_and_secret_stays_in_header():
    owner, conversation, message, clarification_id = uuid4(), uuid4(), uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["user_id"] == f"eq.{owner}"
        assert request.url.params["conversation_id"] == f"eq.{conversation}"
        assert request.url.params["status"] == "eq.pending"
        assert request.headers["authorization"] == "Bearer secret-service-key"
        assert "secret-service-key" not in str(request.url)
        return httpx.Response(
            200,
            json=[row(owner=owner, conversation=conversation, message=message, clarification_id=clarification_id)],
        )

    result = await ClarificationRepository(client(handler)).get_active_pending(
        user_id=owner,
        conversation_id=conversation,
    )
    assert result is not None
    assert result.clarification_id == str(clarification_id)


@pytest.mark.asyncio
async def test_update_pending_uses_expected_version_for_concurrency_cas():
    owner, conversation, message, clarification_id = uuid4(), uuid4(), uuid4(), uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/answer_pending_clarification")
        payload = json.loads(request.content)
        assert payload["p_user_id"] == str(owner)
        assert payload["p_conversation_id"] == str(conversation)
        assert payload["p_clarification_id"] == str(clarification_id)
        assert payload["p_expected_version"] == 2
        assert payload["p_current_slot"] is None
        return httpx.Response(
            200,
            json=[row(owner=owner, conversation=conversation, message=message, clarification_id=clarification_id, version=3)],
        )

    result = await ClarificationRepository(client(handler)).update_pending(
        user_id=owner,
        conversation_id=conversation,
        clarification_id=clarification_id,
        expected_version=2,
        collected_slots_ciphertext="encrypted-v2",
        collected_slots_key_version=1,
        missing_slots=(),
        current_slot=None,
        round_count=2,
    )
    assert result.version == 3
