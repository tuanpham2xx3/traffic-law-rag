from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from traffic_rag.backup import (
    BACKUP_SCHEMA_VERSION,
    BackupManifestError,
    BackupStatus,
    assert_safe_backup_payload,
    assert_safe_evidence,
    backup_health,
    build_manifest,
    file_record,
    retention_deletions,
    safe_evidence_from_manifest,
    validate_backup_id,
    validate_manifest,
)
from traffic_rag.monitoring import assert_safe_payload, build_safe_metrics, evaluate_alerts


def _artifact(tmp_path: Path, name: str, body: bytes = b"encrypted") -> Path:
    path = tmp_path / name
    path.write_bytes(body)
    return path


def _manifest(tmp_path: Path, *, created_at: dt.datetime | None = None) -> dict:
    files = [
        file_record(_artifact(tmp_path, "roles.sql.gz.age", b"roles"), kind="roles"),
        file_record(_artifact(tmp_path, "schema.sql.gz.age", b"schema"), kind="schema"),
        file_record(_artifact(tmp_path, "data.sql.gz.age", b"data"), kind="data"),
    ]
    return build_manifest(
        backup_id="20260630T153012Z-release-40573a8",
        release_id="40573a8",
        created_at=created_at,
        database_major="15",
        migration_versions=["001", "002", "003", "004", "005", "006"],
        encryption_mode="age",
        recipient_fingerprint="age-key-2026q2",
        tool_versions={"backup_script": "be13-v1"},
        files=files,
    )


def test_valid_manifest_round_trips_and_safe_evidence(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)

    validate_manifest(manifest)
    evidence = safe_evidence_from_manifest(manifest)

    assert evidence["schema_version"] == BACKUP_SCHEMA_VERSION
    assert evidence["artifact_count"] == 3
    assert evidence["encrypted_size_bytes"] > 0
    assert_safe_evidence(evidence)
    assert "40573a8" in json.dumps(evidence)


def test_manifest_rejects_missing_duplicate_and_bad_checksums(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    manifest["files"] = manifest["files"][:2]
    with pytest.raises(BackupManifestError, match="missing"):
        validate_manifest(manifest)

    manifest = _manifest(tmp_path)
    manifest["files"][1]["kind"] = "roles"
    with pytest.raises(BackupManifestError, match="duplicate"):
        validate_manifest(manifest)

    manifest = _manifest(tmp_path)
    manifest["files"][0]["sha256"] = "X" * 64
    with pytest.raises(BackupManifestError, match="sha256"):
        validate_manifest(manifest)


def test_manifest_rejects_zero_byte_artifact_and_secret_values(tmp_path: Path) -> None:
    empty = _artifact(tmp_path, "roles.sql.gz.age", b"")
    with pytest.raises(BackupManifestError, match="empty"):
        file_record(empty, kind="roles")

    manifest = _manifest(tmp_path)
    manifest["source"]["release_id"] = "postgres://user:password@example/db"
    with pytest.raises(BackupManifestError, match="secret-looking"):
        validate_manifest(manifest)

    with pytest.raises(BackupManifestError):
        assert_safe_backup_payload({"details": "SUPABASE_SERVICE_ROLE_KEY=secret"})


def test_backup_id_rejects_urls_spaces_and_path_traversal() -> None:
    validate_backup_id("20260630T153012Z-release-40573a8")

    for unsafe in [
        "20260630T153012Z-release ../x",
        "20260630T153012Z-release/40573a8",
        "postgres://host/db",
        "https://project.supabase.co",
    ]:
        with pytest.raises(BackupManifestError):
            validate_backup_id(unsafe)


def test_retention_keeps_daily_weekly_monthly_and_newest_verified() -> None:
    now = dt.datetime(2026, 6, 30, 12, tzinfo=dt.timezone.utc)
    statuses = [
        BackupStatus(
            backup_id=f"202606{day:02d}T000000Z-release-a",
            created_at=dt.datetime(2026, 6, day, tzinfo=dt.timezone.utc),
            integrity_verified=True,
        )
        for day in range(1, 31)
    ]

    decision = retention_deletions(statuses, now=now)

    assert "20260630T000000Z-release-a" in decision.keep_ids
    assert len(decision.keep_ids) >= 7
    assert decision.delete_ids
    assert decision.keep_ids.isdisjoint(decision.delete_ids)


def test_backup_health_flags_stale_backup_and_restore_drill() -> None:
    now = dt.datetime(2026, 6, 30, 12, tzinfo=dt.timezone.utc)
    health = backup_health(
        latest_backup_at=now - dt.timedelta(hours=37),
        latest_restore_drill_at=now - dt.timedelta(days=9),
        now=now,
    )

    assert health.ok is False
    assert set(health.alerts) == {"backup_stale_or_missing", "restore_drill_stale_or_missing"}


def test_metrics_payload_allows_only_safe_backup_health(tmp_path: Path) -> None:
    class Store:
        def request_status_counts(self) -> dict[str, int]:
            return {}

        def db_file_sizes(self) -> dict[str, int]:
            return {}

        def count_rows(self, _name: str) -> int:
            return 0

        def count_active_alerts(self) -> int:
            return 0

    metrics = build_safe_metrics(
        store=Store(),
        queue=object(),
        runtime_health={"ready": True},
        state_dir=tmp_path,
        backup_health={
            "ok": False,
            "latest_backup_age_seconds": 200000,
            "latest_restore_drill_age_seconds": None,
            "backup_fresh": False,
            "restore_drill_fresh": False,
            "secret_path": "/tmp/should-not-appear",
        },
    )
    payload = metrics.as_dict()
    events = evaluate_alerts(metrics)

    assert payload["backup_health"]["backup_fresh"] is False
    assert "secret_path" not in payload["backup_health"]
    assert {event.event_code for event in events} >= {"backup_stale_or_missing", "restore_drill_stale_or_missing"}
    assert_safe_payload(payload)


def test_backup_scripts_use_strict_mode_and_never_print_secret_values() -> None:
    for script in [
        Path("deploy/backup/supabase-backup.sh"),
        Path("deploy/backup/supabase-restore-drill.sh"),
        Path("deploy/backup/supabase-backup-loop.sh"),
    ]:
        text = script.read_text(encoding="utf-8")
        assert "set -euo pipefail" in text
        assert "umask 077" in text
        assert "set -x" not in text
        assert "SERVICE_ROLE" not in text
