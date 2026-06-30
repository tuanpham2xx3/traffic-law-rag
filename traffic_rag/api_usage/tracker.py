"""SQLite-backed request quota accounting per Gemini project and model."""

from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, time as datetime_time, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo


PACIFIC_TIME = ZoneInfo("America/Los_Angeles")


@dataclass(frozen=True)
class UsageDecision:
    allowed: bool
    reason: str | None
    retry_after_seconds: int
    minute_count: int
    daily_count: int
    minute_input_tokens: int
    reservation_id: str | None = None


@dataclass(frozen=True)
class UsageSnapshot:
    project_id: str
    model_id: str
    minute_count: int
    daily_count: int
    rpm_limit: int
    daily_limit: int
    minute_input_tokens: int
    daily_input_tokens: int
    daily_output_tokens: int
    daily_thought_tokens: int
    daily_total_tokens: int
    tpm_limit: int | None


class UsageTracker:
    """Atomically reserves provider requests without storing raw API keys."""

    def __init__(
        self,
        database_path: Path | str,
        *,
        rpm_limit: int,
        daily_limit: int,
        tpm_limit: int | None = 225_000,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if rpm_limit < 1 or daily_limit < 1:
            raise ValueError("usage limits must be positive")
        if tpm_limit is not None and tpm_limit < 1:
            raise ValueError("TPM limit must be positive or None for unlimited")
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.rpm_limit = int(rpm_limit)
        self.daily_limit = int(daily_limit)
        self.tpm_limit = int(tpm_limit) if tpm_limit is not None else None
        self._clock = clock
        self._lock = threading.Lock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS gemini_api_usage (
                    project_id TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    window_kind TEXT NOT NULL,
                    window_start INTEGER NOT NULL,
                    request_count INTEGER NOT NULL,
                    input_token_count INTEGER NOT NULL DEFAULT 0,
                    output_token_count INTEGER NOT NULL DEFAULT 0,
                    thought_token_count INTEGER NOT NULL DEFAULT 0,
                    total_token_count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (project_id, model_id, window_kind, window_start)
                )
                """
            )
            columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(gemini_api_usage)").fetchall()
            }
            for name in (
                "input_token_count",
                "output_token_count",
                "thought_token_count",
                "total_token_count",
            ):
                if name not in columns:
                    connection.execute(
                        f"ALTER TABLE gemini_api_usage ADD COLUMN {name} INTEGER NOT NULL DEFAULT 0"
                    )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS gemini_api_reservations (
                    reservation_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    minute_start INTEGER NOT NULL,
                    day_start INTEGER NOT NULL,
                    estimated_input_tokens INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )

    def reserve(
        self,
        *,
        project_id: str,
        model_id: str,
        estimated_input_tokens: int = 0,
    ) -> UsageDecision:
        project = str(project_id).strip()
        model = str(model_id).strip()
        if not project or not model:
            raise ValueError("project_id and model_id are required")
        estimated_tokens = max(0, int(estimated_input_tokens))

        now = int(self._clock())
        minute_start = now - (now % 60)
        day_start, next_day_start = self._pacific_day_window(now)

        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            minute_count = self._count(connection, project, model, "minute", minute_start)
            daily_count = self._count(connection, project, model, "day", day_start)
            minute_tokens = self._tokens(
                connection, project, model, "minute", minute_start
            )["input"]

            if minute_count >= self.rpm_limit:
                return UsageDecision(
                    allowed=False,
                    reason="rpm_threshold",
                    retry_after_seconds=max(1, minute_start + 60 - now),
                    minute_count=minute_count,
                    daily_count=daily_count,
                    minute_input_tokens=minute_tokens,
                )
            if daily_count >= self.daily_limit:
                return UsageDecision(
                    allowed=False,
                    reason="daily_threshold",
                    retry_after_seconds=max(1, next_day_start - now),
                    minute_count=minute_count,
                    daily_count=daily_count,
                    minute_input_tokens=minute_tokens,
                )
            if (
                self.tpm_limit is not None
                and minute_tokens + estimated_tokens > self.tpm_limit
            ):
                return UsageDecision(
                    allowed=False,
                    reason="tpm_threshold",
                    retry_after_seconds=max(1, minute_start + 60 - now),
                    minute_count=minute_count,
                    daily_count=daily_count,
                    minute_input_tokens=minute_tokens,
                )

            self._increment(
                connection, project, model, "minute", minute_start,
                input_tokens=estimated_tokens,
            )
            self._increment(
                connection, project, model, "day", day_start,
                input_tokens=estimated_tokens,
            )
            reservation_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO gemini_api_reservations(
                    reservation_id, project_id, model_id, minute_start, day_start,
                    estimated_input_tokens, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    reservation_id,
                    project,
                    model,
                    minute_start,
                    day_start,
                    estimated_tokens,
                    now,
                ),
            )
            return UsageDecision(
                allowed=True,
                reason=None,
                retry_after_seconds=0,
                minute_count=minute_count + 1,
                daily_count=daily_count + 1,
                minute_input_tokens=minute_tokens + estimated_tokens,
                reservation_id=reservation_id,
            )

    def commit(
        self,
        reservation_id: str,
        *,
        input_tokens: int = 0,
        output_tokens: int = 0,
        thought_tokens: int = 0,
        total_tokens: int = 0,
    ) -> bool:
        """Commit provider usage to the exact windows captured at reserve time."""
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT project_id, model_id, minute_start, day_start,
                       estimated_input_tokens, status
                FROM gemini_api_reservations WHERE reservation_id = ?
                """,
                (reservation_id,),
            ).fetchone()
            if not row or row[5] != "pending":
                return False
            project_id, model_id, minute_start, day_start, estimated, _ = row
            input_delta = max(0, int(input_tokens)) - int(estimated)
            for kind, start in (("minute", minute_start), ("day", day_start)):
                connection.execute(
                    """
                    UPDATE gemini_api_usage
                    SET input_token_count = MAX(0, input_token_count + ?),
                        output_token_count = output_token_count + ?,
                        thought_token_count = thought_token_count + ?,
                        total_token_count = total_token_count + ?
                    WHERE project_id = ? AND model_id = ?
                      AND window_kind = ? AND window_start = ?
                    """,
                    (
                        input_delta,
                        max(0, int(output_tokens)),
                        max(0, int(thought_tokens)),
                        max(0, int(total_tokens)),
                        project_id,
                        model_id,
                        kind,
                        start,
                    ),
                )
            connection.execute(
                "UPDATE gemini_api_reservations SET status = 'committed' WHERE reservation_id = ?",
                (reservation_id,),
            )
            return True

    def cancel(self, reservation_id: str) -> bool:
        """Roll back a reservation only when no provider request was sent."""
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT project_id, model_id, minute_start, day_start,
                       estimated_input_tokens, status
                FROM gemini_api_reservations WHERE reservation_id = ?
                """,
                (reservation_id,),
            ).fetchone()
            if not row or row[5] != "pending":
                return False
            project_id, model_id, minute_start, day_start, estimated, _ = row
            for kind, start in (("minute", minute_start), ("day", day_start)):
                connection.execute(
                    """
                    UPDATE gemini_api_usage
                    SET request_count = MAX(0, request_count - 1),
                        input_token_count = MAX(0, input_token_count - ?)
                    WHERE project_id = ? AND model_id = ?
                      AND window_kind = ? AND window_start = ?
                    """,
                    (estimated, project_id, model_id, kind, start),
                )
            connection.execute(
                "UPDATE gemini_api_reservations SET status = 'cancelled' WHERE reservation_id = ?",
                (reservation_id,),
            )
            return True

    def record_actual_usage(
        self,
        *,
        project_id: str,
        model_id: str,
        estimated_input_tokens: int,
        input_tokens: int,
        output_tokens: int,
        thought_tokens: int,
        total_tokens: int,
    ) -> None:
        """Reconcile a reservation with provider-reported usage metadata."""
        now = int(self._clock())
        minute_start = now - (now % 60)
        day_start, _ = self._pacific_day_window(now)
        input_delta = max(0, int(input_tokens)) - max(0, int(estimated_input_tokens))
        values = {
            "input_delta": input_delta,
            "output": max(0, int(output_tokens)),
            "thought": max(0, int(thought_tokens)),
            "total": max(0, int(total_tokens)),
        }
        with self._lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            for kind, start in (("minute", minute_start), ("day", day_start)):
                connection.execute(
                    """
                    UPDATE gemini_api_usage
                    SET input_token_count = MAX(0, input_token_count + ?),
                        output_token_count = output_token_count + ?,
                        thought_token_count = thought_token_count + ?,
                        total_token_count = total_token_count + ?
                    WHERE project_id = ? AND model_id = ?
                      AND window_kind = ? AND window_start = ?
                    """,
                    (
                        values["input_delta"],
                        values["output"],
                        values["thought"],
                        values["total"],
                        project_id,
                        model_id,
                        kind,
                        start,
                    ),
                )

    def snapshot(self, *, project_id: str, model_id: str) -> UsageSnapshot:
        now = int(self._clock())
        minute_start = now - (now % 60)
        day_start, _ = self._pacific_day_window(now)
        with self._connect() as connection:
            minute_tokens = self._tokens(
                connection, project_id, model_id, "minute", minute_start
            )
            daily_tokens = self._tokens(
                connection, project_id, model_id, "day", day_start
            )
            return UsageSnapshot(
                project_id=project_id,
                model_id=model_id,
                minute_count=self._count(connection, project_id, model_id, "minute", minute_start),
                daily_count=self._count(connection, project_id, model_id, "day", day_start),
                rpm_limit=self.rpm_limit,
                daily_limit=self.daily_limit,
                minute_input_tokens=minute_tokens["input"],
                daily_input_tokens=daily_tokens["input"],
                daily_output_tokens=daily_tokens["output"],
                daily_thought_tokens=daily_tokens["thought"],
                daily_total_tokens=daily_tokens["total"],
                tpm_limit=self.tpm_limit,
            )

    def status(self, *, project_id: str, model_id: str) -> dict[str, object]:
        snapshot = self.snapshot(project_id=project_id, model_id=model_id)
        now = int(self._clock())
        _, next_day = self._pacific_day_window(now)
        ratios = {
            "rpm": snapshot.minute_count / snapshot.rpm_limit,
            "rpd": snapshot.daily_count / snapshot.daily_limit,
        }
        if snapshot.tpm_limit is not None:
            ratios["tpm"] = snapshot.minute_input_tokens / snapshot.tpm_limit
        peak = max(ratios.values(), default=0.0)
        level = "normal"
        if peak >= 0.90:
            level = "critical"
        elif peak >= 0.85:
            level = "warning"
        elif peak >= 0.70:
            level = "notice"
        return {
            "project_id": project_id,
            "model_id": model_id,
            "limits": {
                "rpm": snapshot.rpm_limit,
                "rpd": snapshot.daily_limit,
                "tpm": snapshot.tpm_limit,
            },
            "usage": {
                "rpm": snapshot.minute_count,
                "rpd": snapshot.daily_count,
                "input_tpm": snapshot.minute_input_tokens,
                "daily_input_tokens": snapshot.daily_input_tokens,
                "daily_output_tokens": snapshot.daily_output_tokens,
                "daily_thought_tokens": snapshot.daily_thought_tokens,
                "daily_total_tokens": snapshot.daily_total_tokens,
            },
            "utilization": {name: round(value, 4) for name, value in ratios.items()},
            "alert_level": level,
            "minute_reset_at": now - (now % 60) + 60,
            "daily_reset_at": next_day,
        }

    @staticmethod
    def _tokens(
        connection: sqlite3.Connection,
        project_id: str,
        model_id: str,
        window_kind: str,
        window_start: int,
    ) -> dict[str, int]:
        row = connection.execute(
            """
            SELECT input_token_count, output_token_count,
                   thought_token_count, total_token_count
            FROM gemini_api_usage
            WHERE project_id = ? AND model_id = ? AND window_kind = ? AND window_start = ?
            """,
            (project_id, model_id, window_kind, window_start),
        ).fetchone()
        values = row or (0, 0, 0, 0)
        return {
            "input": int(values[0]),
            "output": int(values[1]),
            "thought": int(values[2]),
            "total": int(values[3]),
        }

    @staticmethod
    def _pacific_day_window(timestamp: int) -> tuple[int, int]:
        current = datetime.fromtimestamp(timestamp, tz=PACIFIC_TIME)
        current_date = current.date()
        start = datetime.combine(current_date, datetime_time.min, tzinfo=PACIFIC_TIME)
        following = datetime.combine(
            current_date + timedelta(days=1),
            datetime_time.min,
            tzinfo=PACIFIC_TIME,
        )
        return int(start.timestamp()), int(following.timestamp())

    @staticmethod
    def _count(
        connection: sqlite3.Connection,
        project_id: str,
        model_id: str,
        window_kind: str,
        window_start: int,
    ) -> int:
        row = connection.execute(
            """
            SELECT request_count
            FROM gemini_api_usage
            WHERE project_id = ? AND model_id = ? AND window_kind = ? AND window_start = ?
            """,
            (project_id, model_id, window_kind, window_start),
        ).fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def _increment(
        connection: sqlite3.Connection,
        project_id: str,
        model_id: str,
        window_kind: str,
        window_start: int,
        *,
        input_tokens: int = 0,
    ) -> None:
        connection.execute(
            """
            INSERT INTO gemini_api_usage(
                project_id, model_id, window_kind, window_start, request_count,
                input_token_count
            ) VALUES (?, ?, ?, ?, 1, ?)
            ON CONFLICT(project_id, model_id, window_kind, window_start)
            DO UPDATE SET request_count = request_count + 1,
                          input_token_count = input_token_count + excluded.input_token_count
            """,
            (project_id, model_id, window_kind, window_start, max(0, int(input_tokens))),
        )

    def cleanup(self, *, retention_days: int = 2) -> int:
        cutoff = int(self._clock()) - max(1, int(retention_days)) * 86_400
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM gemini_api_usage WHERE window_start < ?",
                (cutoff,),
            )
            usage_deleted = max(0, int(cursor.rowcount))
            reservation_cursor = connection.execute(
                "DELETE FROM gemini_api_reservations WHERE created_at < ?",
                (cutoff,),
            )
            return usage_deleted + max(0, int(reservation_cursor.rowcount))
