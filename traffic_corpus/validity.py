"""Validity metadata overrides for research retrieval experiments."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml


DEFAULT_VALIDITY_METADATA_PATH = Path("data/laws/metadata/validity_overrides.yaml")
DATE_FIELDS = {"effective_date", "expiry_date", "transition_until"}
LIST_FIELDS = {"replaces", "repeals", "amends", "related_chunk_ids", "source_chunk_ids"}
SCALAR_FIELDS = {"validity_note", "status_hint"}
VALIDITY_FIELDS = DATE_FIELDS | LIST_FIELDS | SCALAR_FIELDS
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load_validity_metadata(path: Path = DEFAULT_VALIDITY_METADATA_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"documents": {}, "chunks": {}}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    metadata = {
        "description": raw.get("description"),
        "documents": raw.get("documents") or {},
        "chunks": raw.get("chunks") or {},
    }
    validate_validity_metadata(metadata)
    return metadata


def validate_validity_metadata(metadata: dict[str, Any]) -> None:
    for scope in ("documents", "chunks"):
        entries = metadata.get(scope) or {}
        if not isinstance(entries, dict):
            raise ValueError(f"{scope} metadata must be a mapping")
        for key, value in entries.items():
            if not isinstance(value, dict):
                raise ValueError(f"{scope}.{key} metadata must be a mapping")
            unknown = set(value) - VALIDITY_FIELDS
            if unknown:
                raise ValueError(f"{scope}.{key} has unknown validity fields: {sorted(unknown)}")
            for field in DATE_FIELDS:
                if field in value and value[field] is not None and not DATE_RE.match(str(value[field])):
                    raise ValueError(f"{scope}.{key}.{field} must be YYYY-MM-DD")
            for field in LIST_FIELDS:
                if field in value and value[field] is not None and not isinstance(value[field], list):
                    raise ValueError(f"{scope}.{key}.{field} must be a list")


def apply_validity_metadata(chunks: list[dict[str, Any]], metadata: dict[str, Any]) -> list[dict[str, Any]]:
    documents = metadata.get("documents") or {}
    chunk_overrides = metadata.get("chunks") or {}
    enriched = []
    for chunk in chunks:
        merged = merge_validity_entry(documents.get(chunk.get("doc_id")) or {}, chunk_overrides.get(chunk.get("chunk_id")) or {})
        if not merged:
            enriched.append(dict(chunk))
            continue
        row = dict(chunk)
        row["validity"] = merged
        related = merged.get("related_chunk_ids") or []
        if related:
            row["related_chunk_ids"] = sorted({str(chunk_id) for chunk_id in related})
        row["enriched_text"] = append_validity_text(str(row.get("enriched_text") or row.get("text") or ""), merged)
        row["content_hash"] = content_hash_with_validity(str(row.get("content_hash") or ""), merged)
        enriched.append(row)
    return enriched


def merge_validity_entry(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if key in LIST_FIELDS:
            merged[key] = merge_lists(merged.get(key), value)
        else:
            merged[key] = copy.deepcopy(value)
    return {key: value for key, value in merged.items() if value not in (None, [], {})}


def merge_lists(base: Any, override: Any) -> list[Any]:
    rows = []
    seen: set[str] = set()
    for item in list(base or []) + list(override or []):
        marker = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if marker in seen:
            continue
        seen.add(marker)
        rows.append(copy.deepcopy(item))
    return rows


def append_validity_text(text: str, validity: dict[str, Any]) -> str:
    bits = validity_to_text(validity)
    if not bits:
        return text
    return f"{text}\n\nValidity metadata: {bits}"


def validity_to_text(validity: dict[str, Any]) -> str:
    parts = []
    for field in sorted(DATE_FIELDS):
        if validity.get(field):
            parts.append(f"{field} {validity[field]}")
    for field in ("replaces", "repeals", "amends"):
        for rel in validity.get(field) or []:
            if isinstance(rel, dict):
                target = rel.get("doc_id") or rel.get("target_doc_id")
                if target:
                    parts.append(f"{field} {target}")
                if rel.get("exception"):
                    parts.append(str(rel["exception"]))
            else:
                parts.append(f"{field} {rel}")
    for field in ("status_hint", "validity_note"):
        if validity.get(field):
            parts.append(str(validity[field]))
    return "; ".join(parts)


def content_hash_with_validity(content_hash: str, validity: dict[str, Any]) -> str:
    raw = json.dumps(validity, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{content_hash}|validity:{digest}"

