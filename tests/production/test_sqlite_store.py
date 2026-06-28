from traffic_rag.storage import REQUIRED_TABLES, SQLiteStore


def test_sqlite_store_migrates_required_tables_and_wal(tmp_path):
    store = SQLiteStore(tmp_path / "runtime.sqlite3")

    store.migrate()

    assert set(REQUIRED_TABLES).issubset(store.table_names())
    with store.connect() as connection:
        mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
    assert str(mode).casefold() == "wal"

