from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import BackupManifestError


@dataclass(frozen=True)
class BackupHealth:
    last_success_at: str | None = None
    age_seconds: int | None = None
    encrypted_size_bytes: int = 0
    integrity_verified: bool = False
    last_restore_drill_at: str | None = None
    restore_drill_age_seconds: int | None = None
    latest_status: str = "missing"

    def as_safe_dict(self) -> dict[str, Any]:
        return {
            "last_success_at": self.last_success_at,
            "age_seconds": self.age_seconds,
            "encrypted_size_bytes": max(0, int(self.encrypted_size_bytes)),
            "integrity_verified": bool(self.integrity_verified),
            "last_restore_drill_at": self.last_restore_drill_at,
            "restore_drill_age_seconds": self.restore_drill_age_seconds,
            "latest_status": self.latest_status,
        }


def backup_health_from_file(path: Path, *, now: datetime | None = None) -> BackupHealth:
    if not path.is_file():
        return BackupHealth()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BackupManifestError("invalid backup health file") from exc
    return backup_health_from_payload(payload, now=now)


def backup_health_from_payload(payload: dict[str, Any], *, now: datetime | None = None) -> BackupHealth:
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    last_success = _optional_utc(payload.get("last_success_at"))
    last_drill = _optional_utc(payload.get("last_restore_drill_at"))
    return BackupHealth(
        last_success_at=_format(last_success),
        age_seconds=(None if last_success is None else max(0, int((current - last_success).total_seconds()))),
        encrypted_size_bytes=max(0, int(payload.get("encrypted_size_bytes") or 0)),
        integrity_verified=bool(payload.get("integrity_verified")),
        last_restore_drill_at=_format(last_drill),
        restore_drill_age_seconds=(None if last_drill is None else max(0, int((current - last_drill).total_seconds()))),
        latest_status=str(payload.get("latest_status") or "missing"),
    )


def evaluate_backup_health(
    health: BackupHealth,
    *,
    max_backup_age_seconds: int = 129600,
    max_restore_drill_age_seconds: int = 691200,
) -> list[str]:
    alerts: list[str] = []
    if not health.integrity_verified or health.last_success_at is None:
        alerts.append("backup_missing_or_unverified")
    elif health.age_seconds is None or health.age_seconds > max_backup_age_seconds:
        alerts.append("backup_stale")
    if health.last_restore_drill_at is None:
        alerts.append("restore_drill_missing")
    elif (
        health.restore_drill_age_seconds is None
        or health.restore_drill_age_seconds > max_restore_drill_age_seconds
    ):
        alerts.append("restore_drill_stale")
    if health.latest_status not in {"ok", "verified"}:
        alerts.append("backup_latest_status_not_ok")
    return list(dict.fromkeys(alerts))


def write_backup_health(path: Path, health: BackupHealth) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(health.as_safe_dict(), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _optional_utc(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str) or not value.endswith("Z"):
        raise BackupManifestError("backup health timestamp must be UTC")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _format(value: datetime | None) -> str | None:
    return None if value is None else value.replace(microsecond=0).isoformat().replace("+00:00", "Z")
