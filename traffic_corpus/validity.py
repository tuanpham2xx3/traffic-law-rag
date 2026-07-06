"""Validity metadata overrides for research retrieval experiments."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import yaml


DEFAULT_VALIDITY_METADATA_PATH = Path("data/laws/metadata/validity_overrides.yaml")
DATE_FIELDS = {"effective_date", "expiry_date", "transition_until"}
LIST_FIELDS = {
    "replaces",
    "repeals",
    "amends",
    "amended_by",
    "related_chunk_ids",
    "source_chunk_ids",
    "official_source_refs",
}
BOOLEAN_FIELDS = {"effective_date_verified"}
SCALAR_FIELDS = {"validity_note", "status_hint"}
STRUCTURED_FIELDS = {"conditional_validity"}
VALIDITY_FIELDS = DATE_FIELDS | LIST_FIELDS | BOOLEAN_FIELDS | SCALAR_FIELDS | STRUCTURED_FIELDS
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_STATUS_HINTS = {
    "action_required_when_expired",
    "action_required_within_30_days",
    "conditional_effective_date",
    "exchange_registration_when_expired",
    "expired",
    "future_effective",
    "in_force",
    "in_force_as_amended",
    "in_force_as_amended_corpus_incomplete",
    "invalid_when_expired",
    "repealed",
    "transition_completed_before_effective_date",
    "transition_ongoing_at_detection",
    "transitional",
    "unknown",
}


def load_validity_metadata(path: Path = DEFAULT_VALIDITY_METADATA_PATH) -> dict[str, Any]:
    if not path.exists():
        return {"documents": {}, "chunks": {}}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    unknown_top_level = set(raw) - {"description", "documents", "provisions", "chunks"}
    if unknown_top_level:
        raise ValueError(f"unknown validity metadata sections: {sorted(unknown_top_level)}")
    metadata = {
        "description": raw.get("description"),
        "documents": raw.get("documents") or {},
        "provisions": raw.get("provisions") or {},
        "chunks": raw.get("chunks") or {},
    }
    validate_validity_metadata(metadata)
    return metadata


def validate_validity_metadata(metadata: dict[str, Any]) -> None:
    unknown_top_level = set(metadata) - {"description", "documents", "provisions", "chunks"}
    if unknown_top_level:
        raise ValueError(f"unknown validity metadata sections: {sorted(unknown_top_level)}")
    for scope in ("documents", "provisions", "chunks"):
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
                if field in value and value[field] is not None:
                    raw_date = str(value[field])
                    if not DATE_RE.match(raw_date):
                        raise ValueError(f"{scope}.{key}.{field} must be YYYY-MM-DD")
                    try:
                        date.fromisoformat(raw_date)
                    except ValueError as exc:
                        raise ValueError(f"{scope}.{key}.{field} must be a real ISO date") from exc
            for field in LIST_FIELDS:
                if field in value and value[field] is not None and not isinstance(value[field], list):
                    raise ValueError(f"{scope}.{key}.{field} must be a list")
            for field in BOOLEAN_FIELDS:
                if field in value and not isinstance(value[field], bool):
                    raise ValueError(f"{scope}.{key}.{field} must be a boolean")
            conditional = value.get("conditional_validity")
            if conditional is not None:
                if not isinstance(conditional, dict):
                    raise ValueError(f"{scope}.{key}.conditional_validity must be a mapping")
                if not conditional.get("condition"):
                    raise ValueError(f"{scope}.{key}.conditional_validity requires condition")
                schedule = conditional.get("schedule")
                if schedule is not None:
                    if not isinstance(schedule, list):
                        raise ValueError(f"{scope}.{key}.conditional_validity.schedule must be a list")
                    for index, item in enumerate(schedule):
                        if not isinstance(item, dict):
                            raise ValueError(f"{scope}.{key}.conditional_validity.schedule[{index}] must be a mapping")
                        if not item.get("applies_to"):
                            raise ValueError(f"{scope}.{key}.conditional_validity.schedule[{index}] requires applies_to")
                        raw_date = str(item.get("effective_date") or "")
                        if not DATE_RE.match(raw_date):
                            raise ValueError(
                                f"{scope}.{key}.conditional_validity.schedule[{index}].effective_date must be YYYY-MM-DD"
                            )
                        try:
                            date.fromisoformat(raw_date)
                        except ValueError as exc:
                            raise ValueError(
                                f"{scope}.{key}.conditional_validity.schedule[{index}].effective_date must be a real ISO date"
                            ) from exc
            status_hint = value.get("status_hint")
            if status_hint is not None and status_hint not in ALLOWED_STATUS_HINTS:
                raise ValueError(f"{scope}.{key}.status_hint is not supported: {status_hint}")
            if value.get("effective_date_verified") is True:
                verified_conditional = status_hint == "conditional_effective_date" and bool(conditional)
                if not value.get("effective_date") and not verified_conditional:
                    raise ValueError(f"{scope}.{key} marks a missing effective_date as verified")
                if not value.get("source_chunk_ids"):
                    raise ValueError(f"{scope}.{key} verified date requires source_chunk_ids")
                if not value.get("official_source_refs"):
                    raise ValueError(f"{scope}.{key} verified date requires official_source_refs")


def validate_validity_references(metadata: dict[str, Any], chunks: list[dict[str, Any]]) -> None:
    """Validate corpus-bound references after chunk IDs are known."""
    chunk_ids = {str(chunk.get("chunk_id") or "") for chunk in chunks}
    doc_ids = {str(chunk.get("doc_id") or "") for chunk in chunks}
    missing_docs = sorted(set(metadata.get("documents") or {}) - doc_ids)
    if missing_docs:
        raise ValueError(f"validity metadata references missing documents: {missing_docs}")
    for scope in ("documents", "provisions", "chunks"):
        for key, value in (metadata.get(scope) or {}).items():
            if scope == "chunks" and key not in chunk_ids:
                raise ValueError(f"validity metadata references missing chunk: {key}")
            if scope == "provisions" and not any(_provision_matches(chunk_id, str(key)) for chunk_id in chunk_ids):
                raise ValueError(f"validity metadata references missing provision prefix: {key}")
            for field in ("source_chunk_ids", "related_chunk_ids"):
                missing = sorted(set(str(item) for item in value.get(field) or []) - chunk_ids)
                if missing:
                    raise ValueError(f"{scope}.{key}.{field} references missing chunks: {missing}")
    documents = metadata.get("documents") or {}
    for scope in ("provisions", "chunks"):
        for key, override in (metadata.get(scope) or {}).items():
            doc_id = key.split("::", 1)[0]
            base_date = (documents.get(doc_id) or {}).get("effective_date")
            override_date = override.get("effective_date")
            if "effective_date" not in override or override_date == base_date:
                continue
            if not override.get("validity_note"):
                raise ValueError(f"{scope}.{key} conflicts with document date without validity_note")
            if "effective_date_verified" not in override:
                raise ValueError(f"{scope}.{key} changes effective_date without explicit verification state")
            if override.get("effective_date_verified") is True:
                if not override.get("source_chunk_ids") or not override.get("official_source_refs"):
                    raise ValueError(f"{scope}.{key} exception date requires its own evidence")


def _provision_matches(chunk_id: str, prefix: str) -> bool:
    clean = prefix.rstrip(":")
    return chunk_id == clean or chunk_id.startswith(clean + "::")


def apply_validity_metadata(
    chunks: list[dict[str, Any]],
    metadata: dict[str, Any],
    *,
    validate_references: bool = False,
) -> list[dict[str, Any]]:
    validate_validity_metadata(metadata)
    if validate_references:
        validate_validity_references(metadata, chunks)
    documents = metadata.get("documents") or {}
    provisions = metadata.get("provisions") or {}
    chunk_overrides = metadata.get("chunks") or {}
    enriched = []
    for chunk in chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        provision = {}
        matches = [prefix for prefix in provisions if _provision_matches(chunk_id, str(prefix))]
        if matches:
            provision = provisions[max(matches, key=len)]
        merged = merge_validity_entry(
            merge_validity_entry(documents.get(chunk.get("doc_id")) or {}, provision),
            chunk_overrides.get(chunk_id) or {},
        )
        if not merged:
            if validate_references:
                raise ValueError(f"chunk has no resolved validity state: {chunk_id}")
            enriched.append(dict(chunk))
            continue
        row = dict(chunk)
        row["validity"] = merged
        for field in DATE_FIELDS | BOOLEAN_FIELDS | SCALAR_FIELDS | STRUCTURED_FIELDS:
            if field in merged:
                row[field] = copy.deepcopy(merged[field])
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
    return {key: value for key, value in merged.items() if value not in ([], {})}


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
    for field in ("replaces", "repeals", "amends", "amended_by"):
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
    conditional = validity.get("conditional_validity")
    if isinstance(conditional, dict):
        if conditional.get("condition"):
            parts.append(f"conditional_validity {conditional['condition']}")
        for item in conditional.get("schedule") or []:
            if isinstance(item, dict) and item.get("applies_to") and item.get("effective_date"):
                parts.append(f"{item['applies_to']} effective_date {item['effective_date']}")
    return "; ".join(parts)


def content_hash_with_validity(content_hash: str, validity: dict[str, Any]) -> str:
    content_hash = str(content_hash).split("|validity:", 1)[0]
    raw = json.dumps(validity, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{content_hash}|validity:{digest}"
