"""Redacted trace helpers for the RF8 experiment."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping


DISALLOWED_TRACE_FIELDS = {
    "raw_query",
    "retrieval_query",
    "full_answer",
    "source_span",
    "raw_chunk_text",
    "provider_payload",
    "messages",
    "prompt",
    "user_id",
    "email",
    "phone",
    "ip_address",
    "access_token",
    "refresh_token",
    "cookie",
    "authorization",
}
REQUIRED_TRACE_FIELDS = {
    "request_id",
    "campaign",
    "node",
    "timestamp",
    "query_type",
    "served_route",
    "fallback_used",
    "issue_count",
    "supported_issue_count",
    "unsupported_issue_count",
    "latency_ms",
    "config_fingerprint",
}


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def trace_row(
    *,
    request_id: str,
    node: str,
    query_type: str,
    served_route: str,
    fallback_used: bool,
    fallback_reason: str | None,
    issue_count: int,
    supported_issue_count: int,
    unsupported_issue_count: int,
    latency_ms: float,
    config_fingerprint: str,
) -> dict[str, Any]:
    return {
        "request_id": request_id,
        "campaign": "RF8",
        "node": node,
        "timestamp": timestamp(),
        "query_type": query_type,
        "served_route": served_route,
        "fallback_used": fallback_used,
        "fallback_reason": fallback_reason,
        "issue_count": issue_count,
        "supported_issue_count": supported_issue_count,
        "unsupported_issue_count": unsupported_issue_count,
        "latency_ms": float(latency_ms),
        "config_fingerprint": config_fingerprint,
    }


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_trace_rows(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    failures = []
    for index, row in enumerate(rows):
        missing = sorted(field for field in REQUIRED_TRACE_FIELDS if field not in row or row.get(field) is None)
        for field in missing:
            failures.append({"index": index, "field": field, "reason": "missing_or_null"})
        for field in sorted(set(row) & DISALLOWED_TRACE_FIELDS):
            failures.append({"index": index, "field": field, "reason": "disallowed_field"})
        if row.get("campaign") != "RF8":
            failures.append({"index": index, "field": "campaign", "reason": "campaign_mismatch"})
    return {
        "trace_schema_valid": not failures,
        "trace_redaction_violation_count": len(failures),
        "no_raw_query_in_trace": all("raw_query" not in row for row in rows),
        "no_raw_chunk_in_trace": all("raw_chunk_text" not in row for row in rows),
        "failures": failures,
    }
