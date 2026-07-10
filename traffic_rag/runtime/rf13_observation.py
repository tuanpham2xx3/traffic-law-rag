"""RF13 live observation log schemas and validators."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from traffic_rag.runtime.rf13_redaction import is_sha256, scan_payload


LIVE_SCHEMA_VERSION = "rf13-live-observation-v1"
ROUTER_SCHEMA_VERSION = "rf13-router-access-v1"
PROVIDER_SCHEMA_VERSION = "rf13-provider-event-v1"
RF11_SCHEMA_VERSION = "rf13-rf11-audit-v1"
ALLOWED_LIVE_FIELDS = {
    "request_id",
    "conversation_id_hash",
    "user_id_hash",
    "route",
    "served_variant",
    "rf11_enabled",
    "source_verdict",
    "citation_count",
    "latency_ms",
    "config_fingerprint",
    "context_fingerprint_present",
    "schema_version",
    "timestamp",
}
REQUIRED_LIVE_FIELDS = ALLOWED_LIVE_FIELDS


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(dict(row), ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_live_row(
    *,
    request_id: str,
    conversation_id_hash: str,
    user_id_hash: str,
    served_variant: str,
    config_fingerprint: str,
    rf11_enabled: bool = True,
    citation_count: int = 3,
    latency_ms: float = 1000.0,
    source_verdict: str = "verified",
    context_fingerprint_present: bool = True,
    route: str = "legal_answer",
) -> dict[str, Any]:
    return {
        "schema_version": LIVE_SCHEMA_VERSION,
        "timestamp": timestamp(),
        "request_id": request_id,
        "conversation_id_hash": conversation_id_hash,
        "user_id_hash": user_id_hash,
        "route": route,
        "served_variant": served_variant,
        "rf11_enabled": bool(rf11_enabled),
        "source_verdict": source_verdict,
        "citation_count": int(citation_count),
        "latency_ms": float(latency_ms),
        "config_fingerprint": config_fingerprint,
        "context_fingerprint_present": bool(context_fingerprint_present),
    }


def validate_live_rows(rows: Iterable[Mapping[str, Any]], *, config_fingerprint: str | None = None) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    normalized = list(rows)
    for index, row in enumerate(normalized, start=1):
        unknown = sorted(set(row) - ALLOWED_LIVE_FIELDS)
        missing = sorted(REQUIRED_LIVE_FIELDS - set(row))
        for key in unknown:
            failures.append({"row": index, "key": key, "reason": "unknown_field"})
        for key in missing:
            failures.append({"row": index, "key": key, "reason": "missing_field"})
        checks = {
            "request_id": isinstance(row.get("request_id"), str) and bool(str(row.get("request_id")).strip()),
            "conversation_id_hash": is_sha256(row.get("conversation_id_hash")),
            "user_id_hash": is_sha256(row.get("user_id_hash")),
            "source_verdict": row.get("source_verdict") in {"verified", "not_required", "blocked"},
            "citation_count": isinstance(row.get("citation_count"), int) and int(row.get("citation_count")) >= 0,
            "latency_ms": isinstance(row.get("latency_ms"), (int, float)) and float(row.get("latency_ms")) >= 0,
            "context_fingerprint_present": row.get("context_fingerprint_present") in {True, False},
            "config_fingerprint": config_fingerprint is None or row.get("config_fingerprint") == config_fingerprint,
        }
        for key, passed in checks.items():
            if not passed:
                failures.append({"row": index, "key": key, "reason": "schema_check_failed"})
        failures.extend({"row": index, **failure} for failure in scan_payload(row, path=f"$[{index}]"))
    return {"valid": not failures, "row_count": len(normalized), "failures": failures}


def live_schema() -> dict[str, Any]:
    return {
        "schema_version": LIVE_SCHEMA_VERSION,
        "allowed_fields": sorted(ALLOWED_LIVE_FIELDS),
        "required_fields": sorted(REQUIRED_LIVE_FIELDS),
        "forbidden_plaintext": [
            "raw query",
            "raw answer",
            "raw decrypted message",
            "raw memory text",
            "provider payload",
            "tokens",
            "cookies",
            "authorization",
        ],
    }
