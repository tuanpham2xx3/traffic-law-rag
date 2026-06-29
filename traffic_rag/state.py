"""Backward-compatible imports for the canonical SQLite state store."""

from traffic_rag.storage.sqlite import QuotaDecision, SQLiteStore

SQLiteStateStore = SQLiteStore

__all__ = ["QuotaDecision", "SQLiteStateStore"]
