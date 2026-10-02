"""Build a deterministic, auditable overlay for a Daytona backend release."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path


INCLUDE_ROOTS = ("traffic_rag",)
SKIP_PARTS = {"__pycache__", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def selected_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for relative_root in INCLUDE_ROOTS:
        for path in (root / relative_root).rglob("*"):
            relative = path.relative_to(root)
            if (
                path.is_file()
                and not SKIP_PARTS.intersection(relative.parts)
                and path.suffix not in SKIP_SUFFIXES
            ):
                files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def build(root: Path, output: Path, release_id: str) -> dict[str, object]:
    files = selected_files(root)
    manifest: dict[str, object] = {
        "schema_version": "traffic-rag-runtime-overlay-v1",
        "release_id": release_id,
        "created_at": datetime.fromtimestamp(
            int(os.environ.get("SOURCE_DATE_EPOCH", "0")), timezone.utc
        ).isoformat(),
        "include_roots": list(INCLUDE_ROOTS),
        "file_count": len(files),
        "files": [
            {
                "path": path.relative_to(root).as_posix(),
                "size": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in files
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(root).as_posix())
            info.date_time = (1980, 1, 1, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
        info = zipfile.ZipInfo("release-overlay-manifest.json")
        info.date_time = (1980, 1, 1, 0, 0, 0)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    manifest["archive_sha256"] = sha256(output)
    manifest["archive_size"] = output.stat().st_size
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()

    root = args.root.resolve(strict=True)
    manifest = build(root, args.output.resolve(), args.release_id)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
