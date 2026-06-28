"""Corpus release manifest, validation, and atomic switch helpers."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


MANIFEST_NAME = "corpus-manifest.json"
SCHEMA_VERSION = "corpus-v1"
REQUIRED_RUNTIME_FILES = (
    "corpus_v1_chunks.jsonl",
    "corpus_v1_bm25.json",
    "corpus_v1_lookup.json",
)
OPTIONAL_RUNTIME_FILES = ("corpus_v1_stats.json",)


class CorpusReleaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class FileRecord:
    path: str
    size_bytes: int
    sha256: str

    def as_dict(self) -> dict[str, Any]:
        return {"path": self.path, "size_bytes": self.size_bytes, "sha256": self.sha256}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(release_dir: Path, *, corpus_version: str, source_manifest: str = "") -> dict[str, Any]:
    files: list[FileRecord] = []
    for name in (*REQUIRED_RUNTIME_FILES, *OPTIONAL_RUNTIME_FILES):
        path = release_dir / name
        if path.exists():
            files.append(FileRecord(path=name, size_bytes=path.stat().st_size, sha256=sha256_file(path)))
    missing = [name for name in REQUIRED_RUNTIME_FILES if not (release_dir / name).is_file()]
    if missing:
        raise CorpusReleaseError(f"missing required runtime files: {', '.join(missing)}")
    fingerprint_input = "\n".join(f"{record.path}:{record.sha256}" for record in sorted(files, key=lambda item: item.path))
    return {
        "schema_version": SCHEMA_VERSION,
        "corpus_version": corpus_version,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "required_files": list(REQUIRED_RUNTIME_FILES),
        "optional_files": [name for name in OPTIONAL_RUNTIME_FILES if (release_dir / name).exists()],
        "source_manifest": source_manifest,
        "fingerprint": hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest(),
        "files": [record.as_dict() for record in sorted(files, key=lambda item: item.path)],
    }


def write_manifest(release_dir: Path, manifest: dict[str, Any]) -> Path:
    path = release_dir / MANIFEST_NAME
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def validate_release(release_dir: Path, *, supported_versions: tuple[str, ...] = (SCHEMA_VERSION,)) -> dict[str, Any]:
    manifest_path = release_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise CorpusReleaseError(f"missing {MANIFEST_NAME}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    schema = str(manifest.get("schema_version") or "")
    if schema not in supported_versions:
        raise CorpusReleaseError(f"unsupported corpus schema: {schema}")
    required = manifest.get("required_files")
    if not isinstance(required, list) or not required:
        raise CorpusReleaseError("manifest required_files must be a non-empty list")
    records = manifest.get("files")
    if not isinstance(records, list):
        raise CorpusReleaseError("manifest files must be a list")
    by_path = {str(record.get("path")): record for record in records if isinstance(record, dict)}
    for name in required:
        if not isinstance(name, str) or name not in by_path:
            raise CorpusReleaseError(f"required file missing from manifest: {name}")
        path = release_dir / name
        if not path.is_file():
            raise CorpusReleaseError(f"required file missing from release: {name}")
        expected = str(by_path[name].get("sha256") or "")
        actual = sha256_file(path)
        if expected != actual:
            raise CorpusReleaseError(f"checksum mismatch for {name}")
    warm_release(release_dir)
    return manifest


def warm_release(release_dir: Path) -> dict[str, Any]:
    chunks_path = release_dir / "corpus_v1_chunks.jsonl"
    if not chunks_path.is_file():
        raise CorpusReleaseError("missing chunks jsonl")
    first_line = ""
    count = 0
    with chunks_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            count += 1
            if not first_line:
                first_line = line
    if count <= 0:
        raise CorpusReleaseError("chunks jsonl is empty")
    try:
        first = json.loads(first_line)
    except json.JSONDecodeError as exc:
        raise CorpusReleaseError("chunks jsonl contains invalid JSON") from exc
    if not isinstance(first, dict) or not first.get("chunk_id"):
        raise CorpusReleaseError("chunks jsonl must contain chunk_id")
    for name in ("corpus_v1_bm25.json", "corpus_v1_lookup.json"):
        try:
            json.loads((release_dir / name).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CorpusReleaseError(f"{name} is invalid JSON") from exc
    return {"chunks": count, "first_chunk_id": str(first["chunk_id"])}


def build_release(
    *,
    source_dir: Path,
    releases_dir: Path,
    corpus_version: str,
    source_manifest: Path | None = None,
) -> Path:
    release_dir = releases_dir / corpus_version
    if release_dir.exists():
        raise CorpusReleaseError(f"release already exists: {release_dir}")
    release_dir.mkdir(parents=True)
    for name in (*REQUIRED_RUNTIME_FILES, *OPTIONAL_RUNTIME_FILES):
        source = source_dir / name
        if source.exists():
            shutil.copy2(source, release_dir / name)
    source_manifest_label = ""
    if source_manifest and source_manifest.is_file():
        target = release_dir / source_manifest.name
        shutil.copy2(source_manifest, target)
        source_manifest_label = source_manifest.name
    manifest = build_manifest(release_dir, corpus_version=corpus_version, source_manifest=source_manifest_label)
    write_manifest(release_dir, manifest)
    validate_release(release_dir)
    return release_dir


def atomic_switch_current(*, corpus_root: Path, corpus_version: str) -> dict[str, str]:
    releases_dir = corpus_root / "releases"
    release_dir = releases_dir / corpus_version
    validate_release(release_dir)
    current = corpus_root / "current"
    previous = corpus_root / "previous"
    if current.exists() or current.is_symlink():
        if previous.exists() or previous.is_symlink():
            _remove_path(previous)
        try:
            os.replace(current, previous)
        except OSError:
            if current.is_dir() and not current.is_symlink():
                shutil.copytree(current, previous)
                shutil.rmtree(current)
            else:
                raise
    tmp_link = corpus_root / f".current.{int(time.time())}.tmp"
    try:
        os.symlink(release_dir, tmp_link, target_is_directory=True)
        os.replace(tmp_link, current)
        mode = "symlink"
    except OSError:
        if tmp_link.exists() or tmp_link.is_symlink():
            _remove_path(tmp_link)
        shutil.copytree(release_dir, current)
        mode = "copy_fallback"
    return {"mode": mode, "current": str(current), "release": str(release_dir)}


def rollback_current(*, corpus_root: Path) -> dict[str, str]:
    current = corpus_root / "current"
    previous = corpus_root / "previous"
    if not (previous.exists() or previous.is_symlink()):
        raise CorpusReleaseError("previous corpus release is not available")
    if current.exists() or current.is_symlink():
        _remove_path(current)
    os.replace(previous, current)
    validate_release(current)
    return {"current": str(current)}


def _remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build, validate, and switch Traffic RAG corpus releases.")
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build")
    build.add_argument("--source-dir", required=True, type=Path)
    build.add_argument("--releases-dir", required=True, type=Path)
    build.add_argument("--corpus-version", required=True)
    build.add_argument("--source-manifest", type=Path)

    validate = sub.add_parser("validate")
    validate.add_argument("release_dir", type=Path)

    warm = sub.add_parser("warm")
    warm.add_argument("release_dir", type=Path)

    switch = sub.add_parser("switch")
    switch.add_argument("--corpus-root", required=True, type=Path)
    switch.add_argument("--corpus-version", required=True)

    rollback = sub.add_parser("rollback")
    rollback.add_argument("--corpus-root", required=True, type=Path)

    args = parser.parse_args(argv)
    if args.command == "build":
        result = build_release(
            source_dir=args.source_dir,
            releases_dir=args.releases_dir,
            corpus_version=args.corpus_version,
            source_manifest=args.source_manifest,
        )
    elif args.command == "validate":
        result = validate_release(args.release_dir)
    elif args.command == "warm":
        result = warm_release(args.release_dir)
    elif args.command == "switch":
        result = atomic_switch_current(corpus_root=args.corpus_root, corpus_version=args.corpus_version)
    elif args.command == "rollback":
        result = rollback_current(corpus_root=args.corpus_root)
    else:  # pragma: no cover
        raise AssertionError(args.command)
    print(json.dumps(result if isinstance(result, dict) else {"path": str(result)}, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
