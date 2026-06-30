from __future__ import annotations

from types import SimpleNamespace

import pytest

import traffic_rag.api.app as app_module
from traffic_rag.repositories.conversation_memory import ConversationMemoryConflict


class _Store:
    def __init__(self) -> None:
        self.audits = []

    def record_safe_audit(self, **kwargs) -> None:
        self.audits.append(kwargs)


def _state(max_attempts: int):
    return SimpleNamespace(
        config=SimpleNamespace(
            memory_compaction_enabled=True,
            memory_conflict_max_attempts=max_attempts,
        ),
        chat_history=object(),
        memory_repository=object(),
        content_cipher=object(),
        runtime=object(),
        memory_counters={
            "compaction_succeeded": 0,
            "conflict_retried": 0,
            "conflict_retry_exhausted": 0,
            "compaction_degraded": 0,
        },
        store=_Store(),
    )


@pytest.mark.asyncio
async def test_compaction_conflict_reloads_and_retries(monkeypatch) -> None:
    calls = 0

    async def compact(**kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ConversationMemoryConflict("changed", status_code=409, error_code="40001")
        return True

    monkeypatch.setattr(app_module, "_compact_conversation_memory", compact)
    state = _state(3)

    await app_module.ProductionState.maybe_compact_conversation_memory(
        state, user_id="user", conversation_id="conversation", assistant_message_id="message"
    )

    assert calls == 2
    assert state.memory_counters["conflict_retried"] == 1
    assert state.memory_counters["compaction_succeeded"] == 1
    assert [audit["event_code"] for audit in state.store.audits] == [
        "conversation_memory_compacted"
    ]


@pytest.mark.asyncio
async def test_compaction_conflict_exhaustion_is_bounded_and_audited(monkeypatch) -> None:
    calls = 0

    async def compact(**kwargs):
        nonlocal calls
        calls += 1
        raise ConversationMemoryConflict("changed", status_code=409, error_code="40001")

    monkeypatch.setattr(app_module, "_compact_conversation_memory", compact)
    state = _state(2)

    await app_module.ProductionState.maybe_compact_conversation_memory(
        state, user_id="user", conversation_id="conversation", assistant_message_id="message"
    )

    assert calls == 2
    assert state.memory_counters["conflict_retried"] == 2
    assert state.memory_counters["conflict_retry_exhausted"] == 1
    assert [audit["event_code"] for audit in state.store.audits] == [
        "memory_conflict_retry_exhausted"
    ]

