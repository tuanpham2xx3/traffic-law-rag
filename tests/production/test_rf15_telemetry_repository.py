from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

from traffic_rag.repositories.rf15_telemetry import (
    RF15TelemetryIntegrityError,
    RF15TelemetryRepository,
)
from traffic_rag.runtime.rf15_telemetry import (
    EVENT_SCHEMA_VERSION,
    RF15ReleaseFingerprints,
    RF15RolloutTelemetry,
    RF15TelemetryValidationError,
)


FINGERPRINTS = RF15ReleaseFingerprints(
    release="1" * 64,
    config="2" * 64,
    corpus="3" * 64,
    profile="4" * 64,
)


def _event(observed_at_ms: int, **overrides):
    payload = {
        "schema_version": EVENT_SCHEMA_VERSION,
        "observed_at_ms": observed_at_ms,
        "release_fingerprint": FINGERPRINTS.release,
        "config_fingerprint": FINGERPRINTS.config,
        "corpus_fingerprint": FINGERPRINTS.corpus,
        "profile_fingerprint": FINGERPRINTS.profile,
        "eligible": True,
        "assignment": "candidate",
        "candidate_executed": True,
        "candidate_served": True,
        "candidate_verified": True,
        "control_served": False,
        "shadow_compared": False,
        "disposition": "answered",
        "latency_ms": 100.0,
        "cross_profile_citation_count": 0,
        "cross_action_citation_count": 0,
        "failed_leaf_borrowed_citation_count": 0,
        "unexpected_verifier_failure": False,
        "provider_call_count": 1,
        "provider_error_count": 0,
        "candidate_fallback": False,
        "candidate_rollback": False,
        "upstream_schema_valid": True,
        "upstream_redaction_passed": True,
    }
    payload.update(overrides)
    return payload


def _repository(tmp_path, **overrides):
    repository = RF15TelemetryRepository(
        path=tmp_path / "rf15-telemetry.sqlite3",
        fingerprints=FINGERPRINTS,
        clock_ms=lambda: 10_000,
        **overrides,
    )
    repository.migrate()
    return repository


def test_migration_is_idempotent_and_enables_wal(tmp_path):
    repository = _repository(tmp_path)
    repository.migrate()

    with repository.connect() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        versions = conn.execute(
            "SELECT version FROM rf15_telemetry_schema_migrations"
        ).fetchall()
        event_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(rf15_telemetry_events)")
        }

    assert str(mode).casefold() == "wal"
    assert [row["version"] for row in versions] == [1]
    assert {
        "raw_query",
        "raw_answer",
        "ip",
        "cookie",
        "token",
        "secret",
    }.isdisjoint(event_columns)


def test_restart_replays_exact_half_open_snapshot_and_slo_denominators(tmp_path):
    repository = _repository(tmp_path)
    rows = [
        _event(999, latency_ms=999.0),
        _event(1000, latency_ms=80.0),
        _event(
            1100,
            assignment="control",
            candidate_executed=False,
            candidate_served=False,
            candidate_verified=False,
            control_served=True,
            provider_call_count=0,
            latency_ms=60.0,
        ),
        _event(
            1200,
            candidate_executed=False,
            candidate_served=False,
            candidate_verified=False,
            control_served=True,
            candidate_fallback=True,
            provider_call_count=0,
            latency_ms=70.0,
        ),
        _event(2000, latency_ms=888.0),
    ]
    for row in rows:
        repository.record(row)
    repository.record_rejection_signal(
        observed_at_ms=1300,
        code="schema_violation",
    )

    restarted = RF15TelemetryRepository(
        path=repository.path,
        fingerprints=FINGERPRINTS,
        clock_ms=lambda: 10_000,
    )
    expected = RF15RolloutTelemetry(fingerprints=FINGERPRINTS)
    for row in rows[1:4]:
        expected.record(row)
    expected.record_rejection_signal(
        observed_at_ms=1300,
        code="schema_violation",
    )

    actual = restarted.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert actual == expected.snapshot(window_start_ms=1000, window_end_ms=2000)
    assert actual["denominators"] == {
        "eligible_total": 3,
        "candidate_assigned": 2,
        "candidate_executed": 1,
        "candidate_served": 1,
        "candidate_verified": 1,
        "control_served": 2,
        "shadow_compared": 0,
    }
    assert actual["window"] == {
        "start_ms": 1000,
        "end_ms": 2000,
        "accepted_observation_count": 3,
        "rejected_observation_count": 1,
    }


