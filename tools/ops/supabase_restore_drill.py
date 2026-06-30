"""Restore/decrypt a BE-13 backup into an isolated drill directory."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from traffic_rag.backup.crypto import decode_backup_key
from traffic_rag.backup.health import BackupHealth, write_backup_health
from traffic_rag.backup.runner import restore_backup_to_dir, write_restore_evidence

from .supabase_backup import load_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--backup-dir", type=Path, required=True)
    parser.add_argument("--restore-dir", type=Path, required=True)
    parser.add_argument("--evidence-file", type=Path)
    parser.add_argument("--health-file", type=Path)
    args = parser.parse_args(argv)

    env = {**os.environ, **load_env(args.env_file)}
    key = decode_backup_key(env.get("TRAFFIC_RAG_BACKUP_ENCRYPTION_KEY", ""))
    manifest = restore_backup_to_dir(backup_dir=args.backup_dir, restore_dir=args.restore_dir, key=key)
    if args.evidence_file is not None:
        write_restore_evidence(args.evidence_file, manifest=manifest, restore_dir=args.restore_dir)
    if args.health_file is not None:
        write_backup_health(
            args.health_file,
            BackupHealth(
                last_success_at=manifest.created_at,
                age_seconds=0,
                encrypted_size_bytes=sum(item.bytes for item in manifest.artifacts),
                integrity_verified=True,
                last_restore_drill_at=manifest.created_at,
                restore_drill_age_seconds=0,
                latest_status="verified",
            ),
        )
    print({"backup_id": manifest.backup_id, "restore_dir": str(args.restore_dir), "status": "ok"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
