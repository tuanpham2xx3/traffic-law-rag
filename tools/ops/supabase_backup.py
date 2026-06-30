"""Create an encrypted BE-13 Supabase backup from dumps or Supabase CLI."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from traffic_rag.backup.crypto import decode_backup_key
from traffic_rag.backup.runner import (
    copy_backup_to_r2_like_dir,
    create_backup_from_dump_dir,
    run_dump_commands,
    write_success_health,
)


def load_env(path: Path | None) -> dict[str, str]:
    values: dict[str, str] = {}
    if path is None:
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key] = value
    return values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--dump-dir", type=Path, help="Existing roles/schema/data SQL dump directory.")
    parser.add_argument("--execute-dump", action="store_true", help="Run supabase db dump into a temp directory.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--backup-id")
    parser.add_argument("--release-id", default=os.environ.get("TRAFFIC_RAG_RELEASE_ID", "local"))
    parser.add_argument("--r2-prefix", default="supabase-backups/local")
    parser.add_argument("--migration-version", action="append", default=[])
    parser.add_argument("--health-file", type=Path)
    parser.add_argument("--local-r2-dir", type=Path, help="Local S3/R2-like target for tests and dry runs.")
    args = parser.parse_args(argv)

    env = {**os.environ, **load_env(args.env_file)}
    raw_key = env.get("TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY", "")
    key = decode_backup_key(raw_key)

    if bool(args.dump_dir) == bool(args.execute_dump):
        raise SystemExit("Provide exactly one of --dump-dir or --execute-dump")

    backup_id = args.backup_id or _backup_id(args.release_id)
    temp_root: Path | None = None
    dump_dir = args.dump_dir
    try:
        if args.execute_dump:
            temp_root = Path(tempfile.mkdtemp(prefix="traffic-rag-be13-"))
            _chmod_private(temp_root)
            dump_dir = temp_root / "dump"
            run_dump_commands(work_dir=dump_dir, env=env)
        assert dump_dir is not None
        manifest = create_backup_from_dump_dir(
            dump_dir=dump_dir,
            output_dir=args.output_dir,
            backup_id=backup_id,
            release_id=args.release_id,
            r2_prefix=args.r2_prefix,
            key=key,
            migration_versions=tuple(args.migration_version),
        )
        if args.local_r2_dir is not None:
            copy_backup_to_r2_like_dir(backup_dir=args.output_dir, r2_root=args.local_r2_dir, manifest=manifest)
        if args.health_file is not None:
            write_success_health(path=args.health_file, manifest=manifest)
        print({"backup_id": manifest.backup_id, "artifacts": len(manifest.artifacts), "r2_prefix": manifest.r2_prefix})
        return 0
    finally:
        if temp_root is not None:
            shutil.rmtree(temp_root, ignore_errors=True)


def _backup_id(release_id: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_release = "".join(ch if ch.isalnum() or ch in "._-" else "-" for ch in release_id)[:64] or "local"
    return f"{timestamp}-{safe_release}"


def _chmod_private(path: Path) -> None:
    try:
        path.chmod(stat.S_IRWXU)
    except OSError:
        pass


if __name__ == "__main__":
    raise SystemExit(main())
