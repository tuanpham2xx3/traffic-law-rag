"""Encrypted SQLite history for the public, no-login demo.

The repository deliberately scopes every operation by both an opaque owner hash
and a per-tab hash.  It never persists browser/IP identifiers or plaintext chat
content.  A fresh SQLite connection is used per operation so the class is safe
to share between requests in a single-worker Uvicorn process.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from traffic_rag.security.content_encryption import ContentCipher


_SCHEMA = """
CREATE TABLE IF NOT EXISTS demo_conversations (
  conversation_id TEXT PRIMARY KEY,
  owner_hash TEXT NOT NULL,
  tab_hash TEXT NOT NULL,
  title_ciphertext TEXT,
  title_key_version INTEGER,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_demo_conversations_owner_tab_updated
  ON demo_conversations(owner_hash, tab_hash, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_demo_conversations_expires
  ON demo_conversations(expires_at);

CREATE TABLE IF NOT EXISTS demo_messages (
  message_id TEXT PRIMARY KEY,
  conversation_id TEXT NOT NULL,
  request_id TEXT,
  role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
  content_ciphertext TEXT NOT NULL,
  content_key_version INTEGER NOT NULL,
  model_id TEXT,
  source_verdict TEXT,
  citation_ids_json TEXT NOT NULL DEFAULT '[]',
  sequence_number INTEGER NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL,
  FOREIGN KEY(conversation_id) REFERENCES demo_conversations(conversation_id)
    ON DELETE CASCADE,
  UNIQUE(conversation_id, sequence_number)
);
CREATE INDEX IF NOT EXISTS idx_demo_messages_conversation_sequence
  ON demo_messages(conversation_id, sequence_number);
CREATE INDEX IF NOT EXISTS idx_demo_messages_expires
  ON demo_messages(expires_at);
"""


class DemoHistoryError(RuntimeError):
    """Raised for invalid or conflicting guest-history operations."""


class DemoGuestHistoryRepository:
    def __init__(self, path: str | Path, cipher: ContentCipher) -> None:
        self.path = Path(path)
        self.cipher = cipher
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)
            columns = {str(row["name"]) for row in conn.execute("PRAGMA table_info(demo_messages)")}
            if "source_verdict" not in columns:
                conn.execute("ALTER TABLE demo_messages ADD COLUMN source_verdict TEXT")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        if self.path.exists():
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
        return conn

    def create_conversation(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID | None = None,
        title: str | None = None,
        ttl_seconds: int,
        now: float | None = None,
    ) -> dict[str, Any]:
        owner, tab = _scope(owner_hash, tab_hash)
        conversation = _uuid(conversation_id or uuid4(), "conversation_id")
        current, expires = _times(now, ttl_seconds)
        clean_title = _title(title)
        title_ciphertext = (
            self.cipher.encrypt(clean_title, aad=_title_aad(owner, tab, conversation))
            if clean_title is not None
            else None
        )
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO demo_conversations(
                      conversation_id, owner_hash, tab_hash, title_ciphertext,
                      title_key_version, created_at, updated_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conversation,
                        owner,
                        tab,
                        title_ciphertext,
                        self.cipher.key_version if title_ciphertext else None,
                        current,
                        current,
                        expires,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DemoHistoryError("conversation already exists") from exc
        return self.get_conversation(
            owner_hash=owner,
            tab_hash=tab,
            conversation_id=conversation,
            now=current,
        ) or {}

    def list_conversations(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        limit: int = 50,
        ttl_seconds: int | None = None,
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        owner, tab = _scope(owner_hash, tab_hash)
        current = time.time() if now is None else float(now)
        bounded_limit = max(1, min(int(limit), 100))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM demo_conversations
                WHERE owner_hash = ? AND tab_hash = ? AND expires_at > ?
                ORDER BY updated_at DESC, conversation_id DESC LIMIT ?
                """,
                (owner, tab, current, bounded_limit),
            ).fetchall()
            if rows and ttl_seconds is not None:
                expires = _expiry(current, ttl_seconds)
                ids = [str(row["conversation_id"]) for row in rows]
                placeholders = ",".join("?" for _ in ids)
                conn.execute(
                    f"UPDATE demo_conversations SET expires_at = ? WHERE conversation_id IN ({placeholders})",
                    (expires, *ids),
                )
                conn.execute(
                    f"UPDATE demo_messages SET expires_at = ? WHERE conversation_id IN ({placeholders})",
                    (expires, *ids),
                )
                rows = conn.execute(
                    f"SELECT * FROM demo_conversations WHERE conversation_id IN ({placeholders}) ORDER BY updated_at DESC, conversation_id DESC",
                    ids,
                ).fetchall()
        return [self._conversation(row, owner, tab) for row in rows]

    def get_conversation(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID,
        ttl_seconds: int | None = None,
        now: float | None = None,
    ) -> dict[str, Any] | None:
        owner, tab = _scope(owner_hash, tab_hash)
        conversation = _uuid(conversation_id, "conversation_id")
        current = time.time() if now is None else float(now)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM demo_conversations
                WHERE conversation_id = ? AND owner_hash = ? AND tab_hash = ?
                  AND expires_at > ?
                """,
                (conversation, owner, tab, current),
            ).fetchone()
            if row is None:
                return None
            if ttl_seconds is not None:
                expires = _expiry(current, ttl_seconds)
                conn.execute(
                    "UPDATE demo_conversations SET expires_at = ? WHERE conversation_id = ?",
                    (expires, conversation),
                )
                conn.execute(
                    "UPDATE demo_messages SET expires_at = ? WHERE conversation_id = ?",
                    (expires, conversation),
                )
                row = conn.execute(
                    "SELECT * FROM demo_conversations WHERE conversation_id = ?",
                    (conversation,),
                ).fetchone()
            message_rows = conn.execute(
                """
                SELECT * FROM demo_messages
                WHERE conversation_id = ? AND expires_at > ?
                ORDER BY sequence_number ASC, created_at ASC, message_id ASC
                """,
                (conversation, current),
            ).fetchall()
        result = self._conversation(row, owner, tab)
        result["messages"] = [self._message(item, owner, tab) for item in message_rows]
        return result

    def rename_conversation(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID,
        title: str,
        ttl_seconds: int,
        now: float | None = None,
    ) -> dict[str, Any] | None:
        owner, tab = _scope(owner_hash, tab_hash)
        conversation = _uuid(conversation_id, "conversation_id")
        clean_title = _title(title)
        if clean_title is None:
            raise ValueError("title must contain 1-160 characters")
        current, expires = _times(now, ttl_seconds)
        ciphertext = self.cipher.encrypt(clean_title, aad=_title_aad(owner, tab, conversation))
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE demo_conversations
                SET title_ciphertext = ?, title_key_version = ?, updated_at = ?, expires_at = ?
                WHERE conversation_id = ? AND owner_hash = ? AND tab_hash = ?
                  AND expires_at > ?
                """,
                (
                    ciphertext,
                    self.cipher.key_version,
                    current,
                    expires,
                    conversation,
                    owner,
                    tab,
                    current,
                ),
            )
            if cursor.rowcount:
                conn.execute(
                    "UPDATE demo_messages SET expires_at = ? WHERE conversation_id = ?",
                    (expires, conversation),
                )
        if not cursor.rowcount:
            return None
        return self.get_conversation(
            owner_hash=owner, tab_hash=tab, conversation_id=conversation, now=current
        )

    def delete_conversation(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID,
    ) -> bool:
        owner, tab = _scope(owner_hash, tab_hash)
        conversation = _uuid(conversation_id, "conversation_id")
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM demo_conversations WHERE conversation_id = ? AND owner_hash = ? AND tab_hash = ?",
                (conversation, owner, tab),
            )
        return bool(cursor.rowcount)

    def begin_user_message(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        content: str,
        ttl_seconds: int,
        conversation_id: str | UUID | None = None,
        message_id: str | UUID | None = None,
        request_id: str | UUID | None = None,
        title: str | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        return self._append(
            owner_hash=owner_hash,
            tab_hash=tab_hash,
            conversation_id=conversation_id,
            message_id=message_id,
            request_id=request_id,
            role="user",
            content=content,
            ttl_seconds=ttl_seconds,
            title=title,
            now=now,
        )

    def append_assistant_message(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID,
        content: str,
        ttl_seconds: int,
        message_id: str | UUID | None = None,
        request_id: str | UUID | None = None,
        model_id: str | None = None,
        source_verdict: str | None = None,
        citation_ids: list[str] | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        return self._append(
            owner_hash=owner_hash,
            tab_hash=tab_hash,
            conversation_id=conversation_id,
            message_id=message_id,
            request_id=request_id,
            role="assistant",
            content=content,
            ttl_seconds=ttl_seconds,
            model_id=model_id,
            source_verdict=source_verdict,
            citation_ids=citation_ids,
            now=now,
        )

    def _append(
        self,
        *,
        owner_hash: str,
        tab_hash: str,
        conversation_id: str | UUID | None,
        message_id: str | UUID | None,
        request_id: str | UUID | None,
        role: str,
        content: str,
        ttl_seconds: int,
        title: str | None = None,
        model_id: str | None = None,
        source_verdict: str | None = None,
        citation_ids: list[str] | None = None,
        now: float | None = None,
    ) -> dict[str, Any]:
        owner, tab = _scope(owner_hash, tab_hash)
        conversation = _uuid(conversation_id or uuid4(), "conversation_id")
        message = _uuid(message_id or uuid4(), "message_id")
        request = _uuid(request_id, "request_id") if request_id is not None else None
        clean_content = str(content).strip()
        if not clean_content:
            raise ValueError("content is required")
        if len(clean_content) > 100_000:
            raise ValueError("content is too long")
        current, expires = _times(now, ttl_seconds)
        clean_title = _title(title)
        citations = [str(item)[:200] for item in (citation_ids or [])[:100]]
        ciphertext = self.cipher.encrypt(
            clean_content,
            aad=_message_aad(owner, tab, conversation, message, role),
        )
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM demo_conversations WHERE conversation_id = ?",
                (conversation,),
            ).fetchone()
            if row is None:
                if role != "user":
                    raise DemoHistoryError("conversation does not exist")
                title_ciphertext = (
                    self.cipher.encrypt(clean_title, aad=_title_aad(owner, tab, conversation))
                    if clean_title is not None
                    else None
                )
                conn.execute(
                    """
                    INSERT INTO demo_conversations(
                      conversation_id, owner_hash, tab_hash, title_ciphertext,
                      title_key_version, created_at, updated_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conversation,
                        owner,
                        tab,
                        title_ciphertext,
                        self.cipher.key_version if title_ciphertext else None,
                        current,
                        current,
                        expires,
                    ),
                )
            elif (
                str(row["owner_hash"]) != owner
                or str(row["tab_hash"]) != tab
                or float(row["expires_at"]) <= current
            ):
                raise DemoHistoryError("conversation is unavailable")
            sequence = int(
                conn.execute(
                    "SELECT COALESCE(MAX(sequence_number), 0) + 1 AS value FROM demo_messages WHERE conversation_id = ?",
                    (conversation,),
                ).fetchone()["value"]
            )
            try:
                conn.execute(
                    """
                    INSERT INTO demo_messages(
                      message_id, conversation_id, request_id, role,
                      content_ciphertext, content_key_version, model_id,
                      source_verdict, citation_ids_json, sequence_number, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        message,
                        conversation,
                        request,
                        role,
                        ciphertext,
                        self.cipher.key_version,
                        str(model_id)[:160] if model_id else None,
                        str(source_verdict)[:64] if source_verdict else None,
                        json.dumps(citations, ensure_ascii=False),
                        sequence,
                        current,
                        expires,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DemoHistoryError("message already exists") from exc
            conn.execute(
                "UPDATE demo_conversations SET updated_at = ?, expires_at = ? WHERE conversation_id = ?",
                (current, expires, conversation),
            )
            conn.execute(
                "UPDATE demo_messages SET expires_at = ? WHERE conversation_id = ?",
                (expires, conversation),
            )
            inserted = conn.execute(
                "SELECT * FROM demo_messages WHERE message_id = ?", (message,)
            ).fetchone()
        return self._message(inserted, owner, tab)

    def cleanup_expired(self, *, now: float | None = None) -> dict[str, int]:
        current = time.time() if now is None else float(now)
        with self._connect() as conn:
            message_count = int(
                conn.execute(
                    """
                    SELECT COUNT(*) AS value FROM demo_messages
                    WHERE expires_at <= ? OR conversation_id IN (
                      SELECT conversation_id FROM demo_conversations WHERE expires_at <= ?
                    )
                    """,
                    (current, current),
                ).fetchone()["value"]
            )
            conversation_count = int(
                conn.execute(
                    "SELECT COUNT(*) AS value FROM demo_conversations WHERE expires_at <= ?",
                    (current,),
                ).fetchone()["value"]
            )
            conn.execute("DELETE FROM demo_messages WHERE expires_at <= ?", (current,))
            conn.execute("DELETE FROM demo_conversations WHERE expires_at <= ?", (current,))
        return {"conversations": conversation_count, "messages": message_count}

    def _conversation(
        self, row: sqlite3.Row, owner_hash: str, tab_hash: str
    ) -> dict[str, Any]:
        ciphertext = row["title_ciphertext"]
        title = None
        if ciphertext:
            title = self.cipher.decrypt(
                str(ciphertext),
                aad=_title_aad(owner_hash, tab_hash, str(row["conversation_id"])),
            )
        return {
            "conversation_id": str(row["conversation_id"]),
            "title": title,
            "created_at": float(row["created_at"]),
            "updated_at": float(row["updated_at"]),
            "expires_at": float(row["expires_at"]),
        }

    def _message(self, row: sqlite3.Row, owner_hash: str, tab_hash: str) -> dict[str, Any]:
        conversation = str(row["conversation_id"])
        message = str(row["message_id"])
        role = str(row["role"])
        content = self.cipher.decrypt(
            str(row["content_ciphertext"]),
            aad=_message_aad(owner_hash, tab_hash, conversation, message, role),
        )
        return {
            "message_id": message,
            "conversation_id": conversation,
            "request_id": row["request_id"],
            "role": role,
            "content": content,
            "model_id": row["model_id"],
            "source_verdict": row["source_verdict"],
            "citation_ids": json.loads(str(row["citation_ids_json"] or "[]")),
            "sequence_number": int(row["sequence_number"]),
            "created_at": float(row["created_at"]),
            "expires_at": float(row["expires_at"]),
        }


def _scope(owner_hash: str, tab_hash: str) -> tuple[str, str]:
    owner = str(owner_hash).strip()
    tab = str(tab_hash).strip()
    if not owner or len(owner) > 256:
        raise ValueError("owner_hash is required")
    if not tab or len(tab) > 256:
        raise ValueError("tab_hash is required")
    return owner, tab


def _uuid(value: str | UUID, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a UUID") from exc


def _title(value: str | None) -> str | None:
    if value is None:
        return None
    clean = " ".join(str(value).strip().split())
    if not clean or len(clean) > 160:
        raise ValueError("title must contain 1-160 characters")
    return clean


def _times(now: float | None, ttl_seconds: int) -> tuple[float, float]:
    current = time.time() if now is None else float(now)
    return current, _expiry(current, ttl_seconds)


def _expiry(now: float, ttl_seconds: int) -> float:
    ttl = int(ttl_seconds)
    if ttl < 60 or ttl > 31 * 86_400:
        raise ValueError("ttl_seconds must be between 60 seconds and 31 days")
    return now + ttl


def _title_aad(owner: str, tab: str, conversation: str) -> str:
    return f"demo:{owner}:{tab}:{conversation}:title"


def _message_aad(owner: str, tab: str, conversation: str, message: str, role: str) -> str:
    return f"demo:{owner}:{tab}:{conversation}:{message}:{role}"
