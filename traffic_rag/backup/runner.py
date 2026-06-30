from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .crypto import compress_and_encrypt_file, decrypt_and_decompress_file
from .health import BackupHealth, write_backup_health
from .manifest import (
    BackupArtifact,
    BackupManifest,
    build_backup_manifest,
    load_backup_manifest,
    sha256_file,
    verify_artifact_files,
)


REQUIRED_DUMPS = {"roles": "roles.sql", "schema": "schema.sql", "data": "data.sql"}


def create_backup_from_dump_dir(
    *,
    dump_dir: Path,
    output_dir: Path,
    backup_id: str,
    release_id: str,
    r2_prefix: str,
    key: bytes,
    migration_versions: tuple[str, ...] = (),
    created_at: datetime | None = None,
) -> BackupManifest:
    output_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[BackupArtifact] = []
    for kind, filename in REQUIRED_DUMPS.items():
        source = dump_dir / filename
        if not source.is_file() or source.stat().st_size <= 0:
            raise ValueError(f"missing non-empty dump file: {filename}")
        target = output_dir / f"{filename}.gz.enc"
        compress_and_encrypt_file(source, target, key=key, aad=_aad(backup_id, kind))
        artifacts.append(
            BackupArtifact(
                name=target.name,
                kind=kind,
                sha256=sha256_file(target),
                bytes=target.stat().st_size,
            )
        )
    manifest = build_backup_manifest(
        backup_id=backup_id,
        release_id=release_id,
        r2_prefix=r2_prefix,
        artifacts=tuple(artifacts),
        migration_versions=migration_versions,
        created_at=created_at,
    )
    (output_dir / "manifest.json").write_text(manifest.to_json(), encoding="utf-8")
    return manifest


def restore_backup_to_dir(*, backup_dir: Path, restore_dir: Path, key: bytes) -> BackupManifest:
    manifest = load_backup_manifest(backup_dir / "manifest.json")
    verify_artifact_files(manifest, backup_dir)
    restore_dir.mkdir(parents=True, exist_ok=True)
    for artifact in manifest.artifacts:
        target = restore_dir / f"{artifact.kind}.sql"
        decrypt_and_decompress_file(
            backup_dir / artifact.name,
            target,
            key=key,
            aad=_aad(manifest.backup_id, artifact.kind),
        )
    return manifest


def run_dump_commands(*, work_dir: Path, env: dict[str, str] | None = None) -> None:
    work_dir.mkdir(parents=True, exist_ok=True)
    merged_env = dict(os.environ)
    if env:
        merged_env.update(env)
    commands = (
        ("supabase", "db", "dump", "--role-only", "--file", str(work_dir / "roles.sql")),
        ("supabase", "db", "dump", "--schema-only", "--file", str(work_dir / "schema.sql")),
        ("supabase", "db", "dump", "--data-only", "--file", str(work_dir / "data.sql")),
    )
    for command in commands:
        completed = subprocess.run(
            command,
            env=merged_env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        if completed.returncode != 0:
            raise RuntimeError(f"dump command failed: {command[:4]}")


def write_success_health(
    *,
    path: Path,
    manifest: BackupManifest,
    restore_drill_at: str | None = None,
) -> None:
    write_backup_health(
        path,
        BackupHealth(
            last_success_at=manifest.created_at,
            age_seconds=0,
            encrypted_size_bytes=sum(item.bytes for item in manifest.artifacts),
            integrity_verified=True,
            last_restore_drill_at=restore_drill_at,
            restore_drill_age_seconds=(None if restore_drill_at is None else 0),
            latest_status="verified",
        ),
    )


def copy_backup_to_r2_like_dir(*, backup_dir: Path, r2_root: Path, manifest: BackupManifest) -> Path:
    """Test/local adapter mirroring S3 object layout without requiring R2 credentials."""

    target_dir = r2_root / manifest.r2_prefix
    target_dir.mkdir(parents=True, exist_ok=True)
    for artifact in manifest.artifacts:
        shutil.copy2(backup_dir / artifact.name, target_dir / artifact.name)
    shutil.copy2(backup_dir / "manifest.json", target_dir / "manifest.json")
    latest = r2_root / "supabase-backups" / "latest"
    latest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup_dir / "manifest.json", latest / "manifest.json")
    return target_dir


def restore_verification_summary(restore_dir: Path) -> dict[str, int | bool]:
    files = {kind: restore_dir / f"{kind}.sql" for kind in REQUIRED_DUMPS}
    return {
        "roles_exists": files["roles"].is_file(),
        "schema_exists": files["schema"].is_file(),
        "data_exists": files["data"].is_file(),
        "roles_bytes": files["roles"].stat().st_size if files["roles"].is_file() else 0,
        "schema_bytes": files["schema"].stat().st_size if files["schema"].is_file() else 0,
        "data_bytes": files["data"].stat().st_size if files["data"].is_file() else 0,
    }


def write_restore_evidence(path: Path, *, manifest: BackupManifest, restore_dir: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "backup_id": manifest.backup_id,
        "restored_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "status": "ok",
        "verification": restore_verification_summary(restore_dir),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _aad(backup_id: str, kind: str) -> bytes:
    return f"traffic-rag:be13:{backup_id}:{kind}".encode("utf-8")
