from concurrent.futures import ThreadPoolExecutor

import pytest

from traffic_rag.storage import REQUIRED_TABLES, SQLiteStore
from traffic_rag.storage.sqlite import SessionInactive


def test_sqlite_store_migrates_required_tables_and_wal(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")

    store.migrate()

    assert set(REQUIRED_TABLES).issubset(store.table_names())
    with store.connect() as connection:
        mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        foreign_keys = connection.execute("PRAGMA foreign_keys").fetchone()[0]
        indexes = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            )
        }
    assert str(mode).casefold() == "wal"
    assert foreign_keys == 1
    assert {
        "idx_request_status_session_created",
        "idx_idempotency_created",
        "idx_verified_answer_cache_expires",
    }.issubset(indexes)


def test_sqlite_store_migration_is_idempotent_and_idempotency_claim_is_atomic(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=9999999999)

    def claim(request_id):
        return store.remember_idempotency(
            session_hash="session",
            idempotency_hash="same-key",
            request_id=request_id,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = set(pool.map(claim, ("request-a", "request-b")))

    assert len(winners) == 1
    with store.connect() as connection:
        versions = [
            tuple(row)
            for row in connection.execute(
                "SELECT version, COUNT(*) FROM schema_migrations GROUP BY version"
            )
        ]
    assert versions == [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1), (7, 1)]


def test_revocation_blocks_new_claims_and_cancelled_status_is_terminal(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=9999999999)
    request_id, created = store.claim_request_for_active_session(
        session_hash="session",
        idempotency_hash="first",
        request_id="request-a",
    )

    cancelled = store.revoke_session_and_cancel_requests(session_hash="session")
    store.set_request_status(
        request_id=request_id,
        session_hash="session",
        status="completed",
        result={"answer": "must not be released"},
    )

    assert created is True
    assert cancelled == ["request-a"]
    assert store.get_request_status(request_id)["status"] == "cancelled"
    assert store.get_request_status(request_id)["result"] == {}
    with pytest.raises(SessionInactive):
        store.claim_request_for_active_session(
            session_hash="session",
            idempotency_hash="after-revoke",
            request_id="request-b",
        )


def test_terminal_request_status_cannot_be_reopened_or_overwritten(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    store.create_session(session_hash="session", csrf_hash="csrf", expires_at=9999999999)
    store.set_request_status(
        request_id="request",
        session_hash="session",
        status="completed",
        result={"answer": "final"},
    )

    store.set_request_status(
        request_id="request",
        session_hash="session",
        status="running",
        result={"answer": "replacement"},
    )

    status = store.get_request_status("request")
    assert status["status"] == "completed"
    assert status["result"] == {"answer": "final"}
