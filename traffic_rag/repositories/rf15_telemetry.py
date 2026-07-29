"""Durable, aggregate-only RF15 rollout telemetry for the demo runtime."""

from __future__ import annotations

from contextlib import suppress
from dataclasses import dataclass, field
import math
import os
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable, Mapping

from traffic_rag.runtime.rf15_telemetry import (
    EVENT_SCHEMA_VERSION,
    REJECTION_SIGNAL_CODES,
    RF15ReleaseFingerprints,
    RF15RolloutTelemetry,
    RF15SLOThresholds,
    RF15TelemetryValidationError,
)
from traffic_rag.storage.sqlite import StorageError


RF15_TELEMETRY_SCHEMA_VERSION = 1
DEFAULT_RETENTION_MS = 30 * 24 * 60 * 60 * 1000
DEFAULT_MAX_WINDOW_ROWS = 50_000
DEFAULT_PURGE_BATCH_SIZE = 10_000

_SCHEMA_SIGNAL = "schema_violation"
_EVENT_COLUMNS = (
    "schema_version",
    "observed_at_ms",
    "release_fingerprint",
    "config_fingerprint",
    "corpus_fingerprint",
    "profile_fingerprint",
    "eligible",
    "assignment",
    "candidate_executed",
    "candidate_served",
    "candidate_verified",
    "control_served",
    "shadow_compared",
    "disposition",
    "latency_ms",
    "cross_profile_citation_count",
    "cross_action_citation_count",
    "failed_leaf_borrowed_citation_count",
    "unexpected_verifier_failure",
    "provider_call_count",
    "provider_error_count",
    "candidate_fallback",
    "candidate_rollback",
    "upstream_schema_valid",
    "upstream_redaction_passed",
)
_BOOL_COLUMNS = frozenset(
    {
        "eligible",
        "candidate_executed",
        "candidate_served",
        "candidate_verified",
        "control_served",
        "shadow_compared",
        "unexpected_verifier_failure",
        "candidate_fallback",
        "candidate_rollback",
        "upstream_schema_valid",
        "upstream_redaction_passed",
    }
)
_COUNT_COLUMNS = frozenset(
    {
        "observed_at_ms",
        "cross_profile_citation_count",
        "cross_action_citation_count",
        "failed_leaf_borrowed_citation_count",
        "provider_call_count",
        "provider_error_count",
    }
)


class RF15TelemetryIntegrityError(StorageError):
    """Stored telemetry did not satisfy the sealed scalar event contract."""


