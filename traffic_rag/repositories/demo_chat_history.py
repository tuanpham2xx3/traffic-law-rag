"""Encrypted owner-scoped SQLite chat history for the public demo."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from traffic_rag.repositories.chat_history import FirstMessage
from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.storage.sqlite import StorageError


OWNER_RE = re.compile(r"^[0-9a-f]{64}$")
DEMO_HISTORY_SCHEMA_VERSION = 1


def _uuid(value: str | UUID, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a UUID") from exc


def _owner(value: str | UUID) -> str:
    rendered = str(value)
    if not OWNER_RE.fullmatch(rendered):
        raise ValueError("demo owner must be a domain-separated HMAC")
    return rendered


def _timestamp(value: str | None, *, default: float) -> float:
    if not value:
        return default
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).timestamp()
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("invalid expiry timestamp") from exc


def _iso(value: float) -> str:
    return datetime.fromtimestamp(value, tz=timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass
class DemoChatHistoryRepository:
    path: Path | str
    cipher: ContentCipher
    ttl_seconds: int = 7 * 24 * 60 * 60

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if self.ttl_seconds < 3600:
            raise ValueError("demo history TTL must be at least one hour")

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        self._enforce_private_permissions()
        return conn

    def _enforce_private_permissions(self) -> None:
        for path in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm")):
            if path.exists():
                with suppress(OSError):
                    os.chmod(path, 0o600)

    def migrate(self) -> None:
        try:
            with self.connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                      version INTEGER PRIMARY KEY,
                      applied_at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS conversations (
                      conversation_id TEXT PRIMARY KEY,
                      owner_hash TEXT NOT NULL,
                      title_ciphertext TEXT,
                      title_key_version INTEGER,
                      created_at REAL NOT NULL,
                      updated_at REAL NOT NULL,
                      expires_at REAL NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_demo_conversations_owner_updated
                      ON conversations(owner_hash, updated_at DESC, conversation_id DESC);
                    CREATE INDEX IF NOT EXISTS idx_demo_conversations_expires
                      ON conversations(expires_at);
                    CREATE TABLE IF NOT EXISTS messages (
                      message_id TEXT PRIMARY KEY,
                      conversation_id TEXT NOT NULL,
                      owner_hash TEXT NOT NULL,
                      request_id TEXT,
                      role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                      content_ciphertext TEXT NOT NULL,
                      content_key_version INTEGER NOT NULL,
                      status TEXT NOT NULL,
                      model_id TEXT,
                      task_role TEXT,
                      source_verdict TEXT,
                      citation_ids_json TEXT NOT NULL DEFAULT '[]',
                      sequence_number INTEGER NOT NULL,
                      created_at REAL NOT NULL,
                      content_expires_at REAL NOT NULL,
                      UNIQUE(conversation_id, sequence_number),
                      FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE
                    );
                    CREATE INDEX IF NOT EXISTS idx_demo_messages_conversation_sequence
                      ON messages(conversation_id, sequence_number, created_at, message_id);
                    CREATE INDEX IF NOT EXISTS idx_demo_messages_expires
                      ON messages(content_expires_at);
                    CREATE TABLE IF NOT EXISTS ask_idempotency (
                      owner_hash TEXT NOT NULL,
                      idempotency_hash TEXT NOT NULL,
                      conversation_id TEXT NOT NULL,
                      request_id TEXT NOT NULL,
                      message_id TEXT NOT NULL,
                      created_at REAL NOT NULL,
                      PRIMARY KEY(owner_hash, idempotency_hash),
                      FOREIGN KEY(conversation_id) REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE,
                      FOREIGN KEY(message_id) REFERENCES messages(message_id)
                        ON DELETE CASCADE
                    );
                    """
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO schema_migrations(version, applied_at)
                    VALUES (?, ?)
                    """,
                    (DEMO_HISTORY_SCHEMA_VERSION, time.time()),
                )
        except sqlite3.Error as exc:
            raise StorageError("demo history migration failed") from exc

    def _title_aad(self, owner_hash: str, conversation_id: str) -> str:
        return f"demo-title:{owner_hash}:{conversation_id}"

    def _encrypt_title(
        self,
        *,
        owner_hash: str,
        conversation_id: str,
        title: str | None,
    ) -> str | None:
        if title is None:
            return None
        normalized = " ".join(title.strip().split())
        if not normalized or len(normalized) > 160:
            raise ValueError("title must contain 1-160 characters")
        return self.cipher.encrypt(
            normalized,
            aad=self._title_aad(owner_hash, conversation_id),
        )

    def _conversation_row(self, row: sqlite3.Row) -> dict[str, Any]:
        owner_hash = str(row["owner_hash"])
        conversation_id = str(row["conversation_id"])
        title_ciphertext = row["title_ciphertext"]
        try:
            title = (
                self.cipher.decrypt(
                    str(title_ciphertext),
                    aad=self._title_aad(owner_hash, conversation_id),
                )
                if title_ciphertext
                else None
            )
        except ValueError as exc:
            raise StorageError("demo conversation title could not be decrypted") from exc
        return {
            "conversation_id": conversation_id,
            "title": title,
            "created_at": _iso(float(row["created_at"])),
            "updated_at": _iso(float(row["updated_at"])),
        }

    async def list_conversations(
        self,
        *,
        user_id: str | UUID,
        limit: int = 50,
        before: str | None = None,
    ) -> list[dict[str, Any]]:
        owner_hash = _owner(user_id)
        bounded_limit = max(1, min(int(limit), 100))
        now = time.time()
        before_timestamp = _timestamp(before, default=now + 1) if before else now + 1
        try:
            with self.connect() as conn:
                rows = conn.execute(
                    """
                    SELECT conversation_id, owner_hash, title_ciphertext,
                           created_at, updated_at
                    FROM conversations
                    WHERE owner_hash = ? AND expires_at > ? AND updated_at < ?
                    ORDER BY updated_at DESC, conversation_id DESC
                    LIMIT ?
                    """,
                    (owner_hash, now, before_timestamp, bounded_limit),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return [self._conversation_row(row) for row in rows]

    async def get_conversation(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
    ) -> dict[str, Any] | None:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        try:
            with self.connect() as conn:
                row = conn.execute(
                    """
                    SELECT conversation_id, owner_hash, title_ciphertext,
                           created_at, updated_at
                    FROM conversations
                    WHERE owner_hash = ? AND conversation_id = ? AND expires_at > ?
                    """,
                    (owner_hash, conversation, time.time()),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return self._conversation_row(row) if row else None

    async def rename_conversation(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        title: str,
    ) -> dict[str, Any] | None:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        ciphertext = self._encrypt_title(
            owner_hash=owner_hash,
            conversation_id=conversation,
            title=title,
        )
        now = time.time()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                cursor = conn.execute(
                    """
                    UPDATE conversations
                    SET title_ciphertext = ?, title_key_version = ?, updated_at = ?
                    WHERE owner_hash = ? AND conversation_id = ? AND expires_at > ?
                    """,
                    (
                        ciphertext,
                        self.cipher.key_version,
                        now,
                        owner_hash,
                        conversation,
                        now,
                    ),
                )
                if cursor.rowcount == 0:
                    return None
                row = conn.execute(
                    """
                    SELECT conversation_id, owner_hash, title_ciphertext,
                           created_at, updated_at
                    FROM conversations
                    WHERE owner_hash = ? AND conversation_id = ?
                    """,
                    (owner_hash, conversation),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return self._conversation_row(row)

    async def delete_conversation(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
    ) -> bool:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        try:
            with self.connect() as conn:
                cursor = conn.execute(
                    """
                    DELETE FROM conversations
                    WHERE owner_hash = ? AND conversation_id = ?
                    """,
                    (owner_hash, conversation),
                )
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return cursor.rowcount > 0

    async def clear_conversations(self, *, user_id: str | UUID) -> int:
        owner_hash = _owner(user_id)
        try:
            with self.connect() as conn:
                cursor = conn.execute(
                    "DELETE FROM conversations WHERE owner_hash = ?",
                    (owner_hash,),
                )
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return max(0, cursor.rowcount)

    async def list_messages(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        bounded_limit = max(1, min(int(limit), 500))
        now = time.time()
        try:
            with self.connect() as conn:
                owner_row = conn.execute(
                    """
                    SELECT 1 FROM conversations
                    WHERE owner_hash = ? AND conversation_id = ? AND expires_at > ?
                    """,
                    (owner_hash, conversation, now),
                ).fetchone()
                if owner_row is None:
                    return []
                rows = conn.execute(
                    """
                    SELECT message_id, conversation_id, request_id, role,
                           content_ciphertext, content_key_version, status, model_id,
                           task_role, source_verdict, citation_ids_json,
                           sequence_number, created_at, content_expires_at
                    FROM messages
                    WHERE owner_hash = ? AND conversation_id = ?
                      AND content_expires_at > ?
                    ORDER BY sequence_number ASC, created_at ASC, message_id ASC
                    LIMIT ?
                    """,
                    (owner_hash, conversation, now, bounded_limit),
                ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return [
            {
                **{
                    key: row[key]
                    for key in (
                        "message_id",
                        "conversation_id",
                        "request_id",
                        "role",
                        "content_ciphertext",
                        "content_key_version",
                        "status",
                        "model_id",
                        "task_role",
                        "source_verdict",
                        "sequence_number",
                    )
                },
                "citation_ids": json.loads(str(row["citation_ids_json"])),
                "created_at": _iso(float(row["created_at"])),
                "content_expires_at": _iso(float(row["content_expires_at"])),
            }
            for row in rows
        ]

    async def create_with_first_message(
        self,
        *,
        user_id: str | UUID,
        message: FirstMessage,
    ) -> dict[str, Any]:
        return await self.begin_ask(
            user_id=user_id,
            conversation_id=str(uuid.uuid4()),
            create_conversation=True,
            message=message,
        )

    async def begin_ask(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        create_conversation: bool,
        message: FirstMessage,
    ) -> dict[str, Any]:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        request_id = _uuid(message.request_id, "request_id")
        message_id = _uuid(message.message_id, "message_id")
        idempotency_key = message.idempotency_key.strip()
        if not idempotency_key or len(idempotency_key) > 128:
            raise ValueError("idempotency_key must contain 1-128 characters")
        idempotency_hash = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
        now = time.time()
        expires_at = _timestamp(
            message.content_expires_at,
            default=now + self.ttl_seconds,
        )
        if expires_at <= now:
            raise ValueError("content expiry must be in the future")
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                existing = conn.execute(
                    """
                    SELECT conversation_id, request_id, message_id
                    FROM ask_idempotency
                    WHERE owner_hash = ? AND idempotency_hash = ?
                    """,
                    (owner_hash, idempotency_hash),
                ).fetchone()
                if existing is not None:
                    return {
                        "conversation_id": str(existing["conversation_id"]),
                        "request_id": str(existing["request_id"]),
                        "message_id": str(existing["message_id"]),
                        "created": False,
                    }

                if create_conversation:
                    title_ciphertext = self._encrypt_title(
                        owner_hash=owner_hash,
                        conversation_id=conversation,
                        title=message.title,
                    )
                    conn.execute(
                        """
                        INSERT INTO conversations(
                          conversation_id, owner_hash, title_ciphertext,
                          title_key_version, created_at, updated_at, expires_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            conversation,
                            owner_hash,
                            title_ciphertext,
                            self.cipher.key_version if title_ciphertext else None,
                            now,
                            now,
                            expires_at,
                        ),
                    )
                else:
                    owned = conn.execute(
                        """
                        SELECT 1 FROM conversations
                        WHERE owner_hash = ? AND conversation_id = ? AND expires_at > ?
                        """,
                        (owner_hash, conversation, now),
                    ).fetchone()
                    if owned is None:
                        raise StorageError("conversation not found")

                sequence = int(
                    conn.execute(
                        """
                        SELECT COALESCE(MAX(sequence_number), 0) + 1 AS next_sequence
                        FROM messages WHERE conversation_id = ?
                        """,
                        (conversation,),
                    ).fetchone()["next_sequence"]
                )
                conn.execute(
                    """
                    INSERT INTO messages(
                      message_id, conversation_id, owner_hash, request_id, role,
                      content_ciphertext, content_key_version, status,
                      citation_ids_json, sequence_number, created_at, content_expires_at
                    )
                    VALUES (?, ?, ?, ?, 'user', ?, ?, 'accepted', '[]', ?, ?, ?)
                    """,
                    (
                        message_id,
                        conversation,
                        owner_hash,
                        request_id,
                        message.content_ciphertext,
                        int(message.content_key_version),
                        sequence,
                        now,
                        expires_at,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO ask_idempotency(
                      owner_hash, idempotency_hash, conversation_id,
                      request_id, message_id, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        owner_hash,
                        idempotency_hash,
                        conversation,
                        request_id,
                        message_id,
                        now,
                    ),
                )
                conn.execute(
                    """
                    UPDATE conversations
                    SET updated_at = ?, expires_at = MAX(expires_at, ?)
                    WHERE conversation_id = ?
                    """,
                    (now, expires_at, conversation),
                )
        except sqlite3.IntegrityError as exc:
            raise StorageError("demo history transaction conflicted") from exc
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        return {
            "conversation_id": conversation,
            "request_id": request_id,
            "message_id": message_id,
            "created": True,
        }

    async def append_message(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        message_id: str | UUID,
        role: str,
        content_ciphertext: str,
        content_key_version: int,
        status: str,
        request_id: str | UUID | None = None,
        model_id: str | None = None,
        task_role: str | None = None,
        source_verdict: str | None = None,
        citation_ids: list[str] | None = None,
        content_expires_at: str | None = None,
    ) -> dict[str, Any]:
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        message = _uuid(message_id, "message_id")
        request = _uuid(request_id, "request_id") if request_id else None
        if role not in {"user", "assistant"}:
            raise ValueError("invalid message role")
        if not content_ciphertext:
            raise ValueError("content ciphertext is required")
        now = time.time()
        expires_at = _timestamp(
            content_expires_at,
            default=now + self.ttl_seconds,
        )
        citations = citation_ids or []
        if any(not isinstance(item, str) for item in citations):
            raise ValueError("invalid citation IDs")
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                owned = conn.execute(
                    """
                    SELECT 1 FROM conversations
                    WHERE owner_hash = ? AND conversation_id = ? AND expires_at > ?
                    """,
                    (owner_hash, conversation, now),
                ).fetchone()
                if owned is None:
                    raise StorageError("conversation not found")
                existing = conn.execute(
                    """
                    SELECT * FROM messages
                    WHERE owner_hash = ? AND conversation_id = ? AND message_id = ?
                    """,
                    (owner_hash, conversation, message),
                ).fetchone()
                if existing is None:
                    sequence = int(
                        conn.execute(
                            """
                            SELECT COALESCE(MAX(sequence_number), 0) + 1 AS next_sequence
                            FROM messages WHERE conversation_id = ?
                            """,
                            (conversation,),
                        ).fetchone()["next_sequence"]
                    )
                    conn.execute(
                        """
                        INSERT INTO messages(
                          message_id, conversation_id, owner_hash, request_id, role,
                          content_ciphertext, content_key_version, status, model_id,
                          task_role, source_verdict, citation_ids_json,
                          sequence_number, created_at, content_expires_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            message,
                            conversation,
                            owner_hash,
                            request,
                            role,
                            content_ciphertext,
                            int(content_key_version),
                            status,
                            model_id,
                            task_role,
                            source_verdict,
                            json.dumps(citations, ensure_ascii=False, sort_keys=True),
                            sequence,
                            now,
                            expires_at,
                        ),
                    )
                    conn.execute(
                        """
                        UPDATE conversations
                        SET updated_at = ?, expires_at = MAX(expires_at, ?)
                        WHERE conversation_id = ?
                        """,
                        (now, expires_at, conversation),
                    )
                row = conn.execute(
                    """
                    SELECT message_id, conversation_id, request_id, role,
                           content_ciphertext, content_key_version, status, model_id,
                           task_role, source_verdict, citation_ids_json,
                           sequence_number, created_at, content_expires_at
                    FROM messages WHERE message_id = ?
                    """,
                    (message,),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError("demo history unavailable") from exc
        if row is None:
            raise StorageError("demo message append failed")
        return {
            **{
                key: row[key]
                for key in (
                    "message_id",
                    "conversation_id",
                    "request_id",
                    "role",
                    "content_ciphertext",
                    "content_key_version",
                    "status",
                    "model_id",
                    "task_role",
                    "source_verdict",
                    "sequence_number",
                )
            },
            "citation_ids": json.loads(str(row["citation_ids_json"])),
            "created_at": _iso(float(row["created_at"])),
            "content_expires_at": _iso(float(row["content_expires_at"])),
        }

    def purge_expired(self, *, now: float | None = None) -> dict[str, int]:
        current = time.time() if now is None else now
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                messages = conn.execute(
                    "DELETE FROM messages WHERE content_expires_at <= ?",
                    (current,),
                ).rowcount
                conversations = conn.execute(
                    """
                    DELETE FROM conversations
                    WHERE expires_at <= ?
                       OR NOT EXISTS (
                         SELECT 1 FROM messages
                         WHERE messages.conversation_id = conversations.conversation_id
                       )
                    """,
                    (current,),
                ).rowcount
        except sqlite3.Error as exc:
            raise StorageError("demo history cleanup failed") from exc
        return {
            "messages": max(0, messages),
            "conversations": max(0, conversations),
        }
