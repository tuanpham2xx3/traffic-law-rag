"""Source provenance index for Phase 7 source verification."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import yaml

from research.validity_metadata import load_validity_metadata, merge_validity_entry


DEFAULT_MANIFEST_PATH = Path("data/laws/corpus_v1_manifest.yaml")
DEFAULT_CHUNKS_PATH = Path("data/laws/chunks/corpus_v1_chunks.jsonl")
DEFAULT_LOOKUP_PATH = Path("data/laws/chunks/corpus_v1_lookup.json")
DEFAULT_BM25_PATH = Path("data/laws/chunks/corpus_v1_bm25.json")
DEFAULT_VALIDITY_OVERRIDES_PATH = Path("data/laws/metadata/validity_overrides.yaml")


@dataclass(frozen=True)
class SourcePaths:
    manifest: Path = DEFAULT_MANIFEST_PATH
    chunks: Path = DEFAULT_CHUNKS_PATH
    lookup: Path = DEFAULT_LOOKUP_PATH
    bm25: Path = DEFAULT_BM25_PATH
    validity_overrides: Path = DEFAULT_VALIDITY_OVERRIDES_PATH


def file_sha256(path: Path) -> str | None:
    """Return the hex SHA-256 for a file, or None when the file is absent."""
    if not path.exists():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_fingerprints(paths: SourcePaths) -> dict[str, str | None]:
    return {
        "corpus_manifest_sha256": file_sha256(paths.manifest),
        "chunks_sha256": file_sha256(paths.chunks),
        "lookup_sha256": file_sha256(paths.lookup),
        "bm25_sha256": file_sha256(paths.bm25),
        "validity_overrides_sha256": file_sha256(paths.validity_overrides),
    }


def load_chunks(path: Path = DEFAULT_CHUNKS_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(path)
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not row.get("chunk_id"):
                raise ValueError(f"{path}:{line_no} missing chunk_id")
            rows.append(row)
    return rows


def load_manifest(path: Path = DEFAULT_MANIFEST_PATH) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = raw.get("entries") or []
    by_doc: dict[str, dict[str, Any]] = {}
    for entry in entries:
        doc_id = str(entry.get("doc_id") or "")
        if not doc_id:
            continue
        current = by_doc.setdefault(doc_id, {key: copy.deepcopy(value) for key, value in entry.items()})
        paths = list(current.get("relative_paths") or [])
        if current.get("relative_path") and current["relative_path"] not in paths:
            paths.append(current["relative_path"])
        if entry.get("relative_path") and entry["relative_path"] not in paths:
            paths.append(entry["relative_path"])
        current["relative_paths"] = paths
        current["manifest_entries"] = current.get("manifest_entries") or []
        current["manifest_entries"].append(copy.deepcopy(entry))
        for key, value in entry.items():
            if current.get(key) in (None, "", []):
                current[key] = copy.deepcopy(value)
    return {"raw": raw, "documents": by_doc}


def _article_path(row: dict[str, Any]) -> dict[str, Any]:
    value = row.get("article_path") or {}
    return copy.deepcopy(value) if isinstance(value, dict) else {}


def _chunk_validity(
    row: dict[str, Any],
    validity_metadata: dict[str, Any],
) -> dict[str, Any]:
    documents = validity_metadata.get("documents") or {}
    chunks = validity_metadata.get("chunks") or {}
    return merge_validity_entry(
        documents.get(row.get("doc_id")) or {},
        chunks.get(row.get("chunk_id")) or {},
    )


def build_chunk_provenance(
    chunk: dict[str, Any],
    *,
    manifest_docs: dict[str, dict[str, Any]],
    validity_metadata: dict[str, Any],
    fingerprints: dict[str, str | None],
) -> dict[str, Any]:
    doc_id = str(chunk.get("doc_id") or "")
    manifest = manifest_docs.get(doc_id) or {}
    validity = _chunk_validity(chunk, validity_metadata)
    source_path = chunk.get("source_md") or manifest.get("relative_path")
    return {
        "chunk_id": str(chunk.get("chunk_id") or ""),
        "doc_id": doc_id,
        "title": chunk.get("title") or manifest.get("title"),
        "official_symbol": chunk.get("official_symbol") or manifest.get("official_symbol"),
        "issuer": manifest.get("issuer"),
        "document_status": manifest.get("status"),
        "document_role": manifest.get("role") or manifest.get("document_role"),
        "article_path": _article_path(chunk),
        "heading_chain": list(chunk.get("heading_chain") or []),
        "level": chunk.get("level"),
        "source_path": str(source_path) if source_path else None,
        "content_hash": chunk.get("content_hash"),
        "validity": validity,
        "fingerprints": dict(fingerprints),
        "text": str(chunk.get("text") or ""),
        "enriched_text": str(chunk.get("enriched_text") or chunk.get("text") or ""),
    }


class SourceProvenanceIndex:
    def __init__(
        self,
        *,
        chunks: list[dict[str, Any]],
        manifest: dict[str, Any],
        validity_metadata: dict[str, Any],
        fingerprints: dict[str, str | None],
    ) -> None:
        self.chunks = chunks
        self.manifest = manifest
        self.validity_metadata = validity_metadata
        self.fingerprints = fingerprints
        manifest_docs = manifest.get("documents") or {}
        self.by_chunk_id = {
            str(chunk["chunk_id"]): build_chunk_provenance(
                chunk,
                manifest_docs=manifest_docs,
                validity_metadata=validity_metadata,
                fingerprints=fingerprints,
            )
            for chunk in chunks
        }

    def get(self, chunk_id: str) -> dict[str, Any] | None:
        row = self.by_chunk_id.get(str(chunk_id))
        return copy.deepcopy(row) if row is not None else None

    def require(self, chunk_id: str) -> dict[str, Any]:
        row = self.get(chunk_id)
        if row is None:
            raise KeyError(str(chunk_id))
        return row

    def context(self, chunk_ids: Iterable[str]) -> list[dict[str, Any]]:
        return [self.require(str(chunk_id)) for chunk_id in chunk_ids]


def load_source_provenance(paths: SourcePaths = SourcePaths()) -> SourceProvenanceIndex:
    chunks = load_chunks(paths.chunks)
    manifest = load_manifest(paths.manifest)
    validity = load_validity_metadata(paths.validity_overrides)
    return SourceProvenanceIndex(
        chunks=chunks,
        manifest=manifest,
        validity_metadata=validity,
        fingerprints=source_fingerprints(paths),
    )
