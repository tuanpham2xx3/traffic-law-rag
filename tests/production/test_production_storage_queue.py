import asyncio
import sqlite3
import time
from pathlib import Path

import pytest

from traffic_rag.queue.service import AdmissionQueue, QueuedRequest, QueueFull, QuotaExceeded, SessionQuota
from traffic_rag.storage.sqlite import SQLiteStore


def test_sqlite_store_migrates_wal_schema_without_raw_content_columns(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    with sqlite3.connect(store.path) as conn:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        columns = {
            column[1]
            for table in tables
            for column in conn.execute(f"PRAGMA table_info({table})")
        }

    assert journal_mode == "wal"
    assert {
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
    }.issubset(tables)
    assert {
        "stage",
        "stage_updated_at",
        "queue_position",
        "estimated_wait_seconds",
    }.issubset(columns)
    assert not {"raw_query", "raw_prompt", "raw_answer", "gemini_key", "chat_history"} & columns


def test_request_progress_stage_is_separate_from_lifecycle_status(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session-hash", csrf_hash="csrf-hash", expires_at=time.time() + 60)
    request_id, created = store.claim_request_for_active_session(
        session_hash="session-hash",
        idempotency_hash="idem",
        request_id="request-1",
    )
    assert created

    assert store.update_request_stage(
        request_id=request_id,
        from_statuses=("accepted",),
        stage="queued",
        queue_position=2,
        estimated_wait_seconds=5,
    )
    queued = store.get_request_status(request_id)
    assert queued is not None
    assert queued["status"] == "accepted"
    assert queued["stage"] == "queued"
    assert queued["queue"] == {"position": 2, "estimated_wait_seconds": 5}

    assert store.transition_request(
        request_id=request_id,
        from_statuses=("accepted",),
        to_status="processing",
    )
    assert store.update_request_stage(
        request_id=request_id,
        from_statuses=("processing",),
        stage="generating",
    )
    processing = store.get_request_status(request_id)
    assert processing is not None
    assert processing["status"] == "processing"
    assert processing["stage"] == "generating"


def test_sqlite_idempotency_and_cache_are_stable(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session-hash", csrf_hash="csrf-hash", expires_at=time.time() + 60)

    first = store.remember_idempotency(session_hash="session-hash", idempotency_hash="same", request_id="request-1")
    second = store.remember_idempotency(session_hash="session-hash", idempotency_hash="same", request_id="request-2")
    store.cache_verified_answer(
        cache_key="cache",
        corpus_fingerprint="fp",
        verifier_version="v1",
        answer={"answer": "ok"},
        expires_at=time.time() + 60,
    )

    assert first == "request-1"
    assert second == "request-1"
    assert store.get_cached_answer(cache_key="cache", corpus_fingerprint="fp", verifier_version="v1") == {"answer": "ok"}
    assert store.get_cached_answer(cache_key="cache", corpus_fingerprint="other", verifier_version="v1") is None


def test_admission_queue_is_bounded() -> None:
    async def scenario() -> None:
        queue = AdmissionQueue(capacity=1, max_wait_seconds=20)
        await queue.admit(QueuedRequest(request_id="r1", session_hash="s", payload={}, created_at=0))

        with pytest.raises(QueueFull):
            await queue.admit(QueuedRequest(request_id="r2", session_hash="s", payload={}, created_at=0))

        item = await queue.next()
        assert item.request_id == "r1"

    asyncio.run(scenario())


def test_cancelled_queue_item_releases_capacity_immediately() -> None:
    async def scenario() -> None:
        queue = AdmissionQueue(capacity=1, max_wait_seconds=10)
        await queue.admit(QueuedRequest(request_id="r1", session_hash="s", payload={}, created_at=0))

        queue.cancel("r1")
        await queue.admit(QueuedRequest(request_id="r2", session_hash="s", payload={}, created_at=0))

        assert queue.depth == 1
        assert (await queue.next()).request_id == "r2"

    asyncio.run(scenario())


def _unused_async_marker_removed() -> None:
    """Regression marker: queue async behavior is exercised through asyncio.run."""


async def _legacy_admission_queue_example() -> None:
    queue = AdmissionQueue(capacity=1, max_wait_seconds=20)
    await queue.admit(QueuedRequest(request_id="r1", session_hash="s", payload={}, created_at=0))

    with pytest.raises(QueueFull):
        await queue.admit(QueuedRequest(request_id="r2", session_hash="s", payload={}, created_at=0))

    item = await queue.next()
    assert item.request_id == "r1"


def test_session_quota_fails_closed_at_limits() -> None:
    quota = SessionQuota(rpm_limit=1, daily_limit=2)
    quota.check_and_increment()

    with pytest.raises(QuotaExceeded):
        quota.check_and_increment()
