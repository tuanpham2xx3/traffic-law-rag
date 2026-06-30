from __future__ import annotations

from pathlib import Path

from traffic_rag.monitoring import build_safe_metrics
from traffic_rag.storage.sqlite import SQLiteStore


def test_memory_metrics_contain_aggregate_counters_not_content(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "runtime.sqlite3")
    store.migrate()
    secret = "private legal question that must not appear"

    metrics = build_safe_metrics(
        store=store,
        queue=object(),
        runtime_health={"ready": True},
        state_dir=tmp_path,
        memory_counters={
            "selected": 2,
            "corpus_mismatch": 1,
            "rebuild_enqueued": 1,
            secret: 99,
        },
    ).as_dict()

    assert metrics["memory_counters"]["selected"] == 2
    assert metrics["memory_counters"]["corpus_mismatch"] == 1
    assert secret not in str(metrics)

