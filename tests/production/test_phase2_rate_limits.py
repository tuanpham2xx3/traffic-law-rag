"""Promotion tests for BE-05 persistent layered rate limits.

These tests intentionally exercise the durable SQLite primitive separately from
the HTTP policy.  A process-local token bucket must not be able to make these
tests pass by itself.
"""

from __future__ import annotations

import concurrent.futures
import sqlite3
from pathlib import Path

import pytest

from traffic_rag.queue.service import QueueFull
from traffic_rag.storage.sqlite import SQLiteStore


def _increment(
    db_path: Path,
    *,
    scope: str,
    key: str,
    limit: int,
    window_seconds: int,
    now: int,
) -> bool:
    # A fresh store models another worker/process, not another call in one
    # process with shared in-memory state.
    store = SQLiteStore(db_path)
    store.migrate()
    return store.increment_quota(
        scope=scope,
        key=key,
        limit=limit,
        window_seconds=window_seconds,
        now=now,
    ).allowed


@pytest.mark.parametrize(
    ("scope", "key"),
    [
        ("global:rpm", "all"),
        ("global:daily", "all"),
        ("project:rpm", "project-digest"),
        ("project:daily", "project-digest"),
        ("session:rpm", "session-digest"),
        ("session:daily", "session-digest"),
    ],
)
def test_every_backend_scope_has_an_exact_atomic_boundary(
    tmp_path: Path, scope: str, key: str
) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    decisions = [
        store.increment_quota(
            scope=scope, key=key, limit=3, window_seconds=60, now=120
        )
        for _ in range(4)
    ]

    assert [decision.allowed for decision in decisions] == [True, True, True, False]
    assert [decision.count for decision in decisions] == [1, 2, 3, 3]
    assert decisions[-1].retry_after_seconds == 60


def test_minute_bucket_rolls_over_at_exact_integer_boundary(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()

    assert store.increment_quota(
        scope="global:rpm", key="all", limit=1, window_seconds=60, now=179
    ).allowed
    denied = store.increment_quota(
        scope="global:rpm", key="all", limit=1, window_seconds=60, now=179
    )
    rolled = store.increment_quota(
        scope="global:rpm", key="all", limit=1, window_seconds=60, now=180
    )

    assert not denied.allowed
    assert denied.retry_after_seconds == 1
    assert rolled.allowed
    assert rolled.count == 1
    assert rolled.retry_after_seconds == 60


def test_daily_bucket_uses_utc_epoch_day_boundary(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    last_second_utc_day = 86_399

    assert store.increment_quota(
        scope="session:daily",
        key="session-digest",
        limit=1,
        window_seconds=86_400,
        now=last_second_utc_day,
    ).allowed
    denied = store.increment_quota(
        scope="session:daily",
        key="session-digest",
        limit=1,
        window_seconds=86_400,
        now=last_second_utc_day,
    )
    next_day = store.increment_quota(
        scope="session:daily",
        key="session-digest",
        limit=1,
        window_seconds=86_400,
        now=86_400,
    )

    assert not denied.allowed
    assert denied.retry_after_seconds == 1
    assert next_day.allowed


def test_daily_quota_survives_store_and_process_state_recreation(tmp_path: Path) -> None:
    db_path = tmp_path / "runtime.sqlite3"

    assert _increment(
        db_path,
        scope="global:daily",
        key="all",
        limit=1,
        window_seconds=86_400,
        now=1_000,
    )
    assert not _increment(
        db_path,
        scope="global:daily",
        key="all",
        limit=1,
        window_seconds=86_400,
        now=1_001,
    )


def test_concurrent_process_style_increments_never_over_admit(tmp_path: Path) -> None:
    db_path = tmp_path / "runtime.sqlite3"
    SQLiteStore(db_path).migrate()  # Apply migrations before racing independent stores.
    limit = 7

    def attempt(_: int) -> bool:
        return _increment(
            db_path,
            scope="project:rpm",
            key="project-digest",
            limit=limit,
            window_seconds=60,
            now=120,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        admitted = list(executor.map(attempt, range(40)))

    assert sum(admitted) == limit


def test_quota_rows_never_persist_raw_ip_session_or_query(tmp_path: Path) -> None:
    db_path = tmp_path / "runtime.sqlite3"
    store = SQLiteStore(db_path)
    store.migrate()
    raw_ip = "203.0.113.42"
    raw_session = "raw-browser-session-cookie"
    raw_query = "Tôi đã uống bia, mức phạt là bao nhiêu?"

    # Only opaque, domain-separated digests are valid durable keys.
    for scope, digest in (
        ("ip:rpm", "ip$2f43d09d5f18"),
        ("session:rpm", "session$74f9c3d120aa"),
        ("project:rpm", "project$340b15dca1ef"),
    ):
        assert store.increment_quota(
            scope=scope, key=digest, limit=3, window_seconds=60, now=120
        ).allowed

    with sqlite3.connect(db_path) as conn:
        dump = "\n".join(conn.iterdump())

    assert raw_ip not in dump
    assert raw_session not in dump
    assert raw_query not in dump


def test_queue_saturation_contract_is_retryable_429(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Keep imports local so the lower-level durable quota tests remain useful
    # even while the API policy is being implemented.
    from fastapi.testclient import TestClient

    from tests.production.test_session_revocation import (
        API_HOST,
        COOKIE_NAME,
        ORIGIN,
        _app,
        _headers,
        _new_session,
    )

    app = _app(tmp_path)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        cookie, csrf = _new_session(client)

        async def always_full(*args: object, **kwargs: object) -> None:
            raise QueueFull("admission queue is full")

        monkeypatch.setattr(app.state.production.queue, "admit", always_full)
        headers = _headers(cookie, csrf)
        headers["x-forwarded-for"] = "203.0.113.77"
        response = client.post(
            "/v1/ask",
            headers=headers,
            json={
                "conversation_id": "conversation",
                "idempotency_key": "queue-full-contract",
                "message": "raw queue saturation query",
                "context": [],
            },
        )

    assert response.status_code == 429
    assert response.json() == {"detail": "queue full"}
    retry_after = response.headers.get("retry-after")
    assert retry_after is not None
    assert retry_after.isdecimal()
    assert 1 <= int(retry_after) <= 60
    assert COOKIE_NAME not in response.text
    assert ORIGIN not in response.text
    with sqlite3.connect(tmp_path / "runtime.sqlite3") as conn:
        dump = "\n".join(conn.iterdump())
    assert "203.0.113.77" not in dump
    assert cookie not in dump
    assert "raw queue saturation query" not in dump
