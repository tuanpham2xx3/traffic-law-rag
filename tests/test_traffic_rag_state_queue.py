import pytest

from traffic_rag.queue import BoundedPriorityQueue, QueueFull
from traffic_rag.state import SQLiteStateStore


def test_sqlite_store_migrates_wal_and_persists_request_status(tmp_path):
    store = SQLiteStateStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    first = store.begin_request(request_id="req-1", query="raw query", idempotency_key="idem-1")
    replay = store.begin_request(request_id="req-2", query="raw query", idempotency_key="idem-1")
    store.finish_request(request_id="req-1", status="completed", response={"ok": True, "answer": "safe"})

    status = store.request_status("req-1")
    with store.connect() as conn:
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

    assert first["created"] is True
    assert replay == {"created": False, "request_id": "req-1", "status": "accepted"}
    assert status["status"] == "completed"
    assert status["response"] == {"ok": True, "answer": "safe"}
    assert journal_mode == "wal"


def test_sqlite_store_quota_and_verified_answer_cache(tmp_path):
    store = SQLiteStateStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    first = store.increment_quota(scope="global", key="all", limit=1, window_seconds=60, now=120)
    second = store.increment_quota(scope="global", key="all", limit=1, window_seconds=60, now=121)
    store.set_cached_answer(
        cache_key="cache",
        source_fingerprint="fingerprint",
        value={"ok": True, "answer": "verified"},
        ttl_seconds=30,
        now=200,
    )

    assert first.allowed is True
    assert second.allowed is False
    assert second.retry_after_seconds == 59
    assert store.get_cached_answer(cache_key="cache", source_fingerprint="fingerprint", now=201)["answer"] == "verified"
    assert store.get_cached_answer(cache_key="cache", source_fingerprint="other", now=201) is None
    assert store.get_cached_answer(cache_key="cache", source_fingerprint="fingerprint", now=231) is None


@pytest.mark.asyncio
async def test_bounded_priority_queue_rejects_over_capacity_and_hides_raw_payload():
    queue = BoundedPriorityQueue(capacity=1)

    await queue.put(request_id="req-low", query_sha256="hash-low", payload={"query": "raw"}, priority=100)
    with pytest.raises(QueueFull):
        await queue.put(request_id="req-high", query_sha256="hash-high", payload={"query": "raw"}, priority=1)

    snapshot = queue.safe_snapshot()
    work = await queue.get()

    assert snapshot == {"capacity": 1, "size": 1}
    assert work.request_id == "req-low"
    assert "raw" not in str(snapshot)
