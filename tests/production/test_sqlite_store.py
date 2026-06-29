from concurrent.futures import ThreadPoolExecutor

from traffic_rag.storage import REQUIRED_TABLES, SQLiteStore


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
    assert versions == [(1, 1), (2, 1)]
