"""Backward-compatible SQLite state store for production tests."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_rag.runtime.cache import canonical_json, sha256_text


SCHEMA_VERSION = 1


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


class SQLiteStateStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def migrate(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS request_status_legacy (
                    request_id TEXT PRIMARY KEY,
                    idempotency_key TEXT UNIQUE,
                    query_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL,
                    response_json TEXT,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS quota_counters (
                    scope TEXT NOT NULL,
                    key TEXT NOT NULL,
                    window_start INTEGER NOT NULL,
                    count INTEGER NOT NULL,
                    PRIMARY KEY (scope, key, window_start)
                );
                CREATE TABLE IF NOT EXISTS verified_answer_cache_legacy (
                    cache_key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    source_fingerprint TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                );
                """
            )
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (SCHEMA_VERSION, int(time.time())),
            )

    def begin_request(self, *, request_id: str, query: str, idempotency_key: str | None = None) -> dict[str, Any]:
        now = int(time.time())
        query_sha = sha256_text(query)
        with self.connect() as conn:
            if idempotency_key:
                existing = conn.execute(
                    "SELECT * FROM request_status_legacy WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                if existing is not None:
                    return {"created": False, "request_id": existing["request_id"], "status": existing["status"]}
            conn.execute(
                """
                INSERT INTO request_status_legacy(request_id, idempotency_key, query_sha256, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (request_id, idempotency_key, query_sha, "accepted", now, now),
            )
        return {"created": True, "request_id": request_id, "status": "accepted"}

    def finish_request(self, *, request_id: str, status: str, response: dict[str, Any]) -> None:
        now = int(time.time())
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE request_status_legacy
                SET status = ?, response_json = ?, updated_at = ?
                WHERE request_id = ?
                """,
                (status, canonical_json(response), now, request_id),
            )

    def request_status(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM request_status_legacy WHERE request_id = ?", (request_id,)).fetchone()
        if row is None:
            return None
        response = json.loads(row["response_json"]) if row["response_json"] else None
        return {
            "request_id": row["request_id"],
            "status": row["status"],
            "query_sha256": row["query_sha256"],
            "response": response,
        }

    def increment_quota(
        self,
        *,
        scope: str,
        key: str,
        limit: int,
        window_seconds: int,
        now: int | None = None,
    ) -> QuotaDecision:
        if limit < 1:
            return QuotaDecision(False, 0, limit, window_seconds)
        current = int(time.time() if now is None else now)
        window_start = current - (current % window_seconds)
        with self.connect() as conn:
            row = conn.execute(
                "SELECT count FROM quota_counters WHERE scope = ? AND key = ? AND window_start = ?",
                (scope, key, window_start),
            ).fetchone()
            count = int(row["count"]) if row else 0
            allowed = count < limit
            if allowed:
                count += 1
                conn.execute(
                    """
                    INSERT INTO quota_counters(scope, key, window_start, count)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(scope, key, window_start) DO UPDATE SET count = excluded.count
                    """,
                    (scope, key, window_start, count),
                )
        retry_after = max(0, window_start + window_seconds - current)
        return QuotaDecision(allowed=allowed, count=count, limit=limit, retry_after_seconds=retry_after)

    def get_cached_answer(self, *, cache_key: str, source_fingerprint: str, now: int | None = None) -> dict[str, Any] | None:
        current = int(time.time() if now is None else now)
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT value_json FROM verified_answer_cache_legacy
                WHERE cache_key = ? AND source_fingerprint = ? AND expires_at > ?
                """,
                (cache_key, source_fingerprint, current),
            ).fetchone()
        if row is None:
            return None
        value = json.loads(row["value_json"])
        return value if isinstance(value, dict) else None

    def set_cached_answer(
        self,
        *,
        cache_key: str,
        source_fingerprint: str,
        value: dict[str, Any],
        ttl_seconds: int,
        now: int | None = None,
    ) -> None:
        current = int(time.time() if now is None else now)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO verified_answer_cache_legacy(cache_key, value_json, source_fingerprint, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    value_json = excluded.value_json,
                    source_fingerprint = excluded.source_fingerprint,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (cache_key, canonical_json(value), source_fingerprint, current, current + ttl_seconds),
            )
