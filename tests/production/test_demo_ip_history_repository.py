from __future__ import annotations

import asyncio
import sqlite3
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest

from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.repositories.demo_chat_history import DemoChatHistoryRepository
from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.storage.sqlite import StorageError


OWNER_A = "a" * 64
OWNER_B = "b" * 64


def _repo(tmp_path, *, key: bytes = b"k" * 32) -> DemoChatHistoryRepository:
    repository = DemoChatHistoryRepository(
        path=tmp_path / "demo-history.sqlite3",
        cipher=ContentCipher(key=key, key_version=1),
    )
    repository.migrate()
    return repository


def _first_message(
    repository: DemoChatHistoryRepository,
    *,
    owner: str,
    conversation_id: str,
    idempotency_key: str = "ask-1",
    plaintext: str = "Nội dung riêng tư",
    expiry: str | None = None,
) -> FirstMessage:
    message_id = str(uuid.uuid4())
    return FirstMessage(
        message_id=message_id,
        request_id=str(uuid.uuid4()),
        idempotency_key=idempotency_key,
        content_ciphertext=repository.cipher.encrypt(
            plaintext,
            aad=f"{owner}:{conversation_id}:{message_id}:user",
        ),
        content_key_version=repository.cipher.key_version,
        title="Vi phạm đèn đỏ",
        content_expires_at=expiry,
    )


def test_migration_is_idempotent_and_uses_wal(tmp_path) -> None:
    repository = _repo(tmp_path)
    repository.migrate()

    with sqlite3.connect(repository.path) as conn:
        version = conn.execute("SELECT version FROM schema_migrations").fetchall()
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

    assert version == [(1,)]
    assert str(journal_mode).lower() == "wal"


def test_history_persists_encrypted_and_is_owner_scoped(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    message = _first_message(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        plaintext="Tôi đi xe máy qua đèn đỏ",
    )

    created = asyncio.run(
        repository.begin_ask(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            create_conversation=True,
            message=message,
        )
    )
    listed = asyncio.run(repository.list_conversations(user_id=OWNER_A))
    messages = asyncio.run(
        repository.list_messages(user_id=OWNER_A, conversation_id=conversation_id)
    )

    assert created["created"] is True
    assert listed[0]["title"] == "Vi phạm đèn đỏ"
    assert messages[0]["content_ciphertext"] == message.content_ciphertext
    assert (
        repository.cipher.decrypt(
            messages[0]["content_ciphertext"],
            aad=f"{OWNER_A}:{conversation_id}:{message.message_id}:user",
        )
        == "Tôi đi xe máy qua đèn đỏ"
    )
    assert asyncio.run(repository.list_conversations(user_id=OWNER_B)) == []
    assert (
        asyncio.run(
            repository.get_conversation(
                user_id=OWNER_B,
                conversation_id=conversation_id,
            )
        )
        is None
    )
    assert (
        asyncio.run(
            repository.delete_conversation(
                user_id=OWNER_B,
                conversation_id=conversation_id,
            )
        )
        is False
    )

    database_bytes = repository.path.read_bytes()
    assert "Vi phạm đèn đỏ".encode() not in database_bytes
    assert "Tôi đi xe máy qua đèn đỏ".encode() not in database_bytes


def test_append_rename_restart_clear_and_wrong_key_fail_closed(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    first = _first_message(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
    )
    asyncio.run(
        repository.begin_ask(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            create_conversation=True,
            message=first,
        )
    )
    assistant_id = str(uuid.uuid4())
    assistant_envelope = repository.cipher.encrypt(
        "Mức phạt đã được xác minh",
        aad=f"{OWNER_A}:{conversation_id}:{assistant_id}:assistant",
    )
    appended = asyncio.run(
        repository.append_message(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            message_id=assistant_id,
            role="assistant",
            content_ciphertext=assistant_envelope,
            content_key_version=1,
            status="completed",
            citation_ids=["chunk-1"],
        )
    )
    renamed = asyncio.run(
        repository.rename_conversation(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            title="  Tên   mới  ",
        )
    )

    assert appended["sequence_number"] == 2
    assert appended["citation_ids"] == ["chunk-1"]
    assert renamed and renamed["title"] == "Tên mới"

    restarted = _repo(tmp_path)
    assert asyncio.run(restarted.list_conversations(user_id=OWNER_A))[0]["title"] == "Tên mới"
    assert len(
        asyncio.run(
            restarted.list_messages(
                user_id=OWNER_A,
                conversation_id=conversation_id,
            )
        )
    ) == 2

    wrong_key = _repo(tmp_path, key=b"x" * 32)
    with pytest.raises(StorageError, match="could not be decrypted"):
        asyncio.run(wrong_key.list_conversations(user_id=OWNER_A))

    assert asyncio.run(restarted.clear_conversations(user_id=OWNER_A)) == 1
    assert asyncio.run(restarted.list_conversations(user_id=OWNER_A)) == []


def test_begin_ask_idempotency_is_atomic_across_connections(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    message = _first_message(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        idempotency_key="same-key",
    )

    def submit():
        return asyncio.run(
            repository.begin_ask(
                user_id=OWNER_A,
                conversation_id=conversation_id,
                create_conversation=True,
                message=message,
            )
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: submit(), range(2)))

    assert sorted(result["created"] for result in results) == [False, True]
    assert {result["message_id"] for result in results} == {message.message_id}
    stored = asyncio.run(
        repository.list_messages(user_id=OWNER_A, conversation_id=conversation_id)
    )
    assert len(stored) == 1


def test_followup_cross_owner_and_expiry_are_denied(tmp_path) -> None:
    repository = _repo(tmp_path)
    conversation_id = str(uuid.uuid4())
    first = _first_message(repository, owner=OWNER_A, conversation_id=conversation_id)
    asyncio.run(
        repository.begin_ask(
            user_id=OWNER_A,
            conversation_id=conversation_id,
            create_conversation=True,
            message=first,
        )
    )

    foreign = _first_message(
        repository,
        owner=OWNER_B,
        conversation_id=conversation_id,
        idempotency_key="foreign",
    )
    with pytest.raises(StorageError, match="conversation not found"):
        asyncio.run(
            repository.begin_ask(
                user_id=OWNER_B,
                conversation_id=conversation_id,
                create_conversation=False,
                message=foreign,
            )
        )

    future = time.time() + repository.ttl_seconds + 120
    purged = repository.purge_expired(now=future)
    assert purged == {"messages": 1, "conversations": 1}
    assert asyncio.run(repository.list_conversations(user_id=OWNER_A)) == []


def test_rejects_invalid_owner_and_expired_content(tmp_path) -> None:
    repository = _repo(tmp_path)
    with pytest.raises(ValueError, match="domain-separated HMAC"):
        asyncio.run(repository.list_conversations(user_id="203.0.113.4"))

    conversation_id = str(uuid.uuid4())
    past = datetime.fromtimestamp(time.time() - 10, tz=timezone.utc).isoformat()
    message = _first_message(
        repository,
        owner=OWNER_A,
        conversation_id=conversation_id,
        expiry=past,
    )
    with pytest.raises(ValueError, match="future"):
        asyncio.run(
            repository.begin_ask(
                user_id=OWNER_A,
                conversation_id=conversation_id,
                create_conversation=True,
                message=message,
            )
        )
