"""SQLite WAL storage for safe production state."""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from traffic_rag.runtime.cache import canonical_json, sha256_text


FORBIDDEN_CONTENT_COLUMNS = {"raw_query", "raw_prompt", "raw_answer", "gemini_key", "chat_history"}
FORBIDDEN_PAYLOAD_KEYS = {
    "raw_query",
    "raw_prompt",
    "raw_answer",
    "query",
    "prompt",
    "provider_payload",
    "gemini_key",
    "api_key",
    "secret",
    "token",
    "chat_history",
    "free_text",
    "comment",
}
TERMINAL_STATUSES = {"completed", "refused", "failed", "expired", "cancelled", "rejected"}
REQUEST_STAGES = {
    "accepted",
    "queued",
    "retrieving",
    "verifying_sources",
    "generating",
    "verifying_answer",
    "needs_clarification",
    "completed",
    "refused",
    "failed",
    "expired",
    "cancelled",
    "rejected",
}
SAFE_AUDIT_EVENT_CODES = {
    "auth_denied",
    "rate_limited",
    "ops_access",
    "session_revoked",
    "cleanup_completed",
    "provider_breaker_open",
    "feedback_recorded",
    "history_write_degraded",
    "conversation_memory_compacted",
    "memory_compaction_degraded",
    "product_reporting_degraded",
    "product_reporting_retry_dropped",
    "promotion_validate_failed",
    "commercial_admin_promotion_status_changed",
    "commercial_admin_subscription_granted",
    "commercial_admin_subscription_revoked",
}
SAFE_AUDIT_DETAIL_KEYS = {
    "action",
    "reason",
    "reason_hash",
    "scope",
    "status",
    "previous_status",
    "route",
    "stage",
    "deleted",
    "rating",
    "category_count",
    "kind",
    "queued",
    "dropped",
    "retry_count",
    "conversation_id_hash",
    "message_id_hash",
    "promotion_id",
    "promotion_result_reason",
    "target_plan_code",
    "billing_interval",
    "target_user_id_hash",
    "subscription_id_hash",
}
REQUIRED_TABLES = (
    "sessions",
    "request_status",
    "idempotency",
    "project_quota_counters",
    "session_quota_counters",
    "verified_answer_cache",
    "feedback",
    "safe_audit_events",
    "alert_state",
    "rollout_state",
    "provider_breaker",
    "product_reporting_retry",
    "user_subscriptions",
    "promotions",
    "promotion_redemptions",
    "payment_provider_checkouts",
    "billing_events",
    "commercial_audit_log",
)


MIGRATIONS: tuple[tuple[int, str], ...] = (
    (1, """
CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY,
  applied_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  session_hash TEXT PRIMARY KEY,
  csrf_hash TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL,
  revoked_at REAL,
  request_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS request_status (
  request_id TEXT PRIMARY KEY,
  session_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  safe_trace_id TEXT,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  result_json TEXT,
  error_class TEXT,
  FOREIGN KEY(session_hash) REFERENCES sessions(session_hash)
);

CREATE TABLE IF NOT EXISTS idempotency (
  session_hash TEXT NOT NULL,
  idempotency_hash TEXT NOT NULL,
  request_id TEXT NOT NULL,
  created_at REAL NOT NULL,
  PRIMARY KEY(session_hash, idempotency_hash),
  FOREIGN KEY(session_hash) REFERENCES sessions(session_hash)
);

CREATE TABLE IF NOT EXISTS project_quota_counters (
  project_id TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  rpm_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(project_id, window_start)
);

CREATE TABLE IF NOT EXISTS session_quota_counters (
  session_hash TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  rpm_count INTEGER NOT NULL DEFAULT 0,
  daily_count INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(session_hash, window_start)
);

CREATE TABLE IF NOT EXISTS verified_answer_cache (
  cache_key TEXT PRIMARY KEY,
  corpus_fingerprint TEXT NOT NULL,
  verifier_version TEXT NOT NULL,
  answer_json TEXT NOT NULL,
  created_at REAL NOT NULL,
  expires_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS feedback (
  feedback_id TEXT PRIMARY KEY,
  session_hash TEXT NOT NULL,
  request_id TEXT NOT NULL,
  rating INTEGER NOT NULL,
  categories_json TEXT NOT NULL,
  comment_redacted TEXT,
  expires_at REAL NOT NULL,
  created_at REAL NOT NULL,
  FOREIGN KEY(session_hash) REFERENCES sessions(session_hash),
  FOREIGN KEY(request_id) REFERENCES request_status(request_id)
);

CREATE TABLE IF NOT EXISTS safe_audit_events (
  event_id TEXT PRIMARY KEY,
  event_code TEXT NOT NULL,
  actor_hash TEXT,
  safe_trace_id TEXT,
  details_json TEXT NOT NULL,
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_state (
  fingerprint TEXT PRIMARY KEY,
  level TEXT NOT NULL,
  last_sent_at REAL NOT NULL,
  resolved_at REAL
);

CREATE TABLE IF NOT EXISTS rollout_state (
  name TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS request_status_legacy (
  request_id TEXT PRIMARY KEY,
  idempotency_key TEXT UNIQUE,
  query_sha256 TEXT NOT NULL,
  status TEXT NOT NULL,
  response_json TEXT,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS quota_counters (
  scope TEXT NOT NULL,
  key TEXT NOT NULL,
  window_start INTEGER NOT NULL,
  count INTEGER NOT NULL,
  PRIMARY KEY(scope, key, window_start)
);

CREATE TABLE IF NOT EXISTS verified_answer_cache_legacy (
  cache_key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  source_fingerprint TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL
);
"""),
    (2, """
CREATE INDEX IF NOT EXISTS idx_request_status_session_created
  ON request_status(session_hash, created_at);
CREATE INDEX IF NOT EXISTS idx_idempotency_created
  ON idempotency(created_at);
CREATE INDEX IF NOT EXISTS idx_verified_answer_cache_expires
  ON verified_answer_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_feedback_expires
  ON feedback(expires_at);
CREATE INDEX IF NOT EXISTS idx_project_quota_window
  ON project_quota_counters(window_start);
CREATE INDEX IF NOT EXISTS idx_session_quota_window
  ON session_quota_counters(window_start);
"""),
    (3, """
CREATE TABLE IF NOT EXISTS provider_breaker (
  name TEXT PRIMARY KEY,
  open_until REAL NOT NULL,
  reason TEXT NOT NULL,
  updated_at REAL NOT NULL
);
"""),
    (4, """
DELETE FROM feedback
WHERE rowid NOT IN (
  SELECT MAX(rowid) FROM feedback GROUP BY session_hash, request_id
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_feedback_session_request
  ON feedback(session_hash, request_id);
"""),
    (5, """
CREATE TABLE IF NOT EXISTS product_reporting_retry (
  retry_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('interaction_usage','feedback')),
  dedupe_key TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  expires_at REAL NOT NULL,
  retry_count INTEGER NOT NULL DEFAULT 0,
  last_error_class TEXT NOT NULL DEFAULT '',
  UNIQUE(kind, dedupe_key)
);
CREATE INDEX IF NOT EXISTS idx_product_reporting_retry_expiry
  ON product_reporting_retry(expires_at);
CREATE INDEX IF NOT EXISTS idx_product_reporting_retry_updated
  ON product_reporting_retry(updated_at);
"""),
    (6, """
ALTER TABLE request_status ADD COLUMN stage TEXT;
ALTER TABLE request_status ADD COLUMN stage_updated_at REAL;
ALTER TABLE request_status ADD COLUMN queue_position INTEGER;
ALTER TABLE request_status ADD COLUMN estimated_wait_seconds INTEGER;
"""),
    (7, """
CREATE TABLE IF NOT EXISTS user_subscriptions (
  subscription_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  plan_code TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('active','trialing','past_due','cancelled','expired')),
  current_period_start REAL,
  current_period_end REAL,
  cancel_at_period_end INTEGER NOT NULL DEFAULT 0,
  source TEXT NOT NULL DEFAULT 'system',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_user_subscriptions_user_status
  ON user_subscriptions(user_id, status, updated_at);
"""),
    (8, """
CREATE TABLE IF NOT EXISTS promotions (
  promotion_id TEXT PRIMARY KEY,
  code_normalized TEXT UNIQUE,
  name TEXT NOT NULL,
  display_label TEXT,
  promotion_type TEXT NOT NULL CHECK(promotion_type IN ('percentage_off','amount_off','trial_days','intro_price','coupon_code')),
  value_json TEXT NOT NULL,
  currency TEXT,
  starts_at REAL NOT NULL,
  ends_at REAL NOT NULL,
  max_redemptions INTEGER,
  max_redemptions_per_user INTEGER NOT NULL DEFAULT 1,
  eligible_plan_codes_json TEXT NOT NULL,
  eligible_billing_intervals_json TEXT NOT NULL DEFAULT '["month"]',
  eligible_user_segments_json TEXT NOT NULL DEFAULT '[]',
  stacking_policy TEXT NOT NULL CHECK(stacking_policy IN ('exclusive')),
  status TEXT NOT NULL CHECK(status IN ('draft','active','paused','expired','archived')),
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_promotions_status_window
  ON promotions(status, starts_at, ends_at);
CREATE TABLE IF NOT EXISTS promotion_redemptions (
  redemption_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  promotion_id TEXT NOT NULL,
  target_plan_code TEXT NOT NULL,
  billing_interval TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('reserved','redeemed','cancelled')) DEFAULT 'redeemed',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  UNIQUE(user_id, promotion_id, target_plan_code, billing_interval),
  FOREIGN KEY(promotion_id) REFERENCES promotions(promotion_id)
);
CREATE INDEX IF NOT EXISTS idx_promotion_redemptions_promotion
  ON promotion_redemptions(promotion_id, status, created_at);
"""),
    (9, """
CREATE TABLE IF NOT EXISTS payment_provider_checkouts (
  checkout_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  target_plan_code TEXT NOT NULL,
  billing_interval TEXT NOT NULL,
  promotion_id TEXT,
  idempotency_hash TEXT,
  provider TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('not_available','checkout_created','expired','cancelled','completed')),
  price_snapshot_json TEXT NOT NULL,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  expires_at REAL NOT NULL,
  UNIQUE(user_id, idempotency_hash)
);
CREATE INDEX IF NOT EXISTS idx_payment_provider_checkouts_user_created
  ON payment_provider_checkouts(user_id, created_at);
CREATE TABLE IF NOT EXISTS billing_events (
  event_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL CHECK(event_type IN (
    'checkout_not_available',
    'checkout_created',
    'checkout_completed',
    'payment_failed',
    'promotion_redeemed',
    'subscription_created',
    'subscription_changed',
    'subscription_cancelled'
  )),
  user_id TEXT NOT NULL,
  checkout_id TEXT,
  subscription_id TEXT,
  promotion_id TEXT,
  payload_json TEXT NOT NULL,
  created_at REAL NOT NULL,
  FOREIGN KEY(checkout_id) REFERENCES payment_provider_checkouts(checkout_id),
  FOREIGN KEY(promotion_id) REFERENCES promotions(promotion_id)
);
CREATE INDEX IF NOT EXISTS idx_billing_events_user_created
  ON billing_events(user_id, created_at);
"""),
    (10, """
CREATE TABLE IF NOT EXISTS commercial_audit_log (
  audit_id TEXT PRIMARY KEY,
  actor_hash TEXT NOT NULL,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  reason_hash TEXT NOT NULL,
  before_json TEXT NOT NULL,
  after_json TEXT NOT NULL,
  created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_commercial_audit_target_created
  ON commercial_audit_log(target_type, target_id, created_at);
"""),
    (11, """
ALTER TABLE sessions ADD COLUMN owner_hash TEXT;
ALTER TABLE sessions ADD COLUMN abuse_key TEXT;
CREATE INDEX IF NOT EXISTS idx_sessions_owner_hash
  ON sessions(owner_hash);
"""),
)