def test_mismatch_and_raw_payload_persist_only_safe_rejection_signals(tmp_path):
    repository = _repository(tmp_path)
    mismatched = _event(1100, corpus_fingerprint="a" * 64)
    unsafe = _event(1200)
    unsafe["raw_query"] = "noi dung rieng tu 192.0.2.44 sk-super-secret-value"

    with pytest.raises(RF15TelemetryValidationError, match="fingerprint_mismatch"):
        repository.record(mismatched)
    with pytest.raises(RF15TelemetryValidationError, match="redaction_violation"):
        repository.record(unsafe)

    with repository.connect() as conn:
        event_count = conn.execute(
            "SELECT COUNT(*) FROM rf15_telemetry_events"
        ).fetchone()[0]
        signals = conn.execute(
            """
            SELECT observed_at_ms, release_fingerprint, config_fingerprint,
                   corpus_fingerprint, profile_fingerprint, signal_code
              FROM rf15_telemetry_rejections
             ORDER BY observed_at_ms
            """
        ).fetchall()

    assert event_count == 0
    assert [row["signal_code"] for row in signals] == [
        "fingerprint_mismatch",
        "redaction_violation",
    ]
    assert all(row["corpus_fingerprint"] == FINGERPRINTS.corpus for row in signals)
    assert all(set(row.keys()) == {
        "observed_at_ms",
        "release_fingerprint",
        "config_fingerprint",
        "corpus_fingerprint",
        "profile_fingerprint",
        "signal_code",
    } for row in signals)

    repository.connect().close()
    persisted = b"".join(
        path.read_bytes()
        for path in (
            repository.path,
            repository.path.with_name(repository.path.name + "-wal"),
        )
        if path.exists()
    )
    assert b"noi dung rieng tu" not in persisted
    assert b"192.0.2.44" not in persisted
    assert b"sk-super-secret-value" not in persisted
    assert ("a" * 64).encode() not in persisted


def test_retention_purge_and_window_queries_are_bounded(tmp_path):
    repository = _repository(
        tmp_path,
        retention_ms=1_000,
        max_window_rows=2,
        purge_batch_size=10,
    )
    repository.record(_event(1000))
    repository.record(_event(4500))
    repository.record_rejection_signal(
        observed_at_ms=2000,
        code="schema_violation",
    )

    deleted = repository.purge_expired(now_ms=5000)
    snapshot = repository.snapshot(window_start_ms=0, window_end_ms=6000)

    assert deleted == {"events_deleted": 1, "rejections_deleted": 1}
    assert snapshot["window"]["accepted_observation_count"] == 1
    assert snapshot["window"]["rejected_observation_count"] == 0

    repository.record(_event(4600))
    repository.record_rejection_signal(
        observed_at_ms=4700,
        code="redaction_violation",
    )
    with pytest.raises(
        RF15TelemetryIntegrityError,
        match="bounded query limit",
    ):
        repository.snapshot(window_start_ms=4000, window_end_ms=5000)


def test_corrupted_stored_event_fails_closed_without_leaking_content(tmp_path):
    repository = _repository(tmp_path)
    repository.record(_event(1100))
    corrupt_value = "sk-corrupted-private-value"

    with sqlite3.connect(repository.path) as conn:
        conn.execute("PRAGMA ignore_check_constraints=ON")
        conn.execute(
            "UPDATE rf15_telemetry_events SET disposition = ?",
            (corrupt_value,),
        )

    with pytest.raises(RF15TelemetryIntegrityError) as captured:
        repository.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert str(captured.value) == "RF15 telemetry storage integrity check failed"
    assert corrupt_value not in str(captured.value)


def test_corrupted_signal_fingerprint_fails_closed(tmp_path):
    repository = _repository(tmp_path)
    repository.record_rejection_signal(
        observed_at_ms=1100,
        code="schema_violation",
    )

    with sqlite3.connect(repository.path) as conn:
        conn.execute(
            """
            UPDATE rf15_telemetry_rejections
               SET corpus_fingerprint = ?
            """,
            ("f" * 64,),
        )

    with pytest.raises(
        RF15TelemetryIntegrityError,
        match="storage integrity check failed",
    ):
        repository.snapshot(window_start_ms=1000, window_end_ms=2000)


def test_parallel_single_worker_writes_survive_restart(tmp_path):
    repository = _repository(tmp_path)
    rows = [_event(1000 + index) for index in range(24)]

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(repository.record, rows))

    restarted = RF15TelemetryRepository(
        path=repository.path,
        fingerprints=FINGERPRINTS,
    )
    snapshot = restarted.snapshot(window_start_ms=1000, window_end_ms=2000)

    assert snapshot["window"]["accepted_observation_count"] == len(rows)
    assert snapshot["denominators"]["candidate_served"] == len(rows)
