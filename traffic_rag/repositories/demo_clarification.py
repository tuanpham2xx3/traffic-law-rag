"""Encrypted owner-scoped SQLite clarification persistence for the public demo."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable
from uuid import UUID

from traffic_rag.repositories.clarification import ClarificationConflict, ClarificationRecord
from traffic_rag.security.content_encryption import ContentCipher
from traffic_rag.storage.sqlite import StorageError


OWNER_RE = re.compile(r"^[0-9a-f]{64}$")
DEMO_CLARIFICATION_SCHEMA_VERSION = 1
_OPEN_STATUSES = ("pending", "ready")
_RF15_INTENT = "rf15_leaf_v1"
_RF15_CASE_SLOT = "__rf15_case_id"
_RF15_ISSUE_SLOT = "__rf15_issue_id"


def _uuid(value: str | UUID, field_name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a UUID") from exc


def _owner(value: str | UUID) -> str:
    rendered = str(value)
    if not OWNER_RE.fullmatch(rendered):
        raise ValueError("demo owner must be a domain-separated HMAC")
    return rendered


def _bounded(value: str, field_name: str, limit: int = 128) -> str:
    rendered = str(value).strip()
    if not rendered or len(rendered) > limit:
        raise ValueError(f"{field_name} must contain 1-{limit} characters")
    return rendered


def _missing_slots(values: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    if len(values) > 16:
        raise ValueError("missing_slots must contain at most 16 values")
    slots = tuple(_bounded(value, "missing_slot") for value in values)
    if len(set(slots)) != len(slots):
        raise ValueError("missing_slots must not contain duplicates")
    return slots


def _conflict(message: str, *, code: str) -> ClarificationConflict:
    return ClarificationConflict(message, status_code=409, error_code=code)


@dataclass
class DemoClarificationRepository:
    """SQLite implementation of the existing clarification repository contract.

    Caller-provided slot envelopes use the same AAD as the production API.  The
    repository decrypts them only to validate structure and derive one-way RF15
    case/issue scope hashes; plaintext slot values are never written to SQLite.
    """

    path: Path | str
    cipher: ContentCipher
    ttl_seconds: int = 1_800
    max_rounds: int = 3
    clock: Callable[[], float] = field(default=time.time, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if not 60 <= int(self.ttl_seconds) <= 86_400:
            raise ValueError("demo clarification TTL must be between 60 and 86400 seconds")
        if not 1 <= int(self.max_rounds) <= 20:
            raise ValueError("demo clarification max rounds must be between 1 and 20")
        self.ttl_seconds = int(self.ttl_seconds)
        self.max_rounds = int(self.max_rounds)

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
        """Apply an additive schema that older demo releases can safely ignore."""

        try:
            with self.connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS demo_clarification_schema_migrations (
                      version INTEGER PRIMARY KEY,
                      applied_at REAL NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS demo_pending_clarifications (
                      clarification_id TEXT PRIMARY KEY,
                      owner_hash TEXT NOT NULL,
                      conversation_id TEXT NOT NULL,
                      original_message_id TEXT NOT NULL,
                      final_request_id TEXT,
                      intent TEXT NOT NULL,
                      intent_catalog_version TEXT NOT NULL,
                      collected_slots_ciphertext TEXT NOT NULL,
                      collected_slots_key_version INTEGER NOT NULL,
                      missing_slots_json TEXT NOT NULL,
                      current_slot TEXT,
                      round_count INTEGER NOT NULL CHECK(round_count BETWEEN 1 AND 20),
                      status TEXT NOT NULL CHECK(
                        status IN (
                          'pending', 'ready', 'completed', 'cancelled',
                          'expired', 'superseded'
                        )
                      ),
                      version INTEGER NOT NULL CHECK(version >= 1),
                      case_scope_hash TEXT,
                      issue_scope_hash TEXT,
                      created_at REAL NOT NULL,
                      updated_at REAL NOT NULL,
                      expires_at REAL NOT NULL,
                      completed_at REAL,
                      cancelled_at REAL,
                      expired_at REAL,
                      superseded_at REAL,
                      superseded_by_id TEXT
                    );
                    CREATE UNIQUE INDEX IF NOT EXISTS
                      idx_demo_clarification_one_open_conversation
                      ON demo_pending_clarifications(owner_hash, conversation_id)
                      WHERE status IN ('pending', 'ready');
                    CREATE INDEX IF NOT EXISTS idx_demo_clarification_owner_status
                      ON demo_pending_clarifications(
                        owner_hash, conversation_id, status, updated_at DESC
                      );
                    CREATE INDEX IF NOT EXISTS idx_demo_clarification_expiry
                      ON demo_pending_clarifications(status, expires_at);
                    CREATE INDEX IF NOT EXISTS idx_demo_clarification_leaf_scope
                      ON demo_pending_clarifications(
                        owner_hash, conversation_id, case_scope_hash, issue_scope_hash
                      );
                    """
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO demo_clarification_schema_migrations(
                      version, applied_at
                    ) VALUES (?, ?)
                    """,
                    (DEMO_CLARIFICATION_SCHEMA_VERSION, self.clock()),
                )
        except sqlite3.Error as exc:
            raise StorageError("demo clarification migration failed") from exc

    def _aad(self, *, owner_hash: str, conversation_id: str, clarification_id: str) -> str:
        return (
            f"{owner_hash}:{conversation_id}:{clarification_id}:"
            "clarification_slots"
        )

    def _slot_payload(
        self,
        *,
        owner_hash: str,
        conversation_id: str,
        clarification_id: str,
        envelope: str,
        key_version: int,
        stored: bool = False,
    ) -> dict[str, str]:
        error_type = StorageError if stored else ValueError
        if not envelope or len(envelope) > 131_072:
            raise error_type("clarification slot ciphertext is invalid")
        if int(key_version) != self.cipher.key_version:
            raise error_type("clarification slot key version is unavailable")
        try:
            plaintext = self.cipher.decrypt(
                envelope,
                aad=self._aad(
                    owner_hash=owner_hash,
                    conversation_id=conversation_id,
                    clarification_id=clarification_id,
                ),
            )
            decoded = json.loads(plaintext)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise error_type("clarification slots could not be decrypted") from exc
        if not isinstance(decoded, dict) or len(decoded) > 64:
            raise error_type("clarification slot payload is invalid")
        payload: dict[str, str] = {}
        for key, value in decoded.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise error_type("clarification slot payload is invalid")
            if not key or len(key) > 128 or len(value) > 4_096:
                raise error_type("clarification slot payload is invalid")
            payload[key] = value
        return payload

    @staticmethod
    def _scope_hash(
        *,
        owner_hash: str,
        conversation_id: str,
        scope: str,
        value: str,
    ) -> str:
        material = (
            f"demo-clarification-scope:v1:{scope}:{owner_hash}:"
            f"{conversation_id}:{value}"
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def _leaf_scope(
        self,
        *,
        owner_hash: str,
        conversation_id: str,
        intent: str,
        payload: dict[str, str],
    ) -> tuple[str | None, str | None]:
        case_id = payload.get(_RF15_CASE_SLOT, "").strip()
        issue_id = payload.get(_RF15_ISSUE_SLOT, "").strip()
        if bool(case_id) != bool(issue_id):
            raise ValueError("RF15 case and issue scope must be supplied together")
        if intent == _RF15_INTENT and not case_id:
            raise ValueError("RF15 clarification requires case and issue scope")
        if not case_id:
            return None, None
        if len(case_id) > 128 or len(issue_id) > 128:
            raise ValueError("RF15 case and issue scope is invalid")
        return (
            self._scope_hash(
                owner_hash=owner_hash,
                conversation_id=conversation_id,
                scope="case",
                value=case_id,
            ),
            self._scope_hash(
                owner_hash=owner_hash,
                conversation_id=conversation_id,
                scope="issue",
                value=issue_id,
            ),
        )

    def _validate_state(
        self,
        *,
        missing_slots: tuple[str, ...] | list[str],
        current_slot: str | None,
        round_count: int,
    ) -> tuple[tuple[str, ...], str | None, int]:
        slots = _missing_slots(missing_slots)
        current = None if current_slot is None else _bounded(current_slot, "current_slot")
        rounds = int(round_count)
        if not 1 <= rounds <= self.max_rounds:
            raise ValueError(
                f"clarification round_count must be between 1 and {self.max_rounds}"
            )
        if slots and current not in slots:
            raise ValueError("current_slot must identify one of the missing slots")
        if not slots and current is not None:
            raise ValueError("current_slot must be empty when no slots are missing")
        return slots, current, rounds

    def _record(self, row: sqlite3.Row) -> ClarificationRecord:
        owner_hash = str(row["owner_hash"])
        conversation_id = str(row["conversation_id"])
        clarification_id = str(row["clarification_id"])
        self._slot_payload(
            owner_hash=owner_hash,
            conversation_id=conversation_id,
            clarification_id=clarification_id,
            envelope=str(row["collected_slots_ciphertext"]),
            key_version=int(row["collected_slots_key_version"]),
            stored=True,
        )
        try:
            raw_missing = json.loads(str(row["missing_slots_json"]))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise StorageError("demo clarification record is corrupt") from exc
        if not isinstance(raw_missing, list) or any(
            not isinstance(value, str) for value in raw_missing
        ):
            raise StorageError("demo clarification record is corrupt")
        return ClarificationRecord(
            clarification_id=clarification_id,
            user_id=owner_hash,
            conversation_id=conversation_id,
            original_message_id=str(row["original_message_id"]),
            intent=str(row["intent"]),
            intent_catalog_version=str(row["intent_catalog_version"]),
            collected_slots_ciphertext=str(row["collected_slots_ciphertext"]),
            collected_slots_key_version=int(row["collected_slots_key_version"]),
            missing_slots=tuple(raw_missing),
            current_slot=(
                None if row["current_slot"] is None else str(row["current_slot"])
            ),
            round_count=int(row["round_count"]),
            status=str(row["status"]),
            version=int(row["version"]),
            final_request_id=(
                None
                if row["final_request_id"] is None
                else str(row["final_request_id"])
            ),
        )

    @staticmethod
    def _expire_open_rows(conn: sqlite3.Connection, *, now: float) -> int:
        cursor = conn.execute(
            """
            UPDATE demo_pending_clarifications
               SET status = 'expired',
                   expired_at = ?,
                   updated_at = ?,
                   version = version + 1
             WHERE status IN ('pending', 'ready')
               AND expires_at <= ?
            """,
            (now, now, now),
        )
        return max(0, cursor.rowcount)

    async def get_active_pending(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        case_id: str | None = None,
        issue_id: str | None = None,
    ) -> ClarificationRecord | None:
        """Return the resumable pending state, optionally pinned to one RF15 leaf."""

        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        if bool(case_id) != bool(issue_id):
            raise ValueError("case_id and issue_id must be supplied together")
        params: list[Any] = [owner_hash, conversation]
        scope_predicate = ""
        if case_id and issue_id:
            scope_predicate = (
                " AND case_scope_hash = ? AND issue_scope_hash = ?"
            )
            params.extend(
                [
                    self._scope_hash(
                        owner_hash=owner_hash,
                        conversation_id=conversation,
                        scope="case",
                        value=_bounded(case_id, "case_id"),
                    ),
                    self._scope_hash(
                        owner_hash=owner_hash,
                        conversation_id=conversation,
                        scope="issue",
                        value=_bounded(issue_id, "issue_id"),
                    ),
                ]
            )
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._expire_open_rows(conn, now=self.clock())
                row = conn.execute(
                    f"""
                    SELECT *
                      FROM demo_pending_clarifications
                     WHERE owner_hash = ?
                       AND conversation_id = ?
                       AND status = 'pending'
                       {scope_predicate}
                     ORDER BY updated_at DESC, clarification_id DESC
                     LIMIT 1
                    """,
                    params,
                ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        return self._record(row) if row is not None else None

    async def resume_pending(
        self,
        *,
        user_id: str | UUID,
        conversation_id: str | UUID,
        case_id: str | None = None,
        issue_id: str | None = None,
    ) -> ClarificationRecord | None:
        return await self.get_active_pending(
            user_id=user_id,
            conversation_id=conversation_id,
            case_id=case_id,
            issue_id=issue_id,
        )

    async def get_record(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
    ) -> ClarificationRecord | None:
        """Fetch one record without weakening owner/conversation isolation."""

        clarification = _uuid(clarification_id, "clarification_id")
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        try:
            with self.connect() as conn:
                row = conn.execute(
                    """
                    SELECT *
                      FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                       AND owner_hash = ?
                       AND conversation_id = ?
                    """,
                    (clarification, owner_hash, conversation),
                ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        return self._record(row) if row is not None else None

    async def create_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        original_message_id: str | UUID,
        intent: str,
        intent_catalog_version: str,
        collected_slots_ciphertext: str,
        collected_slots_key_version: int,
        missing_slots: tuple[str, ...],
        current_slot: str,
        round_count: int,
        expires_in_seconds: int | None = None,
    ) -> ClarificationRecord:
        clarification = _uuid(clarification_id, "clarification_id")
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        original_message = _uuid(original_message_id, "original_message_id")
        clean_intent = _bounded(intent, "intent")
        catalog_version = _bounded(intent_catalog_version, "intent_catalog_version")
        slots, current, rounds = self._validate_state(
            missing_slots=missing_slots,
            current_slot=current_slot,
            round_count=round_count,
        )
        if not slots:
            raise ValueError("a pending clarification must have at least one missing slot")
        payload = self._slot_payload(
            owner_hash=owner_hash,
            conversation_id=conversation,
            clarification_id=clarification,
            envelope=collected_slots_ciphertext,
            key_version=collected_slots_key_version,
        )
        case_scope_hash, issue_scope_hash = self._leaf_scope(
            owner_hash=owner_hash,
            conversation_id=conversation,
            intent=clean_intent,
            payload=payload,
        )
        ttl = (
            self.ttl_seconds
            if expires_in_seconds is None
            else min(86_400, max(60, int(expires_in_seconds)))
        )
        now = self.clock()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._expire_open_rows(conn, now=now)
                existing = conn.execute(
                    """
                    SELECT *
                      FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                    """,
                    (clarification,),
                ).fetchone()
                if existing is not None:
                    if (
                        str(existing["owner_hash"]) != owner_hash
                        or str(existing["conversation_id"]) != conversation
                    ):
                        raise _conflict(
                            "clarification ID is already in use",
                            code="clarification_id_conflict",
                        )
                    if str(existing["status"]) in _OPEN_STATUSES:
                        return self._record(existing)
                    raise _conflict(
                        "clarification is no longer active",
                        code="clarification_not_pending",
                    )

                conn.execute(
                    """
                    UPDATE demo_pending_clarifications
                       SET status = 'superseded',
                           superseded_at = ?,
                           superseded_by_id = ?,
                           updated_at = ?,
                           version = version + 1
                     WHERE owner_hash = ?
                       AND conversation_id = ?
                       AND status IN ('pending', 'ready')
                    """,
                    (now, clarification, now, owner_hash, conversation),
                )
                conn.execute(
                    """
                    INSERT INTO demo_pending_clarifications(
                      clarification_id, owner_hash, conversation_id,
                      original_message_id, intent, intent_catalog_version,
                      collected_slots_ciphertext, collected_slots_key_version,
                      missing_slots_json, current_slot, round_count, status,
                      version, case_scope_hash, issue_scope_hash,
                      created_at, updated_at, expires_at
                    ) VALUES (
                      ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending',
                      1, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        clarification,
                        owner_hash,
                        conversation,
                        original_message,
                        clean_intent,
                        catalog_version,
                        collected_slots_ciphertext,
                        int(collected_slots_key_version),
                        json.dumps(slots, ensure_ascii=False),
                        current,
                        rounds,
                        case_scope_hash,
                        issue_scope_hash,
                        now,
                        now,
                        now + ttl,
                    ),
                )
                row = conn.execute(
                    """
                    SELECT * FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                    """,
                    (clarification,),
                ).fetchone()
        except ClarificationConflict:
            raise
        except sqlite3.IntegrityError as exc:
            raise _conflict(
                "clarification create conflicted",
                code="clarification_create_conflict",
            ) from exc
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        if row is None:
            raise StorageError("demo clarification create failed")
        return self._record(row)

    async def update_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        expected_version: int,
        collected_slots_ciphertext: str,
        collected_slots_key_version: int,
        missing_slots: tuple[str, ...],
        current_slot: str | None,
        round_count: int,
    ) -> ClarificationRecord:
        clarification = _uuid(clarification_id, "clarification_id")
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        slots, current, rounds = self._validate_state(
            missing_slots=missing_slots,
            current_slot=current_slot,
            round_count=round_count,
        )
        payload = self._slot_payload(
            owner_hash=owner_hash,
            conversation_id=conversation,
            clarification_id=clarification,
            envelope=collected_slots_ciphertext,
            key_version=collected_slots_key_version,
        )
        now = self.clock()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._expire_open_rows(conn, now=now)
                existing = conn.execute(
                    """
                    SELECT * FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                       AND owner_hash = ?
                       AND conversation_id = ?
                       AND status = 'pending'
                       AND version = ?
                    """,
                    (
                        clarification,
                        owner_hash,
                        conversation,
                        max(1, int(expected_version)),
                    ),
                ).fetchone()
                if existing is None:
                    raise _conflict(
                        "clarification version or owner conflict",
                        code="clarification_version_conflict",
                    )
                if rounds < int(existing["round_count"]):
                    raise _conflict(
                        "clarification round_count cannot move backwards",
                        code="clarification_round_conflict",
                    )
                case_scope_hash, issue_scope_hash = self._leaf_scope(
                    owner_hash=owner_hash,
                    conversation_id=conversation,
                    intent=str(existing["intent"]),
                    payload=payload,
                )
                if (
                    case_scope_hash != existing["case_scope_hash"]
                    or issue_scope_hash != existing["issue_scope_hash"]
                ):
                    raise _conflict(
                        "clarification leaf scope cannot change",
                        code="clarification_leaf_conflict",
                    )
                status = "ready" if not slots else "pending"
                conn.execute(
                    """
                    UPDATE demo_pending_clarifications
                       SET collected_slots_ciphertext = ?,
                           collected_slots_key_version = ?,
                           missing_slots_json = ?,
                           current_slot = ?,
                           round_count = ?,
                           status = ?,
                           version = version + 1,
                           updated_at = ?
                     WHERE clarification_id = ?
                       AND owner_hash = ?
                       AND conversation_id = ?
                       AND status = 'pending'
                       AND version = ?
                    """,
                    (
                        collected_slots_ciphertext,
                        int(collected_slots_key_version),
                        json.dumps(slots, ensure_ascii=False),
                        current,
                        rounds,
                        status,
                        now,
                        clarification,
                        owner_hash,
                        conversation,
                        max(1, int(expected_version)),
                    ),
                )
                row = conn.execute(
                    """
                    SELECT * FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                    """,
                    (clarification,),
                ).fetchone()
        except ClarificationConflict:
            raise
        except sqlite3.IntegrityError as exc:
            raise _conflict(
                "clarification update conflicted",
                code="clarification_update_conflict",
            ) from exc
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        if row is None:
            raise StorageError("demo clarification update failed")
        return self._record(row)

    async def complete_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        final_request_id: str | UUID,
    ) -> ClarificationRecord:
        clarification = _uuid(clarification_id, "clarification_id")
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        final_request = _uuid(final_request_id, "final_request_id")
        now = self.clock()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._expire_open_rows(conn, now=now)
                cursor = conn.execute(
                    """
                    UPDATE demo_pending_clarifications
                       SET status = 'completed',
                           final_request_id = ?,
                           completed_at = ?,
                           updated_at = ?,
                           version = version + 1
                     WHERE clarification_id = ?
                       AND owner_hash = ?
                       AND conversation_id = ?
                       AND status = 'ready'
                    """,
                    (
                        final_request,
                        now,
                        now,
                        clarification,
                        owner_hash,
                        conversation,
                    ),
                )
                if cursor.rowcount != 1:
                    raise _conflict(
                        "clarification is not ready",
                        code="clarification_not_ready",
                    )
                row = conn.execute(
                    """
                    SELECT * FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                    """,
                    (clarification,),
                ).fetchone()
        except ClarificationConflict:
            raise
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        if row is None:
            raise StorageError("demo clarification completion failed")
        return self._record(row)

    async def cancel_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
    ) -> ClarificationRecord:
        return await self._close_open(
            clarification_id=clarification_id,
            user_id=user_id,
            conversation_id=conversation_id,
            status="cancelled",
        )

    async def supersede_pending(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        superseded_by_id: str | UUID | None = None,
    ) -> ClarificationRecord:
        return await self._close_open(
            clarification_id=clarification_id,
            user_id=user_id,
            conversation_id=conversation_id,
            status="superseded",
            superseded_by_id=superseded_by_id,
        )

    async def _close_open(
        self,
        *,
        clarification_id: str | UUID,
        user_id: str | UUID,
        conversation_id: str | UUID,
        status: str,
        superseded_by_id: str | UUID | None = None,
    ) -> ClarificationRecord:
        clarification = _uuid(clarification_id, "clarification_id")
        owner_hash = _owner(user_id)
        conversation = _uuid(conversation_id, "conversation_id")
        replacement = (
            None
            if superseded_by_id is None
            else _uuid(superseded_by_id, "superseded_by_id")
        )
        now = self.clock()
        timestamp_column = (
            "cancelled_at" if status == "cancelled" else "superseded_at"
        )
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                self._expire_open_rows(conn, now=now)
                cursor = conn.execute(
                    f"""
                    UPDATE demo_pending_clarifications
                       SET status = ?,
                           {timestamp_column} = ?,
                           superseded_by_id = ?,
                           updated_at = ?,
                           version = version + 1
                     WHERE clarification_id = ?
                       AND owner_hash = ?
                       AND conversation_id = ?
                       AND status IN ('pending', 'ready')
                    """,
                    (
                        status,
                        now,
                        replacement,
                        now,
                        clarification,
                        owner_hash,
                        conversation,
                    ),
                )
                if cursor.rowcount != 1:
                    raise _conflict(
                        "clarification is not active",
                        code="clarification_not_pending",
                    )
                row = conn.execute(
                    """
                    SELECT * FROM demo_pending_clarifications
                     WHERE clarification_id = ?
                    """,
                    (clarification,),
                ).fetchone()
        except ClarificationConflict:
            raise
        except sqlite3.Error as exc:
            raise StorageError("demo clarification unavailable") from exc
        if row is None:
            raise StorageError("demo clarification close failed")
        return self._record(row)

    async def expire_pending(self, *, max_age_seconds: int | None = None) -> int:
        max_age = (
            self.ttl_seconds
            if max_age_seconds is None
            else max(60, int(max_age_seconds))
        )
        now = self.clock()
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                cursor = conn.execute(
                    """
                    UPDATE demo_pending_clarifications
                       SET status = 'expired',
                           expired_at = ?,
                           updated_at = ?,
                           version = version + 1
                     WHERE status IN ('pending', 'ready')
                       AND (expires_at <= ? OR created_at <= ?)
                    """,
                    (now, now, now, now - max_age),
                )
        except sqlite3.Error as exc:
            raise StorageError("demo clarification expiry failed") from exc
        return max(0, cursor.rowcount)
