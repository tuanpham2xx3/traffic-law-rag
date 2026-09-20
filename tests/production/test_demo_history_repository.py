from __future__ import annotations

import sqlite3
from uuid import uuid4

import pytest

from traffic_rag.repositories import DemoGuestHistoryRepository, DemoHistoryError
from traffic_rag.security import ContentCipher


TTL = 7 * 86_400


@pytest.fixture
def repository(tmp_path):
    return DemoGuestHistoryRepository(
        tmp_path / "guest-history.sqlite3",
        ContentCipher(key=b"g" * 32, key_version=1),
    )


def test_create_append_reload_and_only_ciphertext_is_persisted(repository):
    conversation_id = str(uuid4())
    first = repository.begin_user_message(
        owner_hash="owner-a",
        tab_hash="tab-a",
        conversation_id=conversation_id,
        content="Tôi bị phạt thế nào?",
        title="Mức phạt",
        ttl_seconds=TTL,
        now=1_000,
    )
    repository.append_assistant_message(
        owner_hash="owner-a",
        tab_hash="tab-a",
        conversation_id=conversation_id,
        content="Cần biết loại phương tiện.",
        citation_ids=["LAW:1"],
        model_id="gemini-flash",
        source_verdict="passed",
        ttl_seconds=TTL,
        now=1_001,
    )

    reloaded = DemoGuestHistoryRepository(repository.path, repository.cipher)
    item = reloaded.get_conversation(
        owner_hash="owner-a",
        tab_hash="tab-a",
        conversation_id=conversation_id,
        ttl_seconds=TTL,
        now=1_002,
    )
    assert first["role"] == "user"
    assert item["title"] == "Mức phạt"
    assert [message["role"] for message in item["messages"]] == ["user", "assistant"]
    assert item["messages"][1]["content"] == "Cần biết loại phương tiện."
    assert item["messages"][1]["citation_ids"] == ["LAW:1"]
    assert item["messages"][1]["source_verdict"] == "passed"

    with sqlite3.connect(repository.path) as conn:
        stored = " ".join(
            str(value)
            for row in conn.execute(
                "SELECT title_ciphertext FROM demo_conversations"
            ).fetchall()
            for value in row
        ) + " " + " ".join(
            str(value)
            for row in conn.execute(
                "SELECT content_ciphertext FROM demo_messages"
            ).fetchall()
            for value in row
        )
    assert "Mức phạt" not in stored
    assert "Cần biết" not in stored


def test_owner_and_tab_isolation(repository):
    conversation_id = str(uuid4())
    repository.begin_user_message(
        owner_hash="owner-a",
        tab_hash="tab-a",
        conversation_id=conversation_id,
        content="secret",
        ttl_seconds=TTL,
        now=10,
    )

    assert repository.get_conversation(
        owner_hash="owner-b", tab_hash="tab-a", conversation_id=conversation_id, now=11
    ) is None
    assert repository.get_conversation(
        owner_hash="owner-a", tab_hash="tab-b", conversation_id=conversation_id, now=11
    ) is None
    assert repository.list_conversations(owner_hash="owner-b", tab_hash="tab-a", now=11) == []
    assert not repository.delete_conversation(
        owner_hash="owner-b", tab_hash="tab-a", conversation_id=conversation_id
    )
    with pytest.raises(DemoHistoryError):
        repository.append_assistant_message(
            owner_hash="owner-a",
            tab_hash="tab-b",
            conversation_id=conversation_id,
            content="stolen",
            ttl_seconds=TTL,
            now=11,
        )


def test_expiry_is_hidden_slides_on_access_and_cleanup_cascades(repository):
    expired_id = str(uuid4())
    live_id = str(uuid4())
    repository.begin_user_message(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=expired_id,
        content="expired",
        ttl_seconds=60,
        now=100,
    )
    repository.begin_user_message(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=live_id,
        content="live",
        ttl_seconds=60,
        now=150,
    )

    assert repository.get_conversation(
        owner_hash="owner", tab_hash="tab", conversation_id=expired_id, now=161
    ) is None
    live = repository.get_conversation(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=live_id,
        ttl_seconds=120,
        now=161,
    )
    assert live["expires_at"] == 281
    assert live["messages"][0]["expires_at"] == 281

    deleted = repository.cleanup_expired(now=162)
    assert deleted == {"conversations": 1, "messages": 1}
    with sqlite3.connect(repository.path) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM demo_messages WHERE conversation_id = ?", (expired_id,)
        ).fetchone()[0] == 0
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_rename_delete_and_list_are_scoped(repository):
    first_id = str(uuid4())
    second_id = str(uuid4())
    repository.create_conversation(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=first_id,
        title="First",
        ttl_seconds=TTL,
        now=100,
    )
    repository.begin_user_message(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=second_id,
        content="Second message",
        ttl_seconds=TTL,
        now=101,
    )
    renamed = repository.rename_conversation(
        owner_hash="owner",
        tab_hash="tab",
        conversation_id=second_id,
        title="Renamed",
        ttl_seconds=TTL,
        now=102,
    )
    assert renamed["title"] == "Renamed"
    assert [item["conversation_id"] for item in repository.list_conversations(
        owner_hash="owner", tab_hash="tab", now=103
    )] == [second_id, first_id]
    assert repository.delete_conversation(
        owner_hash="owner", tab_hash="tab", conversation_id=second_id
    )
    assert repository.get_conversation(
        owner_hash="owner", tab_hash="tab", conversation_id=second_id, now=103
    ) is None


def test_invalid_uuid_and_ttl_are_rejected(repository):
    with pytest.raises(ValueError, match="UUID"):
        repository.create_conversation(
            owner_hash="owner",
            tab_hash="tab",
            conversation_id="not-a-uuid",
            ttl_seconds=TTL,
        )
    with pytest.raises(ValueError, match="ttl_seconds"):
        repository.create_conversation(
            owner_hash="owner", tab_hash="tab", ttl_seconds=1
        )
