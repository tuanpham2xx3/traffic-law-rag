"""Validate BE-13 backup/restore health evidence without exposing secrets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.backup import BackupManifestError, backup_health_from_file, evaluate_backup_health
from traffic_rag.config import load_production_config

from .supabase_backup import load_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--health-file", type=Path)
    args = parser.parse_args(argv)

    env = load_env(args.env_file)
    config = load_production_config(env)
    health_file = args.health_file or config.backup_health_path
    try:
        health = backup_health_from_file(health_file or Path("state/backup-health.json"))
        alerts = evaluate_backup_health(
            health,
            max_backup_age_seconds=config.backup_max_age_seconds,
            max_restore_drill_age_seconds=config.restore_drill_max_age_seconds,
        )
    except BackupManifestError as exc:
        raise SystemExit(f"backup health invalid: {exc}") from exc
    if alerts:
        raise SystemExit("backup health check failed: " + ",".join(alerts))
    print(
        json.dumps(
            {
                "ok": True,
                "latest_backup_age_seconds": health.age_seconds,
                "latest_restore_drill_age_seconds": health.restore_drill_age_seconds,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