@dataclass
class RF15TelemetryRepository:
    """Persist validated RF15 scalar events and replay exact window snapshots.

    Every operation opens a short-lived SQLite connection. SQLite serializes
    the small write transactions, which is sufficient for the single-worker
    demo deployment and avoids sharing a connection across request threads.
    """

    path: Path | str
    fingerprints: RF15ReleaseFingerprints
    thresholds: RF15SLOThresholds | None = None
    retention_ms: int = DEFAULT_RETENTION_MS
    max_window_rows: int = DEFAULT_MAX_WINDOW_ROWS
    purge_batch_size: int = DEFAULT_PURGE_BATCH_SIZE
    clock_ms: Callable[[], int] = field(
        default=lambda: int(time.time() * 1000),
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        self.path = Path(self.path)
        if not isinstance(self.fingerprints, RF15ReleaseFingerprints):
            raise TypeError("fingerprints must be RF15ReleaseFingerprints")
        self.thresholds = self.thresholds or RF15SLOThresholds()
        if not isinstance(self.thresholds, RF15SLOThresholds):
            raise TypeError("thresholds must be RF15SLOThresholds")
        if not callable(self.clock_ms):
            raise TypeError("clock_ms must be callable")
        self.retention_ms = _positive_int(self.retention_ms, "retention_ms")
        self.max_window_rows = _bounded_positive_int(
            self.max_window_rows,
            "max_window_rows",
            maximum=1_000_000,
        )
        self.purge_batch_size = _bounded_positive_int(
            self.purge_batch_size,
            "purge_batch_size",
            maximum=100_000,
        )

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
        self._enforce_private_permissions()
        return conn

    def _enforce_private_permissions(self) -> None:
        for path in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm")):
            if path.exists():
                with suppress(OSError):
                    os.chmod(path, 0o600)

    def migrate(self) -> None:
        """Create the additive telemetry schema; safe to run at every startup."""

        try:
            with self.connect() as conn:
                conn.executescript(
                    f"""
                    CREATE TABLE IF NOT EXISTS rf15_telemetry_schema_migrations (
                      version INTEGER PRIMARY KEY,
                      applied_at_ms INTEGER NOT NULL CHECK(applied_at_ms >= 0)
                    );

                    CREATE TABLE IF NOT EXISTS rf15_telemetry_events (
                      event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                      schema_version TEXT NOT NULL
                        CHECK(schema_version = '{EVENT_SCHEMA_VERSION}'),
                      observed_at_ms INTEGER NOT NULL CHECK(observed_at_ms >= 0),
                      release_fingerprint TEXT NOT NULL
                        CHECK(length(release_fingerprint) = 64),
                      config_fingerprint TEXT NOT NULL
                        CHECK(length(config_fingerprint) = 64),
                      corpus_fingerprint TEXT NOT NULL
                        CHECK(length(corpus_fingerprint) = 64),
                      profile_fingerprint TEXT NOT NULL
                        CHECK(length(profile_fingerprint) = 64),
                      eligible INTEGER NOT NULL CHECK(eligible IN (0, 1)),
                      assignment TEXT NOT NULL
                        CHECK(assignment IN ('none', 'candidate', 'control', 'shadow')),
                      candidate_executed INTEGER NOT NULL
                        CHECK(candidate_executed IN (0, 1)),
                      candidate_served INTEGER NOT NULL
                        CHECK(candidate_served IN (0, 1)),
                      candidate_verified INTEGER NOT NULL
                        CHECK(candidate_verified IN (0, 1)),
                      control_served INTEGER NOT NULL
                        CHECK(control_served IN (0, 1)),
                      shadow_compared INTEGER NOT NULL
                        CHECK(shadow_compared IN (0, 1)),
                      disposition TEXT NOT NULL
                        CHECK(disposition IN (
                          'answered', 'clarify', 'refuse', 'unsupported',
                          'error', 'no_response'
                        )),
                      latency_ms REAL CHECK(latency_ms IS NULL OR latency_ms >= 0),
                      cross_profile_citation_count INTEGER NOT NULL
                        CHECK(cross_profile_citation_count >= 0),
                      cross_action_citation_count INTEGER NOT NULL
                        CHECK(cross_action_citation_count >= 0),
                      failed_leaf_borrowed_citation_count INTEGER NOT NULL
                        CHECK(failed_leaf_borrowed_citation_count >= 0),
                      unexpected_verifier_failure INTEGER NOT NULL
                        CHECK(unexpected_verifier_failure IN (0, 1)),
                      provider_call_count INTEGER NOT NULL
                        CHECK(provider_call_count >= 0),
                      provider_error_count INTEGER NOT NULL
                        CHECK(provider_error_count >= 0),
                      candidate_fallback INTEGER NOT NULL
                        CHECK(candidate_fallback IN (0, 1)),
                      candidate_rollback INTEGER NOT NULL
                        CHECK(candidate_rollback IN (0, 1)),
                      upstream_schema_valid INTEGER NOT NULL
                        CHECK(upstream_schema_valid = 1),
                      upstream_redaction_passed INTEGER NOT NULL
                        CHECK(upstream_redaction_passed = 1),
                      inserted_at_ms INTEGER NOT NULL CHECK(inserted_at_ms >= 0)
                    );
                    CREATE INDEX IF NOT EXISTS idx_rf15_telemetry_events_window
                      ON rf15_telemetry_events(observed_at_ms, event_id);
                    CREATE INDEX IF NOT EXISTS idx_rf15_telemetry_events_release_window
                      ON rf15_telemetry_events(
                        release_fingerprint, config_fingerprint,
                        corpus_fingerprint, profile_fingerprint,
                        observed_at_ms, event_id
                      );

                    CREATE TABLE IF NOT EXISTS rf15_telemetry_rejections (
                      rejection_id INTEGER PRIMARY KEY AUTOINCREMENT,
                      observed_at_ms INTEGER NOT NULL CHECK(observed_at_ms >= 0),
                      release_fingerprint TEXT NOT NULL
                        CHECK(length(release_fingerprint) = 64),
                      config_fingerprint TEXT NOT NULL
                        CHECK(length(config_fingerprint) = 64),
                      corpus_fingerprint TEXT NOT NULL
                        CHECK(length(corpus_fingerprint) = 64),
                      profile_fingerprint TEXT NOT NULL
                        CHECK(length(profile_fingerprint) = 64),
                      signal_code TEXT NOT NULL
                        CHECK(signal_code IN (
                          'fingerprint_mismatch',
                          'schema_violation',
                          'redaction_violation'
                        )),
                      inserted_at_ms INTEGER NOT NULL CHECK(inserted_at_ms >= 0)
                    );
                    CREATE INDEX IF NOT EXISTS idx_rf15_telemetry_rejections_window
                      ON rf15_telemetry_rejections(observed_at_ms, rejection_id);
                    """
                )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO rf15_telemetry_schema_migrations(
                      version, applied_at_ms
                    ) VALUES (?, ?)
                    """,
                    (RF15_TELEMETRY_SCHEMA_VERSION, self._now_ms()),
                )
        except sqlite3.Error as exc:
            raise StorageError("RF15 telemetry migration failed") from exc
        finally:
            self._enforce_private_permissions()

    def record(self, observation: Mapping[str, Any]) -> None:
        """Validate and persist one event, or only its safe rejection signal."""

        validator = self._collector()
        try:
            candidate: Any = (
                dict(observation) if isinstance(observation, Mapping) else observation
            )
        except (TypeError, ValueError, RuntimeError):
            observed_at_ms = self._now_ms()
            error = RF15TelemetryValidationError(
                _SCHEMA_SIGNAL,
                observed_at_ms=observed_at_ms,
            )
            self._insert_rejection(
                observed_at_ms=observed_at_ms,
                code=_SCHEMA_SIGNAL,
            )
            raise error from None

        try:
            validator.record(candidate)
        except RF15TelemetryValidationError as exc:
            self._insert_rejection(
                observed_at_ms=exc.observed_at_ms,
                code=exc.code,
            )
            raise

        if not isinstance(candidate, dict):
            raise RF15TelemetryIntegrityError(
                "RF15 telemetry validation produced no scalar event"
            )
        values = _event_insert_values(candidate, inserted_at_ms=self._now_ms())
        placeholders = ", ".join("?" for _ in values)
        columns = ", ".join((*_EVENT_COLUMNS, "inserted_at_ms"))
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    f"INSERT INTO rf15_telemetry_events({columns}) VALUES ({placeholders})",
                    values,
                )
        except sqlite3.Error as exc:
            raise StorageError("RF15 telemetry write failed") from exc
        finally:
            self._enforce_private_permissions()

    def record_rejection_signal(self, *, observed_at_ms: int, code: str) -> None:
        """Persist an already-redacted rejection signal through the same contract."""

        validator = self._collector()
        validator.record_rejection_signal(observed_at_ms=observed_at_ms, code=code)
        self._insert_rejection(observed_at_ms=observed_at_ms, code=code)

    def snapshot(self, *, window_start_ms: int, window_end_ms: int) -> dict[str, Any]:
        """Replay a bounded half-open window through the canonical aggregator."""

        collector = self._load_window(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )
        return collector.snapshot(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )

    def snapshot_json(self, *, window_start_ms: int, window_end_ms: int) -> str:
        collector = self._load_window(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )
        return collector.snapshot_json(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )

    def purge_expired(self, *, now_ms: int | None = None) -> dict[str, int]:
        """Delete one bounded batch older than the configured retention horizon."""

        current = self._now_ms() if now_ms is None else _nonnegative_int(now_ms, "now_ms")
        cutoff = max(0, current - self.retention_ms)
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                events = conn.execute(
                    """
                    DELETE FROM rf15_telemetry_events
                     WHERE event_id IN (
                       SELECT event_id
                         FROM rf15_telemetry_events
                        WHERE observed_at_ms < ?
                        ORDER BY observed_at_ms, event_id
                        LIMIT ?
                     )
                    """,
                    (cutoff, self.purge_batch_size),
                ).rowcount
                rejections = conn.execute(
                    """
                    DELETE FROM rf15_telemetry_rejections
                     WHERE rejection_id IN (
                       SELECT rejection_id
                         FROM rf15_telemetry_rejections
                        WHERE observed_at_ms < ?
                        ORDER BY observed_at_ms, rejection_id
                        LIMIT ?
                     )
                    """,
                    (cutoff, self.purge_batch_size),
                ).rowcount
        except sqlite3.Error as exc:
            raise StorageError("RF15 telemetry retention purge failed") from exc
        finally:
            self._enforce_private_permissions()
        return {
            "events_deleted": max(0, events),
            "rejections_deleted": max(0, rejections),
        }

    def _collector(self) -> RF15RolloutTelemetry:
        return RF15RolloutTelemetry(
            fingerprints=self.fingerprints,
            thresholds=self.thresholds,
            clock_ms=self.clock_ms,
        )

    def _load_window(
        self,
        *,
        window_start_ms: int,
        window_end_ms: int,
    ) -> RF15RolloutTelemetry:
        collector = self._collector()
        # Let the canonical collector own half-open window validation.
        collector.snapshot(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )
        try:
            with self.connect() as conn:
                events = conn.execute(
                    f"""
                    SELECT {", ".join(_EVENT_COLUMNS)}
                      FROM rf15_telemetry_events
                     WHERE observed_at_ms >= ? AND observed_at_ms < ?
                     ORDER BY observed_at_ms, event_id
                     LIMIT ?
                    """,
                    (
                        window_start_ms,
                        window_end_ms,
                        self.max_window_rows + 1,
                    ),
                ).fetchall()
                if len(events) > self.max_window_rows:
                    raise RF15TelemetryIntegrityError(
                        "RF15 telemetry window exceeds bounded query limit"
                    )
                remaining = self.max_window_rows - len(events)
                rejections = conn.execute(
                    """
                    SELECT observed_at_ms, release_fingerprint, config_fingerprint,
                           corpus_fingerprint, profile_fingerprint, signal_code
                      FROM rf15_telemetry_rejections
                     WHERE observed_at_ms >= ? AND observed_at_ms < ?
                     ORDER BY observed_at_ms, rejection_id
                     LIMIT ?
                    """,
                    (window_start_ms, window_end_ms, remaining + 1),
                ).fetchall()
                if len(rejections) > remaining:
                    raise RF15TelemetryIntegrityError(
                        "RF15 telemetry window exceeds bounded query limit"
                    )
        except RF15TelemetryIntegrityError:
            raise
        except sqlite3.Error as exc:
            raise StorageError("RF15 telemetry read failed") from exc

        try:
            for row in events:
                collector.record(_event_from_row(row))
            for row in rejections:
                _assert_expected_fingerprints(row, self.fingerprints)
                collector.record_rejection_signal(
                    observed_at_ms=_stored_nonnegative_int(
                        row["observed_at_ms"],
                        "observed_at_ms",
                    ),
                    code=_stored_text(row["signal_code"], "signal_code", maximum=32),
                )
        except (RF15TelemetryValidationError, TypeError, ValueError) as exc:
            raise RF15TelemetryIntegrityError(
                "RF15 telemetry storage integrity check failed"
            ) from exc
        return collector

    def _insert_rejection(self, *, observed_at_ms: int, code: str) -> None:
        if code not in REJECTION_SIGNAL_CODES:
            raise ValueError("unknown RF15 telemetry rejection signal")
        timestamp = _nonnegative_int(observed_at_ms, "observed_at_ms")
        fingerprints = self.fingerprints
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    """
                    INSERT INTO rf15_telemetry_rejections(
                      observed_at_ms, release_fingerprint, config_fingerprint,
                      corpus_fingerprint, profile_fingerprint, signal_code,
                      inserted_at_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        timestamp,
                        fingerprints.release,
                        fingerprints.config,
                        fingerprints.corpus,
                        fingerprints.profile,
                        code,
                        self._now_ms(),
                    ),
                )
        except sqlite3.Error as exc:
            raise StorageError("RF15 telemetry rejection write failed") from exc
        finally:
            self._enforce_private_permissions()

    def _now_ms(self) -> int:
        return _nonnegative_int(self.clock_ms(), "clock_ms")


