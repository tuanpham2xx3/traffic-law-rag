"""Smoke-test R2 corpus backup and restore using config/r2.test.env."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from traffic_rag.corpus_release import validate_release, warm_release


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key] = value
    return values


def require(values: dict[str, str], names: tuple[str, ...]) -> None:
    missing = [
        name
        for name in names
        if not values.get(name) or "<" in values[name] or ">" in values[name]
    ]
    if missing:
        raise SystemExit(f"Missing R2 env values: {', '.join(missing)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / "config" / "r2.test.env")
    parser.add_argument("--release-dir", type=Path)
    parser.add_argument("--restore-dir", type=Path, default=ROOT / "data" / "laws" / "restore-test" / "r2-smoke")
    args = parser.parse_args(argv)

    values = load_env(args.env_file)
    require(
        values,
        (
            "R2_BUCKET",
            "R2_ENDPOINT_URL",
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
            "AWS_DEFAULT_REGION",
            "CORPUS_VERSION",
        ),
    )

    try:
        import boto3
        from botocore.config import Config
    except ImportError as error:
        raise SystemExit("Missing dependency: install boto3 to run R2 smoke test") from error

    corpus_version = values["CORPUS_VERSION"]
    release_dir = args.release_dir or ROOT / "data" / "laws" / "runtime" / "corpus" / "releases" / corpus_version
    manifest = validate_release(release_dir)
    warm = warm_release(release_dir)

    client = boto3.client(
        "s3",
        endpoint_url=values["R2_ENDPOINT_URL"],
        aws_access_key_id=values["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=values["AWS_SECRET_ACCESS_KEY"],
        region_name=values.get("AWS_DEFAULT_REGION", "auto"),
        config=Config(signature_version="s3v4"),
    )
    bucket = values["R2_BUCKET"]
    prefix = f"runtime/{corpus_version}/"
    manifest_key = f"manifests/{corpus_version}.corpus-manifest.json"

    uploaded = 0
    for path in sorted(release_dir.iterdir()):
        if path.is_file():
            client.upload_file(str(path), bucket, prefix + path.name)
            uploaded += 1
    client.upload_file(str(release_dir / "corpus-manifest.json"), bucket, manifest_key)

    listing = client.list_objects_v2(Bucket=bucket, Prefix=prefix)
    object_count = len(listing.get("Contents", []))
    if object_count < uploaded:
        raise SystemExit(f"R2 listing returned {object_count} objects, expected at least {uploaded}")

    if args.restore_dir.exists():
        shutil.rmtree(args.restore_dir)
    args.restore_dir.mkdir(parents=True, exist_ok=True)
    for item in listing.get("Contents", []):
        key = item["Key"]
        if key.endswith("/"):
            continue
        target = args.restore_dir / key.removeprefix(prefix)
        target.parent.mkdir(parents=True, exist_ok=True)
        client.download_file(bucket, key, str(target))

    restored_manifest = validate_release(args.restore_dir)
    restored_warm = warm_release(args.restore_dir)
    print(
        {
            "bucket": bucket,
            "corpus_version": corpus_version,
            "uploaded_files": uploaded,
            "listed_objects": object_count,
            "fingerprint": manifest["fingerprint"],
            "restored_fingerprint": restored_manifest["fingerprint"],
            "chunks": warm["chunks"],
            "restored_chunks": restored_warm["chunks"],
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
