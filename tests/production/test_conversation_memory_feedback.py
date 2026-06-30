from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.analytics import AnalyticsRepository, FeedbackInput


@pytest.mark.asyncio
async def test_feedback_and_memory_invalidation_use_one_atomic_rpc_payload() -> None:
    user_id, message_id, request_id, conversation_id = (uuid4() for _ in range(4))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/upsert_feedback_and_invalidate_memory")
        payload = json.loads(request.content)
        assert payload == {
            "p_user_id": str(user_id),
            "p_message_id": str(message_id),
            "p_request_id": str(request_id),
            "p_rating": "dislike",
            "p_categories": ["wrong_citation"],
            "p_comment_ciphertext": None,
            "p_comment_key_version": None,
            "p_content_expires_at": None,
            "p_conversation_id": str(conversation_id),
            "p_trigger_identity": "feedback-request",
            "p_target_corpus_fingerprint": "corpus-current",
            "p_target_verifier_version": "verifier-current",
        }
        return httpx.Response(
            200,
            json={
                "feedback": {"feedback_id": str(uuid4())},
                "memory": {"invalidated": True, "job_enqueued": True},
            },
        )

    repository = AnalyticsRepository(
        SupabaseRestClient(
            url="https://example.supabase.co",
            service_role_key="secret",
            transport=httpx.MockTransport(handler),
        )
    )
    result = await repository.upsert_feedback_with_memory_lifecycle(
        FeedbackInput(
            user_id=user_id,
            message_id=message_id,
            request_id=request_id,
            rating="dislike",
            categories=("wrong_citation",),
        ),
        conversation_id=conversation_id,
        trigger_identity="feedback-request",
        target_corpus_fingerprint="corpus-current",
        target_verifier_version="verifier-current",
    )

    assert result["memory"] == {"invalidated": True, "job_enqueued": True}