def _event_insert_values(
    observation: Mapping[str, Any],
    *,
    inserted_at_ms: int,
) -> tuple[Any, ...]:
    values: list[Any] = []
    for column in _EVENT_COLUMNS:
        value = observation[column]
        values.append(int(value) if column in _BOOL_COLUMNS else value)
    values.append(inserted_at_ms)
    return tuple(values)


def _event_from_row(row: sqlite3.Row) -> dict[str, Any]:
    event: dict[str, Any] = {}
    for column in _EVENT_COLUMNS:
        value = row[column]
        if column in _BOOL_COLUMNS:
            event[column] = _stored_bool(value, column)
        elif column in _COUNT_COLUMNS:
            event[column] = _stored_nonnegative_int(value, column)
        elif column == "latency_ms":
            event[column] = _stored_latency(value)
        elif column in {
            "release_fingerprint",
            "config_fingerprint",
            "corpus_fingerprint",
            "profile_fingerprint",
        }:
            event[column] = _stored_text(value, column, maximum=64)
        elif column == "schema_version":
            event[column] = _stored_text(value, column, maximum=64)
        else:
            event[column] = _stored_text(value, column, maximum=32)
    return event


def _assert_expected_fingerprints(
    row: sqlite3.Row,
    expected: RF15ReleaseFingerprints,
) -> None:
    values = (
        _stored_text(row["release_fingerprint"], "release_fingerprint", maximum=64),
        _stored_text(row["config_fingerprint"], "config_fingerprint", maximum=64),
        _stored_text(row["corpus_fingerprint"], "corpus_fingerprint", maximum=64),
        _stored_text(row["profile_fingerprint"], "profile_fingerprint", maximum=64),
    )
    if values != (expected.release, expected.config, expected.corpus, expected.profile):
        raise ValueError("stored RF15 telemetry fingerprint mismatch")


def _stored_bool(value: Any, field_name: str) -> bool:
    if type(value) is not int or value not in (0, 1):
        raise TypeError(f"invalid stored {field_name}")
    return bool(value)


def _stored_nonnegative_int(value: Any, field_name: str) -> int:
    if type(value) is not int or value < 0:
        raise TypeError(f"invalid stored {field_name}")
    return value


def _stored_latency(value: Any) -> float | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) < 0
    ):
        raise TypeError("invalid stored latency_ms")
    return float(value)


def _stored_text(value: Any, field_name: str, *, maximum: int) -> str:
    if not isinstance(value, str) or not value or len(value) > maximum:
        raise TypeError(f"invalid stored {field_name}")
    return value


def _nonnegative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a nonnegative integer")
    return value


def _positive_int(value: Any, field_name: str) -> int:
    parsed = _nonnegative_int(value, field_name)
    if parsed == 0:
        raise ValueError(f"{field_name} must be positive")
    return parsed


def _bounded_positive_int(value: Any, field_name: str, *, maximum: int) -> int:
    parsed = _positive_int(value, field_name)
    if parsed > maximum:
        raise ValueError(f"{field_name} exceeds safe bound")
    return parsed
