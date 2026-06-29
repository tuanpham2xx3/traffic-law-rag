"""Promotion tests for BE-07 retention, audit, and safe persistence."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import time
from pathlib import Path

import pytest

from traffic_rag.storage.sqlite import SQLiteStore, StorageError


def _seed_session_and_request(store: SQLiteStore, *, now: float) -> None:
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=now - 200)
    with store.connect() as connection:
        connection.execute(
            """
            INSERT INTO request_status(
              request_id, session_hash, status, safe_trace_id,
              created_at, updated_at, result_json, error_class
            ) VALUES (?, ?, 'completed', '', ?, ?, '{}', '')
            """,
            ("00000000-0000-4000-8000-000000000001", "session", now - 500, now - 500),
        )
        connection.execute(
            """
            INSERT INTO idempotency(session_hash, idempotency_hash, request_id, created_at)
            VALUES ('session', 'idem', '00000000-0000-4000-8000-000000000001', ?)
            """,
            (now - 500,),
        )
        connection.execute(
            """
            INSERT INTO quota_counters(scope, key, window_start, count)
            VALUES ('session:rpm', 'session', ?, 1)
            """,
            (int(now - 500),),
        )
        connection.execute(
            """
            INSERT INTO verified_answer_cache(
              cache_key, corpus_fingerprint, verifier_version, answer_json,
              created_at, expires_at
            ) VALUES ('cache', 'corpus', 'verifier', '{}', ?, ?)
            """,
            (now - 500, now - 1),
        )
        connection.execute(
            """
            INSERT INTO feedback(
              feedback_id, session_hash, request_id, rating, categories_json,
              comment_redacted, expires_at, created_at
            ) VALUES (
              'feedback', 'session', '00000000-0000-4000-8000-000000000001',
              'like', '[]', NULL, ?, ?
            )
            """,
            (now - 1, now - 500),
        )


def test_cleanup_expired_covers_ttl_owned_tables_in_safe_order(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    now = time.time()
    _seed_session_and_request(store, now=now)
    audit_id = store.record_safe_audit(
        event_code="session_revoked",
        details={"status": "revoked"},
        created_at=now - 500,
    )

    deleted = store.cleanup_expired(
        now=now,
        session_ttl_seconds=60,
        request_result_ttl_seconds=60,
        idempotency_ttl_seconds=60,
        quota_ttl_seconds=60,
        feedback_ttl_seconds=60,
        audit_ttl_seconds=60,
        cache_ttl_seconds=60,
    )

    assert deleted["feedback"] >= 1
    assert deleted["request_status"] == 1
    assert deleted["idempotency"] == 1
    assert deleted["quota_counters"] == 1
    assert deleted["verified_answer_cache"] >= 1
    assert deleted["safe_audit_events"] == 1
    assert deleted["sessions"] == 1
    with store.connect() as connection:
        for table in (
            "sessions",
            "request_status",
            "idempotency",
            "quota_counters",
            "feedback",
            "verified_answer_cache",
        ):
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
        assert (
            connection.execute(
                "SELECT COUNT(*) FROM safe_audit_events WHERE event_id = ?",
                (audit_id,),
            ).fetchone()[0]
            == 0
        )


def test_safe_result_and_audit_allowlists_reject_raw_content_keys(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=time.time() + 60)
    store.set_request_status(
        request_id="request",
        session_hash="session",
        status="processing",
        result={},
    )

    with pytest.raises(StorageError):
        store.transition_request(
            request_id="request",
            from_statuses=("processing",),
            to_status="completed",
            result={"ok": True, "provider_payload": {"secret": "x"}},
        )
    with pytest.raises(StorageError):
        store.record_safe_audit(
            event_code="session_revoked",
            details={"comment": "private user text"},
        )
    with pytest.raises(StorageError):
        store.record_safe_audit(event_code="raw_query_logged", details={})


def test_feedback_upsert_and_audit_store_no_free_text(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=time.time() + 60)
    store.set_request_status(
        request_id="00000000-0000-4000-8000-000000000002",
        session_hash="session",
        status="completed",
        result={"ok": True, "answer": "safe answer"},
    )

    store.upsert_feedback(
        session_hash="session",
        request_id="00000000-0000-4000-8000-000000000002",
        rating="like",
        categories=["helpful"],
        expires_at=time.time() + 3600,
    )
    store.upsert_feedback(
        session_hash="session",
        request_id="00000000-0000-4000-8000-000000000002",
        rating="dislike",
        categories=["incorrect"],
        expires_at=time.time() + 3600,
    )

    with store.connect() as connection:
        rows = connection.execute(
            "SELECT rating, categories_json, comment_redacted FROM feedback"
        ).fetchall()
    assert len(rows) == 1
    assert rows[0]["rating"] == "dislike"
    assert json.loads(rows[0]["categories_json"]) == ["incorrect"]
    assert rows[0]["comment_redacted"] is None


def test_sqlite_private_permissions_and_size_metrics_do_not_expose_paths(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.checkpoint_wal()

    sizes = store.db_file_sizes()

    assert set(sizes) == {"sqlite_bytes", "wal_bytes", "shm_bytes"}
    assert all(isinstance(value, int) and value >= 0 for value in sizes.values())
    if os.name != "nt":
        mode = stat.S_IMODE((tmp_path / "runtime.sqlite3").stat().st_mode)
        assert mode == 0o600
