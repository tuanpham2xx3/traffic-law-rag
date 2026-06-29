"""SQLite storage helpers for Traffic-RAG production."""

from traffic_rag.storage.sqlite import SQLiteStore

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
)

__all__ = ["REQUIRED_TABLES", "SQLiteStore"]
