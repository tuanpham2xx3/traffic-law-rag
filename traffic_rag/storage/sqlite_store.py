"""SQLite WAL schema bootstrap for the production runtime."""

from __future__ import annotations

import sqlite3
from pathlib import Path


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


class SQLiteStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=5000")
        return connection

    def migrate(self) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_hash TEXT PRIMARY KEY,
                    csrf_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS request_status (
                    request_id TEXT PRIMARY KEY,
                    session_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    safe_trace_id TEXT,
                    error_class TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS idempotency (
                    session_hash TEXT NOT NULL,
                    idempotency_hash TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (session_hash, idempotency_hash)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS project_quota_counters (
                    project_key_id TEXT NOT NULL,
                    quota_date TEXT NOT NULL,
                    rpm_window TEXT NOT NULL,
                    rpm_count INTEGER NOT NULL DEFAULT 0,
                    daily_count INTEGER NOT NULL DEFAULT 0,
                    cooldown_until TEXT,
                    PRIMARY KEY (project_key_id, quota_date, rpm_window)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS session_quota_counters (
                    session_hash TEXT NOT NULL,
                    quota_date TEXT NOT NULL,
                    rpm_window TEXT NOT NULL,
                    rpm_count INTEGER NOT NULL DEFAULT 0,
                    daily_count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (session_hash, quota_date, rpm_window)
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS verified_answer_cache (
                    cache_key_sha256 TEXT PRIMARY KEY,
                    corpus_fingerprint TEXT NOT NULL,
                    verifier_version TEXT NOT NULL,
                    answer_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    expires_at TEXT
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    feedback_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    session_hash TEXT NOT NULL,
                    rating TEXT NOT NULL,
                    categories_json TEXT NOT NULL,
                    comment_ciphertext TEXT,
                    content_expires_at TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS safe_audit_events (
                    event_id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    actor_hash TEXT,
                    safe_payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_state (
                    fingerprint TEXT PRIMARY KEY,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    last_sent_at TEXT,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS rollout_state (
                    rollout_id TEXT PRIMARY KEY,
                    state TEXT NOT NULL,
                    traffic_percent INTEGER NOT NULL DEFAULT 0,
                    config_fingerprint TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.execute("INSERT OR IGNORE INTO schema_migrations(version) VALUES (?)", ("phase10-production-schema-v1",))

    def table_names(self) -> set[str]:
        with self.connect() as connection:
            rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {str(row[0]) for row in rows}

