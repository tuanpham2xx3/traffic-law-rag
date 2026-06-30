"""Fetch a BE-13 encrypted Supabase backup from private R2/S3."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from traffic_rag.backup.runner import download_backup_from_s3

from .supabase_backup import load_env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--r2-prefix", default="supabase-backups/latest")
    args = parser.parse_args(argv)

    env = {**os.environ, **load_env(args.env_file)}
    manifest = download_backup_from_s3(
        output_dir=args.output_dir,
        bucket=env.get("TRAFFIC_RAG_BACKUP_R2_BUCKET", env.get("R2_BUCKET", "")),
        endpoint_url=env.get("TRAFFIC_RAG_BACKUP_R2_ENDPOINT_URL", env.get("R2_ENDPOINT_URL", "")),
        aws_access_key_id=env.get("TRAFFIC_RAG_BACKUP_AWS_ACCESS_KEY_ID", env.get("AWS_ACCESS_KEY_ID", "")),
        aws_secret_access_key=env.get(
            "TRAFFIC_RAG_BACKUP_AWS_SECRET_ACCESS_KEY",
            env.get("AWS_SECRET_ACCESS_KEY", ""),
        ),
        region_name=env.get("TRAFFIC_RAG_BACKUP_AWS_DEFAULT_REGION", env.get("AWS_DEFAULT_REGION", "auto")),
        prefix=args.r2_prefix,
    )
    print({"backup_id": manifest.backup_id, "artifacts": len(manifest.artifacts), "r2_prefix": manifest.r2_prefix})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
