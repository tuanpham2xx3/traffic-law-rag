from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from traffic_rag.api.app import _rebuild_conversation_memory
from traffic_rag.integrations.supabase import SupabaseRestClient
from traffic_rag.repositories.conversation_memory import (
    ConversationMemoryRepository,
    MemoryRebuildJob,
)
from traffic_rag.security import ContentCipher


class _History:
    def __init__(self, rows):
        self.rows = rows

    async def list_messages(self, **kwargs):
        return self.rows


class _Repo:
    def __init__(self, latest):
        self.latest = latest
        self.writes = []
        self.completions = []

    async def list_active_invalidations(self, **kwargs):
        return ()

    async def get_latest_memory(self, **kwargs):
        return self.latest

    async def write_memory(self, write):
        self.writes.append(write)
        return {"memory_id": str(write.memory_id), "memory_version": 2}

    async def complete_rebuild_job(self, **kwargs):
        self.completions.append(kwargs)
        return object()


@pytest.mark.asyncio
async def test_rebuild_of_disputed_v1_appends_v2_with_job_lease() -> None:
    user_id, conversation_id, old_memory_id, job_id = (str(uuid4()) for _ in range(4))
    user_message, assistant_message = str(uuid4()), str(uuid4())
    cipher = ContentCipher(key=b"k" * 32, key_version=1)

    def encrypted(message_id: str, role: str, content: str, sequence: int, **extra):
        return {
            "message_id": message_id,
            "role": role,
            "sequence_number": sequence,
            "content_ciphertext": cipher.encrypt(
                content, aad=f"{user_id}:{conversation_id}:{message_id}:{role}"
            ),
            **extra,
        }

    repo = _Repo(
        {"memory_id": old_memory_id, "memory_version": 1, "status": "disputed"}
    )
    job = MemoryRebuildJob(
        job_id=job_id,
        user_id=user_id,
        conversation_id=conversation_id,
        trigger_kind="feedback_dislike",
        trigger_identity="feedback-1",
        target_corpus_fingerprint="corpus-new",
        target_verifier_version="phase7-source-verifier-v1",
        invalidation_generation=1,
        status="running",
        attempts=1,
        lease_owner="worker-1",
    )

    rebuilt = await _rebuild_conversation_memory(
        job=job,
        lease_owner="worker-1",
        chat_history=_History(
            [
                encrypted(user_message, "user", "question", 1),
                encrypted(
                    assistant_message,
                    "assistant",
                    "verified answer",
                    2,
                    status="completed",
                    source_verdict="passed",
                    citation_ids=["chunk-1"],
                ),
            ]
        ),
        memory_repository=repo,
        content_cipher=cipher,
        runtime=SimpleNamespace(corpus_fingerprint="corpus-new"),
    )

    assert rebuilt is True
    assert len(repo.writes) == 1
    write = repo.writes[0]
    assert write.mode == "rebuild"
    assert write.expected_head_id == old_memory_id
    assert write.expected_head_version == 1
    assert str(write.memory_id) != old_memory_id
    assert repo.completions == [{"job_id": job_id, "lease_owner": "worker-1"}]


@pytest.mark.asyncio
async def test_job_completion_is_bound_to_job_id_and_current_lease_owner() -> None:
    job_id, user_id, conversation_id = (uuid4() for _ in range(3))

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/rpc/complete_memory_rebuild_job")
        assert request.read()
        import json

        assert json.loads(request.content) == {
            "p_job_id": str(job_id),
            "p_lease_owner": "worker-current",
        }
        return httpx.Response(
            200,
            json=[{
                "job_id": str(job_id),
                "user_id": str(user_id),
                "conversation_id": str(conversation_id),
                "trigger_kind": "stale_corpus",
                "trigger_identity": "dedupe-key",
                "target_corpus_fingerprint": "corpus",
                "target_verifier_version": "verifier",
                "invalidation_generation": 0,
                "status": "succeeded",
                "attempts": 1,
                "lease_owner": None,
            }],
        )

    repository = ConversationMemoryRepository(
        SupabaseRestClient(
            url="https://example.supabase.co",
            service_role_key="secret",
            transport=httpx.MockTransport(handler),
        )
    )

    completed = await repository.complete_rebuild_job(
        job_id=job_id, lease_owner="worker-current"
    )
    assert completed.job_id == str(job_id)
    assert completed.status == "succeeded"
