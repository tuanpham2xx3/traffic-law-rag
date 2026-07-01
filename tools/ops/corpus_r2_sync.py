"""Upload/download CIT-01 legal corpus releases using the R2 object layout."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from traffic_rag.corpus_release import validate_release


DEFAULT_PREFIX = "laws/corpus"


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def corpus_r2_config(values: dict[str, str]) -> dict[str, str]:
    return {
        "bucket": values.get("TRAFFIC_RAG_CORPUS_R2_BUCKET") or values.get("R2_BUCKET", ""),
        "endpoint_url": values.get("TRAFFIC_RAG_CORPUS_R2_ENDPOINT_URL") or values.get("R2_ENDPOINT_URL", ""),
        "access_key_id": values.get("TRAFFIC_RAG_CORPUS_R2_ACCESS_KEY_ID") or values.get("AWS_ACCESS_KEY_ID", ""),
        "secret_access_key": values.get("TRAFFIC_RAG_CORPUS_R2_SECRET_ACCESS_KEY") or values.get("AWS_SECRET_ACCESS_KEY", ""),
        "region": values.get("AWS_DEFAULT_REGION") or "auto",
        "prefix": (values.get("TRAFFIC_RAG_CORPUS_R2_PREFIX") or DEFAULT_PREFIX).strip("/"),
    }


def object_keys(*, prefix: str, corpus_version: str, filenames: list[str], update_current: bool) -> list[str]:
    keys = [f"{prefix}/releases/{corpus_version}/{name}" for name in filenames]
    if update_current:
        keys.extend(f"{prefix}/current/{name}" for name in filenames)
    return keys


def _require(config: dict[str, str], names: tuple[str, ...]) -> None:
    missing = [name for name in names if not config.get(name) or "<" in config[name] or ">" in config[name]]
    if missing:
        raise SystemExit(f"Missing corpus R2 values: {', '.join(missing)}")


def _client(config: dict[str, str]):
    try:
        import boto3
        from botocore.config import Config
    except ImportError as error:
        raise SystemExit("Missing dependency: install boto3 to sync corpus R2 releases") from error
    return boto3.client(
        "s3",
        endpoint_url=config["endpoint_url"],
        aws_access_key_id=config["access_key_id"],
        aws_secret_access_key=config["secret_access_key"],
        region_name=config["region"],
        config=Config(signature_version="s3v4"),
    )


def upload_release(*, release_dir: Path, config: dict[str, str], update_current: bool, dry_run: bool) -> dict[str, Any]:
    manifest = validate_release(release_dir)
    corpus_version = str(manifest["corpus_version"])
    filenames = sorted(path.name for path in release_dir.iterdir() if path.is_file())
    keys = object_keys(
        prefix=config["prefix"],
        corpus_version=corpus_version,
        filenames=filenames,
        update_current=update_current,
    )
    if dry_run:
        return {
            "action": "upload",
            "dry_run": True,
            "bucket": config["bucket"],
            "corpus_version": corpus_version,
            "fingerprint": manifest["fingerprint"],
            "object_keys": keys,
        }
    _require(config, ("bucket", "endpoint_url", "access_key_id", "secret_access_key", "prefix"))
    client = _client(config)
    uploaded = 0
    for name in filenames:
        source = release_dir / name
        release_key = f"{config['prefix']}/releases/{corpus_version}/{name}"
        client.upload_file(str(source), config["bucket"], release_key)
        uploaded += 1
        if update_current:
            current_key = f"{config['prefix']}/current/{name}"
            client.upload_file(str(source), config["bucket"], current_key)
            uploaded += 1
    return {
        "action": "upload",
        "bucket": config["bucket"],
        "corpus_version": corpus_version,
        "fingerprint": manifest["fingerprint"],
        "uploaded_objects": uploaded,
        "current_updated": update_current,
    }


def download_current(*, target_dir: Path, config: dict[str, str], dry_run: bool) -> dict[str, Any]:
    prefix = f"{config['prefix']}/current/"
    if dry_run:
        return {"action": "download-current", "dry_run": True, "bucket": config["bucket"], "prefix": prefix, "target_dir": str(target_dir)}
    _require(config, ("bucket", "endpoint_url", "access_key_id", "secret_access_key", "prefix"))
    client = _client(config)
    listing = client.list_objects_v2(Bucket=config["bucket"], Prefix=prefix)
    objects = [item["Key"] for item in listing.get("Contents", []) if not item["Key"].endswith("/")]
    if not objects:
        raise SystemExit(f"No corpus objects found under {prefix}")
    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    for key in objects:
        target = target_dir / key.removeprefix(prefix)
        target.parent.mkdir(parents=True, exist_ok=True)
        client.download_file(config["bucket"], key, str(target))
    manifest = validate_release(target_dir)
    return {
        "action": "download-current",
        "bucket": config["bucket"],
        "prefix": prefix,
        "target_dir": str(target_dir),
        "downloaded_objects": len(objects),
        "corpus_version": manifest["corpus_version"],
        "fingerprint": manifest["fingerprint"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / "config" / "r2.test.env")
    parser.add_argument("--dry-run", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    upload = sub.add_parser("upload-release")
    upload.add_argument("--release-dir", required=True, type=Path)
    upload.add_argument("--update-current", action="store_true")

    download = sub.add_parser("download-current")
    download.add_argument("--target-dir", required=True, type=Path)

    args = parser.parse_args(argv)
    config = corpus_r2_config(load_env(args.env_file))
    if args.command == "upload-release":
        result = upload_release(
            release_dir=args.release_dir,
            config=config,
            update_current=bool(args.update_current),
            dry_run=bool(args.dry_run),
        )
    elif args.command == "download-current":
        result = download_current(target_dir=args.target_dir, config=config, dry_run=bool(args.dry_run))
    else:  # pragma: no cover
        raise AssertionError(args.command)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