class StorageError(RuntimeError):
    pass


class SessionInactive(StorageError):
    pass


@dataclass(frozen=True)
class QuotaDecision:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


@dataclass(frozen=True)
class LayeredQuotaDecision:
    allowed: bool
    scope: str = ""
    retry_after_seconds: int = 0


@dataclass
class SQLiteStore:
    path: Path | str

    def __post_init__(self) -> None:
        self.path = Path(self.path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        self.enforce_private_permissions()
        return conn

    def enforce_private_permissions(self) -> None:
        for path in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm")):
            if path.exists():
                with suppress_os_error():
                    os.chmod(path, 0o600)

    def migrate(self) -> None:
        with self.connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version INTEGER PRIMARY KEY, applied_at INTEGER NOT NULL)"
            )
            applied = {
                int(row["version"])
                for row in conn.execute("SELECT version FROM schema_migrations")
                if str(row["version"]).isdigit()
            }
            for version, sql in MIGRATIONS:
                if version in applied:
                    continue
                conn.executescript(sql)
                _assert_no_forbidden_columns(conn)
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
                    (version, int(time.time())),
                )

    def table_names(self) -> set[str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        return {str(row["name"]) for row in rows}

    def create_user_subscription(
        self,
        *,
        user_id: str,
        plan_code: str,
        status: str = "active",
        current_period_start: float | None = None,
        current_period_end: float | None = None,
        cancel_at_period_end: bool = False,
        source: str = "system",
        subscription_id: str | None = None,
        now: float | None = None,
    ) -> str:
        if status not in {"active", "trialing", "past_due", "cancelled", "expired"}:
            raise StorageError("invalid subscription status")
        now_value = time.time() if now is None else now
        subscription_id = subscription_id or f"sub_{uuid.uuid4().hex}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO user_subscriptions(
                  subscription_id, user_id, plan_code, status,
                  current_period_start, current_period_end, cancel_at_period_end,
                  source, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    subscription_id,
                    user_id,
                    plan_code,
                    status,
                    current_period_start,
                    current_period_end,
                    1 if cancel_at_period_end else 0,
                    source,
                    now_value,
                    now_value,
                ),
            )
        return subscription_id

    def current_user_subscriptions(self, *, user_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT subscription_id, user_id, plan_code, status,
                       current_period_start, current_period_end,
                       cancel_at_period_end, source, created_at, updated_at
                FROM user_subscriptions
                WHERE user_id = ? AND status IN ('active', 'trialing')
                ORDER BY updated_at DESC, subscription_id DESC
                """,
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def admin_grant_subscription(
        self,
        *,
        user_id: str,
        plan_code: str,
        current_period_end: float | None = None,
        subscription_id: str | None = None,
        now: float | None = None,
    ) -> str:
        if not user_id or not plan_code:
            raise StorageError("invalid subscription grant")
        now_value = time.time() if now is None else now
        subscription_id = subscription_id or f"sub_{uuid.uuid4().hex}"
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """
                UPDATE user_subscriptions
                SET status = 'cancelled',
                    cancel_at_period_end = 0,
                    updated_at = ?
                WHERE user_id = ? AND status IN ('active', 'trialing')
                """,
                (now_value, user_id),
            )
            conn.execute(
                """
                INSERT INTO user_subscriptions(
                  subscription_id, user_id, plan_code, status,
                  current_period_start, current_period_end, cancel_at_period_end,
                  source, created_at, updated_at
                )
                VALUES (?, ?, ?, 'active', ?, ?, 0, 'admin', ?, ?)
                """,
                (
                    subscription_id,
                    user_id,
                    plan_code,
                    now_value,
                    current_period_end,
                    now_value,
                    now_value,
                ),
            )
        return subscription_id

    def admin_revoke_current_subscriptions(
        self,
        *,
        user_id: str,
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            rows = conn.execute(
                """
                SELECT subscription_id, user_id, plan_code, status,
                       current_period_start, current_period_end,
                       cancel_at_period_end, source, created_at, updated_at
                FROM user_subscriptions
                WHERE user_id = ? AND status IN ('active', 'trialing')
                ORDER BY updated_at DESC, subscription_id DESC
                """,
                (user_id,),
            ).fetchall()
            conn.execute(
                """
                UPDATE user_subscriptions
                SET status = 'cancelled',
                    cancel_at_period_end = 0,
                    updated_at = ?
                WHERE user_id = ? AND status IN ('active', 'trialing')
                """,
                (now_value, user_id),
            )
        return [dict(row) for row in rows]

    def create_promotion(
        self,
        *,
        promotion_id: str,
        name: str,
        promotion_type: str,
        value: dict[str, Any],
        starts_at: float,
        ends_at: float,
        eligible_plan_codes: list[str],
        eligible_billing_intervals: list[str] | None = None,
        code_normalized: str | None = None,
        display_label: str | None = None,
        currency: str | None = None,
        max_redemptions: int | None = None,
        max_redemptions_per_user: int = 1,
        eligible_user_segments: list[str] | None = None,
        stacking_policy: str = "exclusive",
        status: str = "active",
        now: float | None = None,
    ) -> str:
        if status not in {"draft", "active", "paused", "expired", "archived"}:
            raise StorageError("invalid promotion status")
        if promotion_type not in {"percentage_off", "amount_off", "trial_days", "intro_price", "coupon_code"}:
            raise StorageError("invalid promotion type")
        if stacking_policy != "exclusive":
            raise StorageError("invalid promotion stacking policy")
        if ends_at <= starts_at:
            raise StorageError("promotion ends_at must be after starts_at")
        if max_redemptions is not None and max_redemptions < 0:
            raise StorageError("invalid max_redemptions")
        if max_redemptions_per_user < 1:
            raise StorageError("invalid max_redemptions_per_user")
        intervals = eligible_billing_intervals or ["month"]
        if not eligible_plan_codes or any(not isinstance(item, str) or not item for item in eligible_plan_codes):
            raise StorageError("invalid eligible plan codes")
        if not intervals or any(not isinstance(item, str) or not item for item in intervals):
            raise StorageError("invalid eligible billing intervals")
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO promotions(
                  promotion_id, code_normalized, name, display_label,
                  promotion_type, value_json, currency, starts_at, ends_at,
                  max_redemptions, max_redemptions_per_user,
                  eligible_plan_codes_json, eligible_billing_intervals_json,
                  eligible_user_segments_json,
                  stacking_policy, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    promotion_id,
                    code_normalized,
                    name,
                    display_label,
                    promotion_type,
                    json.dumps(value, ensure_ascii=False, sort_keys=True),
                    currency,
                    starts_at,
                    ends_at,
                    max_redemptions,
                    max_redemptions_per_user,
                    json.dumps(eligible_plan_codes, ensure_ascii=False, sort_keys=True),
                    json.dumps(intervals, ensure_ascii=False, sort_keys=True),
                    json.dumps(eligible_user_segments or [], ensure_ascii=False, sort_keys=True),
                    stacking_policy,
                    status,
                    now_value,
                    now_value,
                ),
            )
        return promotion_id

    def get_promotion_by_code(self, *, code_normalized: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM promotions WHERE code_normalized = ?",
                (code_normalized,),
            ).fetchone()
        return _promotion_row(row) if row else None

    def get_promotion_by_id(self, *, promotion_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM promotions WHERE promotion_id = ?",
                (promotion_id,),
            ).fetchone()
        return _promotion_row(row) if row else None

    def update_promotion_status(
        self,
        *,
        promotion_id: str,
        status: str,
        now: float | None = None,
    ) -> dict[str, Any] | None:
        if status not in {"paused", "archived"}:
            raise StorageError("invalid promotion status")
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            before = conn.execute(
                "SELECT * FROM promotions WHERE promotion_id = ?",
                (promotion_id,),
            ).fetchone()
            if before is None:
                return None
            conn.execute(
                """
                UPDATE promotions
                SET status = ?, updated_at = ?
                WHERE promotion_id = ?
                """,
                (status, now_value, promotion_id),
            )
            after = conn.execute(
                "SELECT * FROM promotions WHERE promotion_id = ?",
                (promotion_id,),
            ).fetchone()
        return _promotion_row(after) if after else None

    def list_promotions(self, *, include_archived: bool = False) -> list[dict[str, Any]]:
        predicate = "" if include_archived else "WHERE status != 'archived'"
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT *
                FROM promotions
                {predicate}
                ORDER BY updated_at DESC, promotion_id ASC
                """
            ).fetchall()
        return [_promotion_row(row) for row in rows]

    def update_promotion_admin(
        self,
        *,
        promotion_id: str,
        actor_hash: str,
        reason: str,
        status: str | None = None,
        max_redemptions: int | None = None,
        starts_at: float | None = None,
        ends_at: float | None = None,
        now: float | None = None,
    ) -> dict[str, Any] | None:
        safe_reason = _audit_reason(reason)
        if status is not None and status not in {"draft", "active", "paused", "expired", "archived"}:
            raise StorageError("invalid promotion status")
        if max_redemptions is not None and max_redemptions < 0:
            raise StorageError("invalid max_redemptions")
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            before_row = conn.execute(
                "SELECT * FROM promotions WHERE promotion_id = ?",
                (promotion_id,),
            ).fetchone()
            if before_row is None:
                return None
            before = _promotion_row(before_row)
            next_status = status if status is not None else str(before["status"])
            next_max = max_redemptions if max_redemptions is not None else before.get("max_redemptions")
            next_starts = starts_at if starts_at is not None else float(before["starts_at"])
            next_ends = ends_at if ends_at is not None else float(before["ends_at"])
            if next_ends <= next_starts:
                raise StorageError("promotion ends_at must be after starts_at")
            conn.execute(
                """
                UPDATE promotions
                SET status = ?, max_redemptions = ?, starts_at = ?, ends_at = ?, updated_at = ?
                WHERE promotion_id = ?
                """,
                (next_status, next_max, next_starts, next_ends, now_value, promotion_id),
            )
            after_row = conn.execute(
                "SELECT * FROM promotions WHERE promotion_id = ?",
                (promotion_id,),
            ).fetchone()
            if after_row is None:
                raise StorageError("promotion update failed")
            after = _promotion_row(after_row)
            self._record_commercial_audit_conn(
                conn,
                actor_hash=actor_hash,
                action="promotion_updated",
                target_type="promotion",
                target_id=promotion_id,
                reason=safe_reason,
                before=_promotion_audit_snapshot(before),
                after=_promotion_audit_snapshot(after),
                now=now_value,
            )
        return after

    def promotion_redemption_counts(
        self,
        *,
        promotion_id: str,
        user_id: str,
        target_plan_code: str,
        billing_interval: str,
    ) -> dict[str, int]:
        with self.connect() as conn:
            global_row = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM promotion_redemptions
                WHERE promotion_id = ? AND status IN ('reserved', 'redeemed')
                """,
                (promotion_id,),
            ).fetchone()
            user_row = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM promotion_redemptions
                WHERE user_id = ? AND promotion_id = ?
                  AND target_plan_code = ? AND billing_interval = ?
                  AND status IN ('reserved', 'redeemed')
                """,
                (user_id, promotion_id, target_plan_code, billing_interval),
            ).fetchone()
        return {
            "global": int(global_row["count"] if global_row else 0),
            "user": int(user_row["count"] if user_row else 0),
        }

    def create_promotion_redemption(
        self,
        *,
        user_id: str,
        promotion_id: str,
        target_plan_code: str,
        billing_interval: str,
        max_redemptions: int | None = None,
        max_redemptions_per_user: int = 1,
        status: str = "redeemed",
        redemption_id: str | None = None,
        now: float | None = None,
    ) -> tuple[str, bool]:
        if status not in {"reserved", "redeemed"}:
            raise StorageError("invalid promotion redemption status")
        if max_redemptions is not None and max_redemptions < 0:
            raise StorageError("invalid max_redemptions")
        if max_redemptions_per_user < 1:
            raise StorageError("invalid max_redemptions_per_user")
        redemption_id = redemption_id or f"red_{uuid.uuid4().hex}"
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                """
                SELECT redemption_id
                FROM promotion_redemptions
                WHERE user_id = ? AND promotion_id = ?
                  AND target_plan_code = ? AND billing_interval = ?
                  AND status IN ('reserved', 'redeemed')
                """,
                (user_id, promotion_id, target_plan_code, billing_interval),
            ).fetchone()
            if existing is not None:
                return str(existing["redemption_id"]), False

            user_count = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM promotion_redemptions
                WHERE user_id = ? AND promotion_id = ? AND status IN ('reserved', 'redeemed')
                """,
                (user_id, promotion_id),
            ).fetchone()
            if int(user_count["count"] if user_count else 0) >= max_redemptions_per_user:
                raise StorageError("promotion user redemption cap exceeded")

            if max_redemptions is not None:
                global_count = conn.execute(
                    """
                    SELECT COUNT(*) AS count
                    FROM promotion_redemptions
                    WHERE promotion_id = ? AND status IN ('reserved', 'redeemed')
                    """,
                    (promotion_id,),
                ).fetchone()
                if int(global_count["count"] if global_count else 0) >= max_redemptions:
                    raise StorageError("promotion global redemption cap exceeded")

            conn.execute(
                """
                INSERT INTO promotion_redemptions(
                  redemption_id, user_id, promotion_id,
                  target_plan_code, billing_interval, status,
                  created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    redemption_id,
                    user_id,
                    promotion_id,
                    target_plan_code,
                    billing_interval,
                    status,
                    now_value,
                    now_value,
                ),
            )
        return redemption_id, True

    def create_checkout_intent(
        self,
        *,
        user_id: str,
        target_plan_code: str,
        billing_interval: str,
        price_snapshot: dict[str, Any],
        promotion_id: str | None = None,
        idempotency_key: str | None = None,
        provider: str = "disabled",
        status: str = "not_available",
        expires_in_seconds: int = 900,
        checkout_id: str | None = None,
        now: float | None = None,
    ) -> tuple[dict[str, Any], bool]:
        if status not in {"not_available", "checkout_created", "expired", "cancelled", "completed"}:
            raise StorageError("invalid checkout status")
        if not target_plan_code or not billing_interval:
            raise StorageError("invalid checkout target")
        _assert_safe_json_payload(price_snapshot)
        now_value = time.time() if now is None else now
        checkout_id = checkout_id or f"chk_{uuid.uuid4().hex}"
        idempotency_hash = sha256_text(idempotency_key) if idempotency_key else None
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if idempotency_hash:
                existing = conn.execute(
                    """
                    SELECT * FROM payment_provider_checkouts
                    WHERE user_id = ? AND idempotency_hash = ?
                    """,
                    (user_id, idempotency_hash),
                ).fetchone()
                if existing is not None:
                    return _checkout_row(existing), False
            conn.execute(
                """
                INSERT INTO payment_provider_checkouts(
                  checkout_id, user_id, target_plan_code, billing_interval,
                  promotion_id, idempotency_hash, provider, status,
                  price_snapshot_json, created_at, updated_at, expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkout_id,
                    user_id,
                    target_plan_code,
                    billing_interval,
                    promotion_id,
                    idempotency_hash,
                    provider,
                    status,
                    json.dumps(price_snapshot, ensure_ascii=False, sort_keys=True),
                    now_value,
                    now_value,
                    now_value + max(1, int(expires_in_seconds)),
                ),
            )
            row = conn.execute(
                "SELECT * FROM payment_provider_checkouts WHERE checkout_id = ?",
                (checkout_id,),
            ).fetchone()
        if row is None:
            raise StorageError("checkout insert failed")
        return _checkout_row(row), True

    def cancel_current_user_subscriptions(
        self,
        *,
        user_id: str,
        actor_hash: str,
        reason: str,
        now: float | None = None,
    ) -> int:
        safe_reason = _audit_reason(reason)
        now_value = time.time() if now is None else now
        target_hash = sha256_text(user_id)
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            before_rows = conn.execute(
                """
                SELECT subscription_id, plan_code, status, current_period_end, cancel_at_period_end
                FROM user_subscriptions
                WHERE user_id = ? AND status IN ('active', 'trialing')
                ORDER BY updated_at DESC, subscription_id DESC
                """,
                (user_id,),
            ).fetchall()
            cursor = conn.execute(
                """
                UPDATE user_subscriptions
                SET status = 'cancelled', source = 'admin', updated_at = ?
                WHERE user_id = ? AND status IN ('active', 'trialing')
                """,
                (now_value, user_id),
            )
            after_rows = conn.execute(
                """
                SELECT subscription_id, plan_code, status, current_period_end, cancel_at_period_end
                FROM user_subscriptions
                WHERE user_id = ?
                ORDER BY updated_at DESC, subscription_id DESC
                """,
                (user_id,),
            ).fetchall()
            self._record_commercial_audit_conn(
                conn,
                actor_hash=actor_hash,
                action="subscription_revoked",
                target_type="user_subscription",
                target_id=target_hash,
                reason=safe_reason,
                before={"subscriptions": [_subscription_audit_snapshot(dict(row)) for row in before_rows]},
                after={"subscriptions": [_subscription_audit_snapshot(dict(row)) for row in after_rows]},
                now=now_value,
            )
        return int(cursor.rowcount)

    def record_commercial_audit(
        self,
        *,
        actor_hash: str,
        action: str,
        target_type: str,
        target_id: str,
        reason: str,
        before: dict[str, Any],
        after: dict[str, Any],
        now: float | None = None,
    ) -> str:
        safe_reason = _audit_reason(reason)
        now_value = time.time() if now is None else now
        with self.connect() as conn:
            return self._record_commercial_audit_conn(
                conn,
                actor_hash=actor_hash,
                action=action,
                target_type=target_type,
                target_id=target_id,
                reason=safe_reason,
                before=before,
                after=after,
                now=now_value,
            )

    def _record_commercial_audit_conn(
        self,
        conn: sqlite3.Connection,
        *,
        actor_hash: str,
        action: str,
        target_type: str,
        target_id: str,
        reason: str,
        before: dict[str, Any],
        after: dict[str, Any],
        now: float,
    ) -> str:
        _assert_safe_json_payload(before)
        _assert_safe_json_payload(after)
        audit_id = f"audit_{uuid.uuid4().hex}"
        conn.execute(
            """
            INSERT INTO commercial_audit_log(
              audit_id, actor_hash, action, target_type, target_id,
              reason_hash, before_json, after_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                str(actor_hash)[:128],
                str(action)[:64],
                str(target_type)[:64],
                str(target_id)[:128],
                sha256_text(reason),
                json.dumps(before, ensure_ascii=False, sort_keys=True),
                json.dumps(after, ensure_ascii=False, sort_keys=True),
                now,
            ),
        )
        return audit_id

    def record_billing_event(
        self,
        *,
        event_type: str,
        user_id: str,
        payload: dict[str, Any],
        checkout_id: str | None = None,
        subscription_id: str | None = None,
        promotion_id: str | None = None,
        event_id: str | None = None,
        now: float | None = None,
    ) -> str:
        allowed = {
            "checkout_not_available",
            "checkout_created",
            "checkout_completed",
            "payment_failed",
            "promotion_redeemed",
            "subscription_created",
            "subscription_changed",
            "subscription_cancelled",
        }
        if event_type not in allowed:
            raise StorageError("invalid billing event type")
        _assert_safe_json_payload(payload)
        event_id = event_id or f"evt_{uuid.uuid4().hex}"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO billing_events(
                  event_id, event_type, user_id, checkout_id,
                  subscription_id, promotion_id, payload_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event_type,
                    user_id,
                    checkout_id,
                    subscription_id,
                    promotion_id,
                    json.dumps(payload, ensure_ascii=False, sort_keys=True),
                    time.time() if now is None else now,
                ),
            )
        return event_id

    def create_session(
        self,
        *,
        session_hash: str,
        csrf_hash: str,
        expires_at: float,
        owner_hash: str | None = None,
        abuse_key: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions(
                  session_hash, csrf_hash, created_at, expires_at, owner_hash, abuse_key
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session_hash,
                    csrf_hash,
                    time.time(),
                    expires_at,
                    owner_hash,
                    abuse_key,
                ),
            )

    def get_session(self, session_hash: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_hash = ?", (session_hash,)).fetchone()
        return dict(row) if row else None

    def revoke_session_and_cancel_requests(
        self,
        *,
        session_hash: str,
        revoked_at: float | None = None,
    ) -> list[str]:
        """Atomically revoke a session and make its non-terminal results unreadable."""
        now = time.time() if revoked_at is None else revoked_at
        nonterminal = ("accepted", "queued", "processing", "running")
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            session = conn.execute(
                "SELECT session_hash FROM sessions WHERE session_hash = ?",
                (session_hash,),
            ).fetchone()
            if session is None:
                raise StorageError("session not found")
            rows = conn.execute(
                """
                SELECT request_id FROM request_status
                WHERE session_hash = ? AND status IN (?, ?, ?, ?)
                """,
                (session_hash, *nonterminal),
            ).fetchall()
            conn.execute(
                "UPDATE sessions SET revoked_at = COALESCE(revoked_at, ?) WHERE session_hash = ?",
                (now, session_hash),
            )
            conn.execute(
                """
                UPDATE request_status
                SET status = 'cancelled', updated_at = ?, result_json = '{}',
                    error_class = 'session_revoked', stage = 'cancelled',
                    stage_updated_at = ?, queue_position = NULL,
                    estimated_wait_seconds = NULL
                WHERE session_hash = ? AND status IN (?, ?, ?, ?)
                """,
                (now, now, session_hash, *nonterminal),
            )
        return [str(row["request_id"]) for row in rows]

    def remember_idempotency(self, *, session_hash: str, idempotency_hash: str, request_id: str) -> str:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO idempotency(session_hash, idempotency_hash, request_id, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_hash, idempotency_hash) DO NOTHING
                """,
                (session_hash, idempotency_hash, request_id, time.time()),
            )
            winner = conn.execute(
                "SELECT request_id FROM idempotency WHERE session_hash = ? AND idempotency_hash = ?",
                (session_hash, idempotency_hash),
            ).fetchone()
            return str(winner["request_id"])

    def claim_request_for_active_session(
        self,
        *,
        session_hash: str,
        idempotency_hash: str,
        request_id: str,
        now: float | None = None,
    ) -> tuple[str, bool]:
        """Atomically check session activity and claim an idempotent request."""
        current = time.time() if now is None else now
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            active = conn.execute(
                """
                SELECT 1 FROM sessions
                WHERE session_hash = ? AND revoked_at IS NULL AND expires_at > ?
                """,
                (session_hash, current),
            ).fetchone()
            if active is None:
                raise SessionInactive("session inactive")
            conn.execute(
                """
                INSERT INTO idempotency(session_hash, idempotency_hash, request_id, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_hash, idempotency_hash) DO NOTHING
                """,
                (session_hash, idempotency_hash, request_id, current),
            )
            winner = str(
                conn.execute(
                    """
                    SELECT request_id FROM idempotency
                    WHERE session_hash = ? AND idempotency_hash = ?
                    """,
                    (session_hash, idempotency_hash),
                ).fetchone()["request_id"]
            )
            created = winner == request_id
            if created:
                conn.execute(
                    """
                    INSERT INTO request_status(
                      request_id, session_hash, status, safe_trace_id,
                      created_at, updated_at, result_json, error_class,
                      stage, stage_updated_at
                    ) VALUES (?, ?, 'accepted', '', ?, ?, '{}', '', 'accepted', ?)
                    """,
                    (winner, session_hash, current, current, current),
                )
        return winner, created

    # Compatibility methods used by the RAG runtime. They live here so there is
    # one SQLite implementation even while callers migrate to the product API.
    def begin_request(self, *, request_id: str, query: str, idempotency_key: str | None = None) -> dict[str, Any]:
        now = int(time.time())
        with self.connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO request_status_legacy
                      (request_id, idempotency_key, query_sha256, status, created_at, updated_at)
                    VALUES (?, ?, ?, 'accepted', ?, ?)
                    """,
                    (request_id, idempotency_key, sha256_text(query), now, now),
                )
            except sqlite3.IntegrityError:
                if not idempotency_key:
                    raise
                row = conn.execute(
                    "SELECT request_id, status FROM request_status_legacy WHERE idempotency_key = ?",
                    (idempotency_key,),
                ).fetchone()
                return {"created": False, "request_id": row["request_id"], "status": row["status"]}
        return {"created": True, "request_id": request_id, "status": "accepted"}

    def finish_request(self, *, request_id: str, status: str, response: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE request_status_legacy SET status=?, response_json=?, updated_at=? WHERE request_id=?",
                (status, canonical_json(response), int(time.time()), request_id),
            )

    def request_status(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM request_status_legacy WHERE request_id=?", (request_id,)
            ).fetchone()
        if row is None:
            return None
        return {
            "request_id": row["request_id"],
            "status": row["status"],
            "query_sha256": row["query_sha256"],
            "response": json.loads(row["response_json"]) if row["response_json"] else None,
        }

    def increment_quota(self, *, scope: str, key: str, limit: int, window_seconds: int,
                        now: int | None = None) -> QuotaDecision:
        current = int(time.time() if now is None else now)
        window_start = current - current % window_seconds
        if limit < 1:
            return QuotaDecision(False, 0, limit, window_seconds)
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO quota_counters(scope, key, window_start, count)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(scope, key, window_start) DO UPDATE SET
                  count = count + 1 WHERE count < ?
                """,
                (scope, key, window_start, limit),
            )
            allowed = cursor.rowcount > 0
            count = int(conn.execute(
                "SELECT count FROM quota_counters WHERE scope=? AND key=? AND window_start=?",
                (scope, key, window_start),
            ).fetchone()["count"])
        return QuotaDecision(allowed, count, limit, window_start + window_seconds - current)

    def consume_quota_layers(
        self,
        *,
        layers: tuple[tuple[str, str, int, int], ...],
        now: int | None = None,
    ) -> LayeredQuotaDecision:
        """Consume all quota layers atomically, or consume none on rejection."""
        current = int(time.time() if now is None else now)
        prepared: list[tuple[str, str, int, int, int]] = []
        try:
            with self.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "DELETE FROM quota_counters WHERE window_start < ?",
                    (current - 172_800,),
                )
                row_count = int(
                    conn.execute("SELECT COUNT(*) AS count FROM quota_counters").fetchone()["count"]
                )
                if row_count >= 100_000:
                    return LayeredQuotaDecision(
                        allowed=False,
                        scope="quota_capacity",
                        retry_after_seconds=60,
                    )
                for scope, key, window_seconds, limit in layers:
                    window_start = current - current % window_seconds
                    row = conn.execute(
                        """
                        SELECT count FROM quota_counters
                        WHERE scope = ? AND key = ? AND window_start = ?
                        """,
                        (scope, key, window_start),
                    ).fetchone()
                    count = int(row["count"]) if row else 0
                    if count >= limit:
                        return LayeredQuotaDecision(
                            allowed=False,
                            scope=scope,
                            retry_after_seconds=max(1, window_start + window_seconds - current),
                        )
                    prepared.append((scope, key, window_start, count + 1, window_seconds))
                for scope, key, window_start, count, _ in prepared:
                    conn.execute(
                        """
                        INSERT INTO quota_counters(scope, key, window_start, count)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(scope, key, window_start)
                        DO UPDATE SET count = excluded.count
                        """,
                        (scope, key, window_start, count),
                    )
        except sqlite3.Error as exc:
            raise StorageError("quota storage unavailable") from exc
        return LayeredQuotaDecision(allowed=True)

    def consume_provider_budget(self, *, limit: int, now: int | None = None) -> QuotaDecision:
        return self.increment_quota(
            scope="provider:daily",
            key="global",
            limit=limit,
            window_seconds=86_400,
            now=now,
        )

    def provider_budget_status(self, *, limit: int, now: int | None = None) -> QuotaDecision:
        current = int(time.time() if now is None else now)
        window_start = current - current % 86_400
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT count FROM quota_counters
                WHERE scope = 'provider:daily' AND key = 'global' AND window_start = ?
                """,
                (window_start,),
            ).fetchone()
        count = int(row["count"]) if row else 0
        return QuotaDecision(
            allowed=count < limit,
            count=count,
            limit=limit,
            retry_after_seconds=max(1, window_start + 86_400 - current),
        )

    def open_provider_breaker(
        self,
        *,
        reason: str,
        retry_after_seconds: int,
        now: float | None = None,
    ) -> None:
        current = time.time() if now is None else now
        bounded_retry = min(3600, max(1, int(retry_after_seconds)))
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO provider_breaker(name, open_until, reason, updated_at)
                VALUES ('global', ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                  open_until = MAX(provider_breaker.open_until, excluded.open_until),
                  reason = excluded.reason,
                  updated_at = excluded.updated_at
                """,
                (current + bounded_retry, reason, current),
            )

    def provider_breaker_status(self, *, now: float | None = None) -> tuple[bool, int]:
        current = time.time() if now is None else now
        with self.connect() as conn:
            row = conn.execute(
                "SELECT open_until FROM provider_breaker WHERE name = 'global'"
            ).fetchone()
        if not row or float(row["open_until"]) <= current:
            return False, 0
        return True, max(1, int(float(row["open_until"]) - current))

    def transition_request(
        self,
        *,
        request_id: str,
        from_statuses: tuple[str, ...],
        to_status: str,
        result: dict[str, Any] | None = None,
        error_class: str = "",
    ) -> bool:
        allowed = {
            "accepted": {"processing", "cancelled", "expired", "rejected", "clarification_pending"},
            "clarification_pending": {"processing", "cancelled", "expired", "rejected"},
            "processing": {
                "completed",
                "refused",
                "failed",
                "expired",
                "cancelled",
                "clarification_pending",
            },
        }
        if not from_statuses or any(to_status not in allowed.get(status, set()) for status in from_statuses):
            return False
        placeholders = ",".join("?" for _ in from_statuses)
        safe_result = safe_result_payload(result or {})
        now = time.time()
        stage = _stage_for_status(to_status)
        queue_position = None if to_status in TERMINAL_STATUSES else None
        estimated_wait_seconds = None if to_status in TERMINAL_STATUSES else None
        with self.connect() as conn:
            cursor = conn.execute(
                f"""
                UPDATE request_status
                SET status = ?, updated_at = ?, result_json = ?, error_class = ?,
                    stage = ?, stage_updated_at = ?,
                    queue_position = ?, estimated_wait_seconds = ?
                WHERE request_id = ? AND status IN ({placeholders})
                """,
                (
                    to_status,
                    now,
                    json.dumps(safe_result, ensure_ascii=False, sort_keys=True),
                    error_class,
                    stage,
                    now,
                    queue_position,
                    estimated_wait_seconds,
                    request_id,
                    *from_statuses,
                ),
            )
        return cursor.rowcount == 1

    def update_request_stage(
        self,
        *,
        request_id: str,
        from_statuses: tuple[str, ...],
        stage: str,
        queue_position: int | None = None,
        estimated_wait_seconds: int | None = None,
    ) -> bool:
        if stage not in REQUEST_STAGES:
            raise StorageError(f"unsupported request stage: {stage}")
        if not from_statuses:
            return False
        placeholders = ",".join("?" for _ in from_statuses)
        now = time.time()
        bounded_position = None if queue_position is None else max(0, int(queue_position))
        bounded_wait = None if estimated_wait_seconds is None else max(0, int(estimated_wait_seconds))
        with self.connect() as conn:
            cursor = conn.execute(
                f"""
                UPDATE request_status
                SET stage = ?, stage_updated_at = ?,
                    queue_position = ?, estimated_wait_seconds = ?,
                    updated_at = ?
                WHERE request_id = ? AND status IN ({placeholders})
                """,
                (
                    stage,
                    now,
                    bounded_position,
                    bounded_wait,
                    now,
                    request_id,
                    *from_statuses,
                ),
            )
        return cursor.rowcount == 1

    def expire_inflight_requests(self) -> int:
        with self.connect() as conn:
            cursor = conn.execute(
                """
                UPDATE request_status
                SET status = 'expired', updated_at = ?, result_json = '{}',
                    error_class = 'worker_restart', stage = 'expired',
                    stage_updated_at = ?, queue_position = NULL,
                    estimated_wait_seconds = NULL
                WHERE status IN ('accepted', 'processing', 'clarification_pending')
                """,
                (time.time(), time.time()),
            )
        return int(cursor.rowcount)

    def set_cached_answer(self, *, cache_key: str, source_fingerprint: str,
                          value: dict[str, Any], ttl_seconds: int, now: int | None = None) -> None:
        current = int(time.time() if now is None else now)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO verified_answer_cache_legacy
                  (cache_key, value_json, source_fingerprint, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET value_json=excluded.value_json,
                  source_fingerprint=excluded.source_fingerprint,
                  created_at=excluded.created_at, expires_at=excluded.expires_at
                """,
                (cache_key, canonical_json(value), source_fingerprint, current, current + ttl_seconds),
            )

    def _get_legacy_cached_answer(self, *, cache_key: str, source_fingerprint: str,
                                  now: int | None = None) -> dict[str, Any] | None:
        current = int(time.time() if now is None else now)
        with self.connect() as conn:
            row = conn.execute(
                """SELECT value_json FROM verified_answer_cache_legacy
                   WHERE cache_key=? AND source_fingerprint=? AND expires_at>?""",
                (cache_key, source_fingerprint, current),
            ).fetchone()
        return json.loads(row["value_json"]) if row else None

    def set_request_status(
        self,
        *,
        request_id: str,
        session_hash: str,
        status: str,
        safe_trace_id: str = "",
        result: dict[str, Any] | None = None,
        error_class: str = "",
    ) -> None:
        now = time.time()
        safe_result = safe_result_payload(result or {})
        stage = _stage_for_status(status)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO request_status(
                  request_id, session_hash, status, safe_trace_id,
                  created_at, updated_at, result_json, error_class,
                  stage, stage_updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                  status=excluded.status,
                  safe_trace_id=excluded.safe_trace_id,
                  updated_at=excluded.updated_at,
                  result_json=excluded.result_json,
                  error_class=excluded.error_class,
                  stage=excluded.stage,
                  stage_updated_at=excluded.stage_updated_at
                WHERE request_status.status IN ('accepted', 'queued', 'processing', 'running')
                """,
                (
                    request_id,
                    session_hash,
                    status,
                    safe_trace_id,
                    now,
                    now,
                    json.dumps(safe_result, ensure_ascii=False, sort_keys=True),
                    error_class,
                    stage,
                    now,
                ),
            )

    def get_request_status(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM request_status WHERE request_id = ?", (request_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        data["result"] = json.loads(data.pop("result_json") or "{}")
        data["stage"] = _normalize_stage(data.get("stage"), data.get("status"))
        data["stage_updated_at"] = data.get("stage_updated_at") or data.get("updated_at")
        position = data.pop("queue_position", None)
        wait_seconds = data.pop("estimated_wait_seconds", None)
        data["queue"] = {
            "position": position if position is None else max(0, int(position)),
            "estimated_wait_seconds": wait_seconds if wait_seconds is None else max(0, int(wait_seconds)),
        }
        return data

    def cache_verified_answer(self, *, cache_key: str, corpus_fingerprint: str, verifier_version: str, answer: dict[str, Any], expires_at: float) -> None:
        safe_answer = safe_result_payload(answer)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verified_answer_cache(cache_key, corpus_fingerprint, verifier_version, answer_json, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cache_key, corpus_fingerprint, verifier_version, json.dumps(safe_answer, ensure_ascii=False, sort_keys=True), time.time(), expires_at),
            )

    def get_cached_answer(
        self,
        *,
        cache_key: str,
        corpus_fingerprint: str | None = None,
        verifier_version: str | None = None,
        source_fingerprint: str | None = None,
        now: int | None = None,
    ) -> dict[str, Any] | None:
        if source_fingerprint is not None:
            return self._get_legacy_cached_answer(
                cache_key=cache_key, source_fingerprint=source_fingerprint, now=now
            )
        if corpus_fingerprint is None or verifier_version is None:
            raise TypeError("corpus_fingerprint and verifier_version are required")
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT answer_json FROM verified_answer_cache
                WHERE cache_key = ? AND corpus_fingerprint = ? AND verifier_version = ? AND expires_at > ?
                """,
                (cache_key, corpus_fingerprint, verifier_version, time.time()),
            ).fetchone()
        return json.loads(row["answer_json"]) if row else None

    def count_rows(self, table: str) -> int:
        if table not in REQUIRED_TABLES:
            raise StorageError(f"unsafe table count requested: {table}")
        with self.connect() as conn:
            row = conn.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()
        return int(row["count"])

    def request_status_counts(self) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS count FROM request_status GROUP BY status"
            ).fetchall()
        return {str(row["status"]): int(row["count"]) for row in rows}

    def count_active_alerts(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM alert_state WHERE resolved_at IS NULL").fetchone()
        return int(row["count"])

    def record_alert_sent(self, *, fingerprint: str, level: str, sent_at: float | None = None) -> None:
        now = time.time() if sent_at is None else sent_at
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO alert_state(fingerprint, level, last_sent_at, resolved_at)
                VALUES (?, ?, ?, NULL)
                ON CONFLICT(fingerprint) DO UPDATE SET
                  level=excluded.level,
                  last_sent_at=excluded.last_sent_at,
                  resolved_at=NULL
                """,
                (fingerprint, level, now),
            )

    def record_alert_recovered(self, *, fingerprint: str, resolved_at: float | None = None) -> None:
        now = time.time() if resolved_at is None else resolved_at
        with self.connect() as conn:
            conn.execute(
                "UPDATE alert_state SET resolved_at = ? WHERE fingerprint = ?",
                (now, fingerprint),
            )

    def record_safe_audit(
        self,
        *,
        event_code: str,
        actor_hash: str = "",
        safe_trace_id: str = "",
        details: dict[str, Any] | None = None,
        created_at: float | None = None,
    ) -> str:
        if event_code not in SAFE_AUDIT_EVENT_CODES:
            raise StorageError("unsafe audit event code")
        safe_details = _safe_audit_details(details or {})
        event_id = str(uuid.uuid4())
        now = time.time() if created_at is None else created_at
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO safe_audit_events(
                  event_id, event_code, actor_hash, safe_trace_id, details_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event_code,
                    actor_hash[:128],
                    safe_trace_id[:128],
                    json.dumps(safe_details, ensure_ascii=False, sort_keys=True),
                    now,
                ),
            )
        return event_id

    def upsert_feedback(
        self,
        *,
        session_hash: str,
        request_id: str,
        rating: str,
        categories: list[str],
        expires_at: float,
        created_at: float | None = None,
    ) -> str:
        if rating not in {"like", "dislike"}:
            raise StorageError("invalid feedback rating")
        feedback_id = str(uuid.uuid4())
        now = time.time() if created_at is None else created_at
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO feedback(
                  feedback_id, session_hash, request_id, rating,
                  categories_json, comment_redacted, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, NULL, ?, ?)
                ON CONFLICT(session_hash, request_id) DO UPDATE SET
                  rating=excluded.rating,
                  categories_json=excluded.categories_json,
                  comment_redacted=NULL,
                  expires_at=excluded.expires_at,
                  created_at=excluded.created_at
                """,
                (
                    feedback_id,
                    session_hash,
                    request_id,
                    rating,
                    json.dumps(categories, ensure_ascii=False, sort_keys=True),
                    expires_at,
                    now,
                ),
            )
            row = conn.execute(
                """
                SELECT feedback_id FROM feedback
                WHERE session_hash = ? AND request_id = ?
                """,
                (session_hash, request_id),
            ).fetchone()
        return str(row["feedback_id"])

    def enqueue_product_reporting_retry(
        self,
        *,
        kind: str,
        dedupe_key: str,
        payload: dict[str, Any],
        ttl_seconds: int = 86_400,
        max_rows: int = 1000,
        error_class: str = "supabase_unavailable",
        now: float | None = None,
    ) -> tuple[str, int]:
        if kind not in {"interaction_usage", "feedback"}:
            raise StorageError("invalid product retry kind")
        dedupe_key = str(dedupe_key).strip()
        if not dedupe_key or len(dedupe_key) > 256:
            raise StorageError("invalid product retry dedupe key")
        safe_payload = safe_result_payload(payload)
        retry_id = str(uuid.uuid4())
        current = time.time() if now is None else now
        expires_at = current + max(60, min(int(ttl_seconds), 7 * 86_400))
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO product_reporting_retry(
                  retry_id, kind, dedupe_key, payload_json, created_at, updated_at,
                  expires_at, retry_count, last_error_class
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(kind, dedupe_key) DO UPDATE SET
                  payload_json=excluded.payload_json,
                  updated_at=excluded.updated_at,
                  expires_at=excluded.expires_at,
                  retry_count=product_reporting_retry.retry_count + 1,
                  last_error_class=excluded.last_error_class
                """,
                (
                    retry_id,
                    kind,
                    dedupe_key,
                    json.dumps(safe_payload, ensure_ascii=False, sort_keys=True),
                    current,
                    current,
                    expires_at,
                    str(error_class)[:80],
                ),
            )
            dropped = 0
            if max_rows > 0:
                overflow = conn.execute(
                    """
                    SELECT retry_id FROM product_reporting_retry
                    ORDER BY updated_at DESC, retry_id DESC
                    LIMIT -1 OFFSET ?
                    """,
                    (int(max_rows),),
                ).fetchall()
                if overflow:
                    ids = [str(row["retry_id"]) for row in overflow]
                    placeholders = ",".join("?" for _ in ids)
                    cursor = conn.execute(
                        f"DELETE FROM product_reporting_retry WHERE retry_id IN ({placeholders})",
                        ids,
                    )
                    dropped = int(cursor.rowcount)
            row = conn.execute(
                "SELECT retry_id FROM product_reporting_retry WHERE kind = ? AND dedupe_key = ?",
                (kind, dedupe_key),
            ).fetchone()
        return str(row["retry_id"]), dropped

    def product_reporting_retry_summary(self, *, now: float | None = None) -> dict[str, Any]:
        current = time.time() if now is None else now
        with self.connect() as conn:
            expired = conn.execute(
                "DELETE FROM product_reporting_retry WHERE expires_at <= ?",
                (current,),
            ).rowcount
            rows = conn.execute(
                """
                SELECT kind, COUNT(*) AS count, COALESCE(MAX(retry_count), 0) AS max_retry_count
                FROM product_reporting_retry
                GROUP BY kind
                """
            ).fetchall()
            total = conn.execute(
                "SELECT COUNT(*) AS count FROM product_reporting_retry"
            ).fetchone()
        by_kind = {
            str(row["kind"]): {
                "count": int(row["count"]),
                "max_retry_count": int(row["max_retry_count"]),
            }
            for row in rows
        }
        return {
            "queued": int(total["count"]) if total else 0,
            "expired_dropped": int(expired),
            "by_kind": by_kind,
        }

    def cleanup_expired(
        self,
        *,
        now: float | None = None,
        audit_before: float | None = None,
        session_ttl_seconds: int | None = None,
        request_result_ttl_seconds: int | None = None,
        idempotency_ttl_seconds: int | None = None,
        quota_ttl_seconds: int | None = None,
        feedback_ttl_seconds: int | None = None,
        audit_ttl_seconds: int | None = None,
        cache_ttl_seconds: int | None = None,
    ) -> dict[str, int]:
        current = time.time() if now is None else now
        deleted: dict[str, int] = {}
        audit_cutoff = audit_before
        if audit_cutoff is None and audit_ttl_seconds is not None:
            audit_cutoff = current - audit_ttl_seconds
        with self.connect() as conn:
            steps: list[tuple[str, str, tuple[Any, ...]]] = [
                ("verified_answer_cache", "expires_at <= ?", (current,)),
                ("verified_answer_cache_legacy", "expires_at <= ?", (current,)),
                ("feedback", "expires_at <= ?", (current,)),
                ("product_reporting_retry", "expires_at <= ?", (current,)),
            ]
            if cache_ttl_seconds is not None:
                steps.extend(
                    [
                        ("verified_answer_cache", "created_at <= ?", (current - cache_ttl_seconds,)),
                        ("verified_answer_cache_legacy", "created_at <= ?", (current - cache_ttl_seconds,)),
                    ]
                )
            if feedback_ttl_seconds is not None:
                steps.append(("feedback", "created_at <= ?", (current - feedback_ttl_seconds,)))
            if request_result_ttl_seconds is not None:
                steps.append(
                    (
                        "request_status",
                        "status IN ('completed','refused','failed','expired','cancelled','rejected') AND updated_at <= ?",
                        (current - request_result_ttl_seconds,),
                    )
                )
            if idempotency_ttl_seconds is not None:
                steps.append(("idempotency", "created_at <= ?", (current - idempotency_ttl_seconds,)))
            if quota_ttl_seconds is not None:
                steps.extend(
                    [
                        ("quota_counters", "window_start <= ?", (int(current - quota_ttl_seconds),)),
                        ("project_quota_counters", "window_start <= ?", (int(current - quota_ttl_seconds),)),
                        ("session_quota_counters", "window_start <= ?", (int(current - quota_ttl_seconds),)),
                    ]
                )
            if audit_cutoff is not None:
                steps.append(("safe_audit_events", "created_at <= ?", (audit_cutoff,)))
            if session_ttl_seconds is not None:
                steps.append(
                    (
                        "sessions",
                        "(expires_at <= ? OR revoked_at <= ?) AND NOT EXISTS (SELECT 1 FROM request_status WHERE request_status.session_hash = sessions.session_hash)",
                        (current - session_ttl_seconds, current - session_ttl_seconds),
                    )
                )
            for table, predicate, params in steps:
                before = int(conn.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE {predicate}", params).fetchone()["count"])
                conn.execute(f"DELETE FROM {table} WHERE {predicate}", params)
                deleted[table] = deleted.get(table, 0) + before
        return deleted

    def checkpoint_wal(self) -> dict[str, int]:
        with self.connect() as conn:
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        return {"busy": int(row[0]), "log": int(row[1]), "checkpointed": int(row[2])}

    def db_file_sizes(self) -> dict[str, int]:
        return {
            "sqlite_bytes": self.path.stat().st_size if self.path.exists() else 0,
            "wal_bytes": Path(f"{self.path}-wal").stat().st_size if Path(f"{self.path}-wal").exists() else 0,
            "shm_bytes": Path(f"{self.path}-shm").stat().st_size if Path(f"{self.path}-shm").exists() else 0,
        }


def _assert_no_forbidden_columns(conn: sqlite3.Connection) -> None:
    for table_row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        table = str(table_row["name"])
        for column in conn.execute(f"PRAGMA table_info({table})"):
            if str(column["name"]) in FORBIDDEN_CONTENT_COLUMNS:
                raise StorageError(f"forbidden raw-content column in SQLite schema: {table}.{column['name']}")


class suppress_os_error:
    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: Any, exc: BaseException | None, tb: Any) -> bool:
        return isinstance(exc, OSError)


def safe_result_payload(payload: dict[str, Any]) -> dict[str, Any]:
    _assert_safe_json_payload(payload)
    return json.loads(json.dumps(payload, ensure_ascii=False))


def _stage_for_status(status: Any) -> str:
    value = str(status or "")
    if value == "accepted":
        return "accepted"
    if value == "processing":
        return "generating"
    if value == "clarification_pending":
        return "needs_clarification"
    if value in TERMINAL_STATUSES:
        return value
    return "accepted"


def _normalize_stage(stage: Any, status: Any) -> str:
    value = str(stage or "")
    if value in REQUEST_STAGES:
        return value
    return _stage_for_status(status)


def _assert_safe_json_payload(value: Any, *, key: str = "") -> None:
    if key and key.casefold() in FORBIDDEN_PAYLOAD_KEYS:
        raise StorageError(f"forbidden raw-content key: {key}")
    if isinstance(value, dict):
        for child_key, child in value.items():
            _assert_safe_json_payload(child, key=str(child_key))
    elif isinstance(value, list):
        for child in value:
            _assert_safe_json_payload(child)
    else:
        json.dumps(value, ensure_ascii=False)


def _safe_audit_details(details: dict[str, Any]) -> dict[str, Any]:
    if set(details) - SAFE_AUDIT_DETAIL_KEYS:
        raise StorageError("unsafe audit detail key")
    _assert_safe_json_payload(details)
    safe: dict[str, Any] = {}
    for key, value in details.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            safe[key] = value
        elif key == "deleted" and isinstance(value, dict):
            safe[key] = {str(k): int(v) for k, v in value.items() if isinstance(v, int)}
        else:
            safe[key] = str(value)[:128]
    return safe


def _promotion_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["value"] = json.loads(str(data.pop("value_json") or "{}"))
    data["eligible_plan_codes"] = json.loads(str(data.pop("eligible_plan_codes_json") or "[]"))
    data["eligible_billing_intervals"] = json.loads(str(data.pop("eligible_billing_intervals_json") or '["month"]'))
    data["eligible_user_segments"] = json.loads(str(data.pop("eligible_user_segments_json") or "[]"))
    return data


def _checkout_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["price_snapshot"] = json.loads(str(data.pop("price_snapshot_json") or "{}"))
    return data


def _audit_reason(value: str) -> str:
    reason = " ".join(str(value or "").strip().split())
    if len(reason) < 8 or len(reason) > 500:
        raise StorageError("audit reason required")
    return sha256_text(reason)


def _promotion_audit_snapshot(promotion: dict[str, Any]) -> dict[str, Any]:
    return {
        "promotion_id": str(promotion.get("promotion_id") or ""),
        "status": str(promotion.get("status") or ""),
        "promotion_type": str(promotion.get("promotion_type") or ""),
        "starts_at": float(promotion.get("starts_at") or 0),
        "ends_at": float(promotion.get("ends_at") or 0),
        "max_redemptions": promotion.get("max_redemptions"),
        "max_redemptions_per_user": int(promotion.get("max_redemptions_per_user") or 1),
        "eligible_plan_codes": [str(item) for item in promotion.get("eligible_plan_codes") or []],
        "eligible_billing_intervals": [str(item) for item in promotion.get("eligible_billing_intervals") or []],
    }


def _subscription_audit_snapshot(subscription: dict[str, Any]) -> dict[str, Any]:
    return {
        "subscription_id_hash": sha256_text(str(subscription.get("subscription_id") or "")),
        "plan_code": str(subscription.get("plan_code") or ""),
        "status": str(subscription.get("status") or ""),
        "current_period_end": subscription.get("current_period_end"),
        "cancel_at_period_end": int(subscription.get("cancel_at_period_end") or 0),
    }
