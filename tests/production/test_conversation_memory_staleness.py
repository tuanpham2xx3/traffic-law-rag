from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from traffic_rag.api.app import _server_owned_recent_context
from traffic_rag.security import ContentCipher


class _History:
    async def list_messages(self, **kwargs):
        return []


class _MemoryRepository:
    def __init__(self, row):
        self.row = row
        self.enqueued = []

    async def get_active_memory(self, **kwargs):
        return self.row

    async def enqueue_stale_rebuild(self, **kwargs):
        self.enqueued.append(kwargs)
        return object()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("stored_corpus", "stored_verifier", "expected_reason", "expected_stale_reason"),
    [
        ("corpus-old", "phase7-source-verifier-v1", "corpus_mismatch", "stale_corpus"),
        ("corpus-new", "verifier-old", "verifier_mismatch", "stale_verifier"),
    ],
)
async def test_stale_memory_is_omitted_and_enqueued_once(
    stored_corpus: str,
    stored_verifier: str,
    expected_reason: str,
    expected_stale_reason: str,
) -> None:
    user_id, conversation_id, memory_id = (str(uuid4()) for _ in range(3))
    cipher = ContentCipher(key=b"k" * 32, key_version=1)
    payload = {
        "schema_version": 1,
        "user_intent": "must never enter this prompt",
        "known_facts": [],
        "verified_answers": [],
        "user_constraints": [],
        "open_questions": [],
        "entities": {},
    }
    repo = _MemoryRepository(
        {
            "memory_id": memory_id,
            "memory_version": 7,
            "status": "active",
            "covered_from_sequence": 1,
            "covered_until_sequence": 4,
            "memory_token_count": 10,
            "source_corpus_fingerprint": stored_corpus,
            "source_verifier_version": stored_verifier,
            "memory_ciphertext": cipher.encrypt(
                json.dumps(payload),
                aad=f"{user_id}:{conversation_id}:conversation_memory",
            ),
        }
    )
    counters: dict[str, int] = {}

    context = await _server_owned_recent_context(
        chat_history=_History(),
        memory_repository=repo,
        content_cipher=cipher,
        user_id=user_id,
        conversation_id=conversation_id,
        exclude_message_id=None,
        runtime=SimpleNamespace(corpus_fingerprint="corpus-new"),
        memory_counters=counters,
    )

    assert context == []
    assert len(repo.enqueued) == 1
    assert repo.enqueued[0]["stale_reason"] == expected_stale_reason
    assert repo.enqueued[0]["memory_id"] == memory_id
    assert repo.enqueued[0]["memory_version"] == 7
    assert repo.enqueued[0]["target_corpus_fingerprint"] == "corpus-new"
    assert counters == {expected_reason: 1, "rebuild_enqueued": 1}
