import json
from pathlib import Path

import pytest

from traffic_rag.corpus_release import (
    CorpusReleaseError,
    atomic_switch_current,
    build_release,
    validate_release,
    warm_release,
    rollback_current,
)
from traffic_rag.runtime import load_corpus_manifest


def _runtime_files(path: Path, marker: str = "chunk-1") -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "corpus_v1_chunks.jsonl").write_text(
        json.dumps({"chunk_id": marker, "text": "noi dung"}) + "\n",
        encoding="utf-8",
    )
    (path / "corpus_v1_bm25.json").write_text("{}", encoding="utf-8")
    (path / "corpus_v1_lookup.json").write_text("{}", encoding="utf-8")
    (path / "corpus_v1_stats.json").write_text('{"chunks": 1}\n', encoding="utf-8")


def test_build_release_writes_manifest_with_checksums_and_validates(tmp_path: Path) -> None:
    source = tmp_path / "chunks"
    releases = tmp_path / "corpus" / "releases"
    source_manifest = tmp_path / "corpus_v1_manifest.yaml"
    _runtime_files(source)
    source_manifest.write_text("sources: []\n", encoding="utf-8")

    release = build_release(
        source_dir=source,
        releases_dir=releases,
        corpus_version="corpus-v1-test",
        source_manifest=source_manifest,
    )
    manifest = validate_release(release)
    warm = warm_release(release)

    assert manifest["schema_version"] == "corpus-v1"
    assert manifest["corpus_version"] == "corpus-v1-test"
    assert len(manifest["fingerprint"]) == 64
    assert {record["path"] for record in manifest["files"]} >= {
        "corpus_v1_chunks.jsonl",
        "corpus_v1_bm25.json",
        "corpus_v1_lookup.json",
    }
    assert warm["chunks"] == 1
    assert warm["first_chunk_id"] == "chunk-1"


def test_validate_release_rejects_checksum_mismatch(tmp_path: Path) -> None:
    source = tmp_path / "chunks"
    _runtime_files(source)
    release = build_release(source_dir=source, releases_dir=tmp_path / "releases", corpus_version="v1")
    (release / "corpus_v1_chunks.jsonl").write_text('{"chunk_id":"changed"}\n', encoding="utf-8")

    with pytest.raises(CorpusReleaseError, match="checksum mismatch"):
        validate_release(release)


def test_runtime_manifest_loader_verifies_checksums(tmp_path: Path) -> None:
    source = tmp_path / "chunks"
    _runtime_files(source)
    release = build_release(source_dir=source, releases_dir=tmp_path / "releases", corpus_version="v1")

    assert load_corpus_manifest(release, ("corpus-v1",))["corpus_version"] == "v1"

    (release / "corpus_v1_lookup.json").write_text('{"changed": true}', encoding="utf-8")
    with pytest.raises(ValueError, match="corpus checksum mismatch"):
        load_corpus_manifest(release, ("corpus-v1",))


def test_atomic_switch_current_and_rollback(tmp_path: Path) -> None:
    root = tmp_path / "corpus"
    source_v1 = tmp_path / "source-v1"
    source_v2 = tmp_path / "source-v2"
    _runtime_files(source_v1, "chunk-v1")
    _runtime_files(source_v2, "chunk-v2")
    build_release(source_dir=source_v1, releases_dir=root / "releases", corpus_version="v1")
    build_release(source_dir=source_v2, releases_dir=root / "releases", corpus_version="v2")

    first = atomic_switch_current(corpus_root=root, corpus_version="v1")
    second = atomic_switch_current(corpus_root=root, corpus_version="v2")
    current_manifest = validate_release(root / "current")
    rollback = rollback_current(corpus_root=root)
    restored_manifest = validate_release(root / "current")

    assert first["mode"] in {"symlink", "copy_fallback"}
    assert second["mode"] in {"symlink", "copy_fallback"}
    assert current_manifest["corpus_version"] == "v2"
    assert rollback["current"].endswith("current")
    assert restored_manifest["corpus_version"] == "v1"
