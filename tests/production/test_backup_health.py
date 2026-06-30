from datetime import datetime, timezone

import pytest

from traffic_rag.backup.health import backup_health_from_payload, evaluate_backup_health
from traffic_rag.monitoring import assert_safe_payload, build_safe_metrics, evaluate_alerts


def test_be13_backup_health_freshness_and_alerts() -> None:
    now = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)
    health = backup_health_from_payload(
        {
            "last_success_at": "2026-06-30T11:30:00Z",
            "last_restore_drill_at": "2026-06-29T12:00:00Z",
            "encrypted_size_bytes": 123,
            "integrity_verified": True,
            "latest_status": "verified",
        },
        now=now,
    )

    assert health.age_seconds == 1800
    assert evaluate_backup_health(health) == []


def test_be13_backup_health_reports_stale_or_missing() -> None:
    health = backup_health_from_payload(
        {"integrity_verified": False, "latest_status": "missing"},
        now=datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc),
    )

    assert set(evaluate_backup_health(health)) == {
        "backup_missing_or_unverified",
        "restore_drill_missing",
        "backup_latest_status_not_ok",
    }


def test_be13_backup_metrics_are_safe_and_alertable(tmp_path) -> None:
    class Store:
        def request_status_counts(self):
            return {}

        def db_file_sizes(self):
            return {}

        def count_rows(self, name):
            return 0

        def count_active_alerts(self):
            return 0

    metrics = build_safe_metrics(
        store=Store(),
        queue=object(),
        runtime_health={"ready": True},
        state_dir=tmp_path,
        backup_health={
            "latest_backup_age_seconds": None,
            "latest_restore_drill_age_seconds": None,
            "backup_fresh": False,
            "restore_drill_fresh": False,
            "alerts": ["backup_missing_or_unverified", "restore_drill_missing"],
            "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY": "should-be-dropped",
        },
    )
    payload = metrics.as_dict()
    events = evaluate_alerts(metrics)

    assert "TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY" not in str(payload)
    assert {event.event_code for event in events} >= {"backup_stale_or_missing", "restore_drill_stale_or_missing"}
    assert_safe_payload(payload)


def test_be13_backup_health_rejects_non_utc_timestamp() -> None:
    with pytest.raises(ValueError):
        backup_health_from_payload({"last_success_at": "2026-06-30T12:00:00+07:00"})
