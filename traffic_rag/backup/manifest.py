"""Safe BE-13 Supabase backup manifest, retention, and health helpers."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


BACKUP_SCHEMA_VERSION = "traffic-rag-supabase-backup-v1"
MANIFEST_SCHEMA_VERSION = BACKUP_SCHEMA_VERSION
REQUIRED_FILE_KINDS = ("roles", "schema", "data")
SAFE_BACKUP_ID_RE = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[A-Za-z0-9._-]{1,80}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SECRET_PATTERNS = (
    re.compile(r"postgres(?:ql)?://", re.IGNORECASE),
    re.compile(r"https://[^/\s]+\.supabase\.co", re.IGNORECASE),
    re.compile(r"\b(?=[A-Za-z0-9+/=]{40,}\b)(?=[A-Za-z0-9+/=]*[+/=])[A-Za-z0-9+/=]+\b"),
    re.compile(r"\b(?:password|secret|token|service[_-]?role|apikey|api[_-]?key|aws[_-]?secret)\b", re.IGNORECASE),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
)
SAFE_EVIDENCE_KEYS = {
    "schema_version",
    "backup_id",
    "created_at",
    "release_id",
    "database_major",
    "migration_count",
    "artifact_count",
    "encrypted_size_bytes",
    "integrity_verified",
    "restore_drill_status",
    "restore_drill_at",
    "rto_seconds",
}


class BackupManifestError(ValueError):
    """Raised when a backup manifest or evidence payload is unsafe/invalid."""


@dataclass(frozen=True)
class BackupArtifact:
    name: str
    kind: str
    sha256: str
    bytes: int
    compression: str = "gzip"
    encryption: str = "aes-256-gcm"

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "sha256": self.sha256,
            "bytes": self.bytes,
            "compression": self.compression,
            "encryption": self.encryption,
        }


@dataclass(frozen=True)
class BackupManifest:
    schema_version: str
    backup_id: str
    created_at: str
    release_id: str
    tool_version: str
    r2_prefix: str
    migration_versions: tuple[str, ...]
    artifacts: tuple[BackupArtifact, ...]
    integrity_verified: bool = True
    restore_drill_status: str = "not_run"
    restore_drill_at: str | None = None
    retention_class: str = "daily"
    encrypted_size_bytes: int = 0

    def as_dict(self) -> dict[str, Any]:
        encrypted_size = self.encrypted_size_bytes or sum(item.bytes for item in self.artifacts)
        return {
            "schema_version": self.schema_version,
            "backup_id": self.backup_id,
            "created_at": self.created_at,
            "release_id": self.release_id,
            "tool_version": self.tool_version,
            "r2_prefix": self.r2_prefix,
            "migration_versions": list(self.migration_versions),
            "artifacts": [item.as_dict() for item in self.artifacts],
            "integrity": {
                "sha256_verified": bool(self.integrity_verified),
                "manifest_verified": True,
                "restore_drill_status": self.restore_drill_status,
                "restore_drill_at": self.restore_drill_at,
            },
            "retention_class": self.retention_class,
            "encrypted_size_bytes": encrypted_size,
        }

    def to_json(self) -> str:
        payload = self.as_dict()
        validate_backup_manifest(payload)
        return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


@dataclass(frozen=True)
class BackupStatus:
    backup_id: str
    created_at: dt.datetime
    integrity_verified: bool
    restore_drill_at: dt.datetime | None = None
    restore_drill_status: str = "not_run"


@dataclass(frozen=True)
class RetentionDecision:
    keep_ids: set[str]
    delete_ids: set[str]


@dataclass(frozen=True)
class BackupHealth:
    ok: bool
    latest_backup_age_seconds: float | None
    latest_restore_drill_age_seconds: float | None
    backup_fresh: bool
    restore_drill_fresh: bool
    alerts: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "latest_backup_age_seconds": self.latest_backup_age_seconds,
            "latest_restore_drill_age_seconds": self.latest_restore_drill_age_seconds,
            "backup_fresh": self.backup_fresh,
            "restore_drill_fresh": self.restore_drill_fresh,
            "alerts": list(self.alerts),
        }


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def parse_time(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError as exc:
        raise BackupManifestError(f"invalid timestamp: {value}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def format_time(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_backup_id(backup_id: str) -> str:
    backup_id = str(backup_id or "")
    if not SAFE_BACKUP_ID_RE.fullmatch(backup_id):
        raise BackupManifestError("backup_id must be UTC timestamp plus a safe release label")
    if ".." in backup_id or "/" in backup_id or "\\" in backup_id or ":" in backup_id:
        raise BackupManifestError("backup_id contains unsafe path characters")
    assert_safe_backup_payload({"backup_id": backup_id})
    return backup_id


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path: Path, *, kind: str, name: str | None = None) -> dict[str, Any]:
    path = Path(path)
    if kind not in REQUIRED_FILE_KINDS:
        raise BackupManifestError(f"unsupported backup file kind: {kind}")
    if not path.is_file():
        raise BackupManifestError(f"backup file missing: {path.name}")
    size = path.stat().st_size
    if size <= 0:
        raise BackupManifestError(f"backup file is empty: {path.name}")
    record = {
        "name": name or path.name,
        "kind": kind,
        "sha256": sha256_file(path),
        "bytes": size,
    }
    _validate_file_record(record)
    return record


def build_backup_manifest(
    *,
    backup_id: str,
    release_id: str,
    r2_prefix: str,
    artifacts: tuple[BackupArtifact, ...],
    migration_versions: tuple[str, ...] = (),
    created_at: dt.datetime | None = None,
    retention_class: str = "daily",
    tool_version: str = "be13-backup-v1",
) -> BackupManifest:
    created = created_at or utc_now()
    manifest = BackupManifest(
        schema_version=MANIFEST_SCHEMA_VERSION,
        backup_id=validate_backup_id(backup_id),
        created_at=format_time(created),
        release_id=_safe_label(release_id, field="release_id"),
        tool_version=_safe_label(tool_version, field="tool_version"),
        r2_prefix=_safe_prefix(r2_prefix),
        migration_versions=tuple(_safe_label(item, field="migration_version") for item in migration_versions),
        artifacts=artifacts,
        retention_class=_safe_label(retention_class, field="retention_class"),
    )
    validate_backup_manifest(manifest.as_dict())
    return manifest


def validate_backup_manifest(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        raise BackupManifestError("manifest must be a JSON object")
    assert_safe_backup_payload(payload)
    if payload.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise BackupManifestError("invalid backup manifest schema_version")
    validate_backup_id(str(payload.get("backup_id") or ""))
    parse_time(str(payload.get("created_at") or ""))
    _safe_label(str(payload.get("release_id") or ""), field="release_id")
    _safe_label(str(payload.get("tool_version") or ""), field="tool_version")
    _safe_prefix(str(payload.get("r2_prefix") or ""))
    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise BackupManifestError("manifest must contain artifacts")
    kinds: set[str] = set()
    names: set[str] = set()
    total = 0
    for item in artifacts:
        if not isinstance(item, dict):
            raise BackupManifestError("artifact must be an object")
        _validate_file_record(item)
        name = str(item["name"])
        kind = str(item["kind"])
        if name in names:
            raise BackupManifestError("duplicate artifact name")
        names.add(name)
        kinds.add(kind)
        total += int(item["bytes"])
    if kinds != set(REQUIRED_FILE_KINDS):
        raise BackupManifestError("manifest must include roles, schema, and data artifacts")
    integrity = payload.get("integrity")
    if not isinstance(integrity, dict) or integrity.get("sha256_verified") is not True:
        raise BackupManifestError("manifest integrity is not verified")
    if int(payload.get("encrypted_size_bytes") or total) < total:
        raise BackupManifestError("encrypted_size_bytes cannot be smaller than artifact total")


def load_backup_manifest(path: Path) -> BackupManifest:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BackupManifestError("manifest is not valid JSON") from exc
    validate_backup_manifest(payload)
    artifacts = tuple(
        BackupArtifact(
            name=str(item["name"]),
            kind=str(item["kind"]),
            sha256=str(item["sha256"]),
            bytes=int(item["bytes"]),
            compression=str(item.get("compression") or "gzip"),
            encryption=str(item.get("encryption") or "aes-256-gcm"),
        )
        for item in payload["artifacts"]
    )
    integrity = payload["integrity"]
    return BackupManifest(
        schema_version=str(payload["schema_version"]),
        backup_id=str(payload["backup_id"]),
        created_at=str(payload["created_at"]),
        release_id=str(payload["release_id"]),
        tool_version=str(payload["tool_version"]),
        r2_prefix=str(payload["r2_prefix"]),
        migration_versions=tuple(str(item) for item in payload.get("migration_versions") or ()),
        artifacts=artifacts,
        integrity_verified=bool(integrity["sha256_verified"]),
        restore_drill_status=str(integrity.get("restore_drill_status") or "not_run"),
        restore_drill_at=integrity.get("restore_drill_at"),
        retention_class=str(payload.get("retention_class") or "daily"),
        encrypted_size_bytes=int(payload.get("encrypted_size_bytes") or 0),
    )


def verify_artifact_files(manifest: BackupManifest, directory: Path) -> None:
    for artifact in manifest.artifacts:
        path = Path(directory) / artifact.name
        if not path.is_file():
            raise BackupManifestError(f"missing artifact {artifact.name}")
        if path.stat().st_size != artifact.bytes:
            raise BackupManifestError(f"size mismatch for {artifact.name}")
        if sha256_file(path) != artifact.sha256:
            raise BackupManifestError(f"sha256 mismatch for {artifact.name}")


def build_manifest(
    *,
    backup_id: str,
    release_id: str,
    files: list[dict[str, Any]],
    created_at: dt.datetime | None = None,
    database_major: str = "",
    migration_versions: list[str] | None = None,
    encryption_mode: str = "age",
    recipient_fingerprint: str = "",
    tool_versions: dict[str, str] | None = None,
) -> dict[str, Any]:
    created_at = created_at or utc_now()
    manifest = {
        "schema_version": BACKUP_SCHEMA_VERSION,
        "backup_id": validate_backup_id(backup_id),
        "created_at": format_time(created_at),
        "source": {
            "kind": "supabase",
            "release_id": _safe_label(release_id, field="release_id"),
            "database_major": _safe_label(database_major or "unknown", field="database_major"),
            "migration_versions": [str(item) for item in (migration_versions or [])],
        },
        "encryption": {
            "mode": _safe_label(encryption_mode, field="encryption.mode"),
            "recipient_fingerprint": _safe_label(recipient_fingerprint or "unset", field="recipient_fingerprint"),
        },
        "files": files,
        "verification": {
            "integrity_verified": True,
            "restore_drill_status": "not_run",
            "restore_drill_at": None,
        },
        "tool_versions": {str(k): str(v) for k, v in (tool_versions or {}).items()},
    }
    validate_manifest(manifest)
    return manifest


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BackupManifestError("manifest is not valid JSON") from exc
    validate_manifest(payload)
    return payload


def validate_manifest(manifest: dict[str, Any]) -> None:
    if not isinstance(manifest, dict):
        raise BackupManifestError("manifest must be a JSON object")
    assert_safe_backup_payload(manifest)
    if manifest.get("schema_version") != BACKUP_SCHEMA_VERSION:
        raise BackupManifestError("invalid backup schema_version")
    validate_backup_id(str(manifest.get("backup_id") or ""))
    parse_time(str(manifest.get("created_at") or ""))
    source = _require_dict(manifest, "source")
    if source.get("kind") != "supabase":
        raise BackupManifestError("source.kind must be supabase")
    _safe_label(str(source.get("release_id") or ""), field="release_id")
    _safe_label(str(source.get("database_major") or ""), field="database_major")
    migrations = source.get("migration_versions")
    if not isinstance(migrations, list):
        raise BackupManifestError("source.migration_versions must be a list")
    encryption = _require_dict(manifest, "encryption")
    if str(encryption.get("mode") or "") not in {"age", "openssl-aes-256-gcm", "test-xor"}:
        raise BackupManifestError("unsupported encryption mode")
    _safe_label(str(encryption.get("recipient_fingerprint") or ""), field="recipient_fingerprint")
    files = manifest.get("files")
    if not isinstance(files, list):
        raise BackupManifestError("files must be a list")
    seen: set[str] = set()
    for item in files:
        _validate_file_record(item)
        kind = str(item["kind"])
        if kind in seen:
            raise BackupManifestError(f"duplicate backup file kind: {kind}")
        seen.add(kind)
    missing = set(REQUIRED_FILE_KINDS) - seen
    if missing:
        raise BackupManifestError(f"missing required backup file kinds: {sorted(missing)}")
    verification = _require_dict(manifest, "verification")
    if verification.get("integrity_verified") is not True:
        raise BackupManifestError("manifest must be integrity_verified")
    status = str(verification.get("restore_drill_status") or "")
    if status not in {"not_run", "passed", "failed"}:
        raise BackupManifestError("invalid restore_drill_status")
    if verification.get("restore_drill_at") is not None:
        parse_time(str(verification.get("restore_drill_at")))
    if not isinstance(manifest.get("tool_versions"), dict):
        raise BackupManifestError("tool_versions must be an object")


def safe_evidence_from_manifest(
    manifest: dict[str, Any],
    *,
    rto_seconds: float | None = None,
    restore_drill_at: dt.datetime | None = None,
) -> dict[str, Any]:
    validate_manifest(manifest)
    files = manifest["files"]
    verification = manifest["verification"]
    evidence = {
        "schema_version": manifest["schema_version"],
        "backup_id": manifest["backup_id"],
        "created_at": manifest["created_at"],
        "release_id": manifest["source"]["release_id"],
        "database_major": manifest["source"]["database_major"],
        "migration_count": len(manifest["source"]["migration_versions"]),
        "artifact_count": len(files),
        "encrypted_size_bytes": sum(int(item["bytes"]) for item in files),
        "integrity_verified": bool(verification["integrity_verified"]),
        "restore_drill_status": "passed" if restore_drill_at is not None else verification["restore_drill_status"],
        "restore_drill_at": format_time(restore_drill_at) if restore_drill_at is not None else verification["restore_drill_at"],
        "rto_seconds": rto_seconds,
    }
    assert_safe_evidence(evidence)
    return evidence


def assert_safe_evidence(payload: dict[str, Any]) -> None:
    extra = set(payload) - SAFE_EVIDENCE_KEYS
    if extra:
        raise BackupManifestError(f"unsafe evidence keys: {sorted(extra)}")
    assert_safe_backup_payload(payload)


def assert_safe_backup_payload(payload: Any) -> None:
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True) if not isinstance(payload, str) else payload
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            raise BackupManifestError("backup payload contains secret-looking value")


def status_from_manifest(manifest: dict[str, Any]) -> BackupStatus:
    validate_manifest(manifest)
    verification = manifest["verification"]
    return BackupStatus(
        backup_id=str(manifest["backup_id"]),
        created_at=parse_time(str(manifest["created_at"])) or utc_now(),
        integrity_verified=bool(verification.get("integrity_verified")),
        restore_drill_at=parse_time(str(verification.get("restore_drill_at"))) if verification.get("restore_drill_at") else None,
        restore_drill_status=str(verification.get("restore_drill_status") or "not_run"),
    )


def retention_deletions(
    statuses: Iterable[BackupStatus],
    *,
    now: dt.datetime | None = None,
    keep_daily: int = 7,
    keep_weekly: int = 4,
    keep_monthly: int = 6,
) -> RetentionDecision:
    now = now or utc_now()
    verified = sorted(
        [status for status in statuses if status.integrity_verified],
        key=lambda item: item.created_at,
        reverse=True,
    )
    if not verified:
        return RetentionDecision(keep_ids=set(), delete_ids=set())
    keep: set[str] = {verified[0].backup_id}
    daily_seen: set[str] = set()
    weekly_seen: set[tuple[int, int]] = set()
    monthly_seen: set[tuple[int, int]] = set()
    for status in verified:
        age_days = max(0, (now - status.created_at).days)
        day_key = status.created_at.date().isoformat()
        week_key = status.created_at.isocalendar()[:2]
        month_key = (status.created_at.year, status.created_at.month)
        if age_days < keep_daily and len(daily_seen) < keep_daily and day_key not in daily_seen:
            keep.add(status.backup_id)
            daily_seen.add(day_key)
            continue
        if len(weekly_seen) < keep_weekly and week_key not in weekly_seen:
            keep.add(status.backup_id)
            weekly_seen.add(week_key)
            continue
        if len(monthly_seen) < keep_monthly and month_key not in monthly_seen:
            keep.add(status.backup_id)
            monthly_seen.add(month_key)
    all_verified = {status.backup_id for status in verified}
    return RetentionDecision(keep_ids=keep, delete_ids=all_verified - keep)


def backup_health(
    *,
    latest_backup_at: dt.datetime | None,
    latest_restore_drill_at: dt.datetime | None,
    now: dt.datetime | None = None,
    max_backup_age_seconds: int = 36 * 60 * 60,
    max_restore_drill_age_seconds: int = 8 * 24 * 60 * 60,
    require_restore_drill: bool = True,
) -> BackupHealth:
    now = now or utc_now()
    backup_age = (now - latest_backup_at).total_seconds() if latest_backup_at else None
    drill_age = (now - latest_restore_drill_at).total_seconds() if latest_restore_drill_at else None
    backup_fresh = backup_age is not None and 0 <= backup_age <= max_backup_age_seconds
    drill_fresh = (
        not require_restore_drill
        if latest_restore_drill_at is None
        else 0 <= (drill_age or 0) <= max_restore_drill_age_seconds
    )
    alerts: list[str] = []
    if not backup_fresh:
        alerts.append("backup_stale_or_missing")
    if not drill_fresh:
        alerts.append("restore_drill_stale_or_missing")
    return BackupHealth(
        ok=not alerts,
        latest_backup_age_seconds=backup_age,
        latest_restore_drill_age_seconds=drill_age,
        backup_fresh=backup_fresh,
        restore_drill_fresh=drill_fresh,
        alerts=tuple(alerts),
    )


def _validate_file_record(item: Any) -> None:
    if not isinstance(item, dict):
        raise BackupManifestError("file record must be an object")
    name = str(item.get("name") or "")
    kind = str(item.get("kind") or "")
    checksum = str(item.get("sha256") or "")
    size = item.get("bytes")
    if "/" in name or "\\" in name or ".." in name or not name.endswith((".age", ".enc")):
        raise BackupManifestError("file name must be an encrypted artifact basename")
    if kind not in REQUIRED_FILE_KINDS:
        raise BackupManifestError("invalid backup file kind")
    if not SHA256_RE.fullmatch(checksum):
        raise BackupManifestError("invalid backup file sha256")
    if not isinstance(size, int) or size <= 0:
        raise BackupManifestError("backup file bytes must be a positive integer")
    assert_safe_backup_payload(item)


def _require_dict(manifest: dict[str, Any], key: str) -> dict[str, Any]:
    value = manifest.get(key)
    if not isinstance(value, dict):
        raise BackupManifestError(f"{key} must be an object")
    return value


def _safe_label(value: str, *, field: str) -> str:
    value = str(value or "")
    if not value:
        raise BackupManifestError(f"{field} is required")
    if len(value) > 128 or not re.fullmatch(r"[A-Za-z0-9._:@+-]+", value):
        raise BackupManifestError(f"{field} contains unsafe characters")
    assert_safe_backup_payload(value)
    return value


def _safe_prefix(value: str) -> str:
    value = str(value or "").strip("/")
    if not value or value.startswith("/") or ".." in value or "\\" in value:
        raise BackupManifestError("invalid r2_prefix")
    if any(part in {"", "."} for part in value.split("/")):
        raise BackupManifestError("invalid r2_prefix")
    assert_safe_backup_payload(value)
    return value


def _cli_build(args: argparse.Namespace) -> int:
    artifact_dir = Path(args.artifact_dir)
    records = [
        file_record(artifact_dir / "roles.sql.gz.age", kind="roles"),
        file_record(artifact_dir / "schema.sql.gz.age", kind="schema"),
        file_record(artifact_dir / "data.sql.gz.age", kind="data"),
    ]
    migrations = [item for item in str(args.migrations or "").split(",") if item]
    manifest = build_manifest(
        backup_id=args.backup_id,
        release_id=args.release_id,
        files=records,
        database_major=args.database_major,
        migration_versions=migrations,
        encryption_mode=args.encryption_mode,
        recipient_fingerprint=args.recipient_fingerprint,
        tool_versions={
            "supabase_cli": args.supabase_cli_version,
            "pg_dump": args.pg_dump_version,
            "backup_script": "be13-v1",
        },
    )
    output = Path(args.output)
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def _cli_validate(args: argparse.Namespace) -> int:
    load_manifest(Path(args.manifest))
    return 0


def _cli_evidence(args: argparse.Namespace) -> int:
    manifest = load_manifest(Path(args.manifest))
    drill_at = utc_now() if args.restore_drill else None
    evidence = safe_evidence_from_manifest(manifest, rto_seconds=args.rto_seconds, restore_drill_at=drill_at)
    output = Path(args.output)
    output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BE-13 backup manifest helper")
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build")
    build.add_argument("--artifact-dir", required=True)
    build.add_argument("--backup-id", required=True)
    build.add_argument("--release-id", required=True)
    build.add_argument("--database-major", default="unknown")
    build.add_argument("--migrations", default="")
    build.add_argument("--encryption-mode", default="age")
    build.add_argument("--recipient-fingerprint", default="unset")
    build.add_argument("--supabase-cli-version", default="unknown")
    build.add_argument("--pg-dump-version", default="unknown")
    build.add_argument("--output", required=True)
    build.set_defaults(func=_cli_build)
    validate = sub.add_parser("validate")
    validate.add_argument("manifest")
    validate.set_defaults(func=_cli_validate)
    evidence = sub.add_parser("evidence")
    evidence.add_argument("manifest")
    evidence.add_argument("--output", required=True)
    evidence.add_argument("--rto-seconds", type=float)
    evidence.add_argument("--restore-drill", action="store_true")
    evidence.set_defaults(func=_cli_evidence)
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BackupManifestError as exc:
        print(f"backup manifest error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
