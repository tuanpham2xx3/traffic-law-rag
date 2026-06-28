"""SQLite WAL storage for safe production state."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
FORBIDDEN_CONTENT_COLUMNS = {"raw_query", "raw_prompt", "raw_answer", "gemini_key", "chat_history"}
REQUIRED_TABLES = (
    "sessions",
    "request_status",
    "idempotency",
    "project_quota_counters",
    "session_quota_counters",
    "verified_answer_cache",
    "feedback",
    "safe_audit_events",
    "alert_state",
    "rollout_state",
)


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA busy_timeout=5000;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY,
  applied_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  session_hash TEXT PRIMARY KEY,
  csrf_hash TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL,
  revoked_at REAL,
  request_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS request_status (
  request_id TEXT PRIMARY KEY,
  session_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  safe_trace_id TEXT,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  result_json TEXT,
  error_class TEXT
);

CREATE TABLE IF NOT EXISTS idempotency (
  session_hash TEXT NOT NULL,
  idempotency_hash TEXT NOT NULL,
  request_id TEXT NOT NULL,
  created_at REAL NOT NULL,
  PRIMARY KEY(session_hash, idempotency_hash)
);

CREATE TABLE IF NOT EXISTS project_quota_counters (
  project_id TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  rpm_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(project_id, window_start)
);

CREATE TABLE IF NOT EXISTS session_quota_counters (
  session_hash TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  rpm_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(session_hash, window_start)
);

CREATE TABLE IF NOT EXISTS verified_answer_cache (
  cache_key TEXT PRIMARY KEY,
  corpus_fingerprint TEXT NOT NULL,
  verifier_version TEXT NOT NULL,
  answer_json TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS feedback (
  feedback_id TEXT PRIMARY KEY,
  session_hash TEXT NOT NULL,
  request_id TEXT NOT NULL,
  rating INTEGER NOT NULL,
  categories_json TEXT NOT NULL,
  comment_redacted TEXT,
  expires_at REAL NOT NULL,
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS safe_audit_events (
  event_id TEXT PRIMARY KEY,
  event_code TEXT NOT NULL,
  actor_hash TEXT,
  safe_trace_id TEXT,
  details_json TEXT NOT NULL,
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_state (
  fingerprint TEXT PRIMARY KEY,
  level TEXT NOT NULL,
  last_sent_at REAL NOT NULL,
  resolved_at REAL
);

CREATE TABLE IF NOT EXISTS rollout_state (
  name TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at REAL NOT NULL
);
"""


class StorageError(RuntimeError):
    pass


@dataclass
class SQLiteStore:
    path: Path

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def migrate(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            _assert_no_forbidden_columns(conn)
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                (SCHEMA_VERSION, time.time()),
            )

    def table_names(self) -> set[str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        return {str(row["name"]) for row in rows}

    def create_session(self, *, session_hash: str, csrf_hash: str, expires_at: float) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions(session_hash, csrf_hash, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (session_hash, csrf_hash, time.time(), expires_at),
            )

    def get_session(self, session_hash: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_hash = ?", (session_hash,)).fetchone()
        return dict(row) if row else None

    def remember_idempotency(self, *, session_hash: str, idempotency_hash: str, request_id: str) -> str:
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT request_id FROM idempotency WHERE session_hash = ? AND idempotency_hash = ?",
                (session_hash, idempotency_hash),
            ).fetchone()
            if existing:
                return str(existing["request_id"])
            conn.execute(
                "INSERT INTO idempotency(session_hash, idempotency_hash, request_id, created_at) VALUES (?, ?, ?, ?)",
                (session_hash, idempotency_hash, request_id, time.time()),
            )
            return request_id

    def set_request_status(
        self,
        *,
        request_id: str,
        session_hash: str,
        status: str,
        safe_trace_id: str = "",
        result: dict[str, Any] | None = None,
        error_class: str = "",
    ) -> None:
        now = time.time()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO request_status(request_id, session_hash, status, safe_trace_id, created_at, updated_at, result_json, error_class)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                  status=excluded.status,
                  safe_trace_id=excluded.safe_trace_id,
                  updated_at=excluded.updated_at,
                  result_json=excluded.result_json,
                  error_class=excluded.error_class
                """,
                (
                    request_id,
                    session_hash,
                    status,
                    safe_trace_id,
                    now,
                    now,
                    json.dumps(result or {}, ensure_ascii=False, sort_keys=True),
                    error_class,
                ),
            )

    def get_request_status(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM request_status WHERE request_id = ?", (request_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        data["result"] = json.loads(data.pop("result_json") or "{}")
        return data

    def cache_verified_answer(self, *, cache_key: str, corpus_fingerprint: str, verifier_version: str, answer: dict[str, Any], expires_at: float) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verified_answer_cache(cache_key, corpus_fingerprint, verifier_version, answer_json, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cache_key, corpus_fingerprint, verifier_version, json.dumps(answer, ensure_ascii=False, sort_keys=True), time.time(), expires_at),
            )

    def get_cached_answer(self, *, cache_key: str, corpus_fingerprint: str, verifier_version: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT answer_json FROM verified_answer_cache
                WHERE cache_key = ? AND corpus_fingerprint = ? AND verifier_version = ? AND expires_at > ?
                """,
                (cache_key, corpus_fingerprint, verifier_version, time.time()),
            ).fetchone()
        return json.loads(row["answer_json"]) if row else None


def _assert_no_forbidden_columns(conn: sqlite3.Connection) -> None:
    for table_row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        table = str(table_row["name"])
        for column in conn.execute(f"PRAGMA table_info({table})"):
            if str(column["name"]) in FORBIDDEN_CONTENT_COLUMNS:
                raise StorageError(f"forbidden raw-content column in SQLite schema: {table}.{column['name']}")
