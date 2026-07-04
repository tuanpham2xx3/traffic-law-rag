"""Canonical citation metadata and deterministic reviewed OCR corrections."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


DEFAULT_DOCUMENTS_PATH = Path("data/laws/metadata/documents.yaml")
DEFAULT_CORRECTIONS_PATH = Path("data/laws/metadata/ocr_corrections.yaml")
DOCUMENT_SCHEMA = "citation-documents-v1"
CORRECTION_SCHEMA = "citation-ocr-corrections-v1"
DOCUMENT_FIELDS = {
    "title",
    "official_symbol",
    "document_type",
    "issuer",
    "short_display_name",
}
CORRECTION_FIELDS = {
    "correction_id",
    "doc_id",
    "chunk_id",
    "field",
    "original",
    "corrected",
    "official_source_ref",
    "reviewer_status",
}
ALLOWED_CORRECTION_FIELDS = {"text", "heading_chain", "article_path.chapter", "article_path.section"}


def load_document_registry(path: Path = DEFAULT_DOCUMENTS_PATH) -> dict[str, dict[str, str]]:
    payload = _load_yaml(path)
    if payload.get("schema_version") != DOCUMENT_SCHEMA:
        raise ValueError(f"unsupported document registry schema: {payload.get('schema_version')}")
    documents = payload.get("documents")
    if not isinstance(documents, dict) or not documents:
        raise ValueError("document registry must contain documents")
    result: dict[str, dict[str, str]] = {}
    for doc_id, raw in documents.items():
        if not isinstance(doc_id, str) or not doc_id or not isinstance(raw, dict):
            raise ValueError("document registry entries must be mappings keyed by doc_id")
        unknown = set(raw) - DOCUMENT_FIELDS
        missing = DOCUMENT_FIELDS - set(raw)
        if unknown or missing:
            raise ValueError(f"invalid registry fields for {doc_id}: missing={sorted(missing)}, unknown={sorted(unknown)}")
        record = {key: str(raw[key]).strip() for key in DOCUMENT_FIELDS}
        if not all(record.values()):
            raise ValueError(f"document registry fields must be non-empty for {doc_id}")
        result[doc_id] = record
    return result


def load_ocr_corrections(path: Path = DEFAULT_CORRECTIONS_PATH) -> list[dict[str, str]]:
    payload = _load_yaml(path)
    if payload.get("schema_version") != CORRECTION_SCHEMA:
        raise ValueError(f"unsupported OCR correction schema: {payload.get('schema_version')}")
    rows = payload.get("corrections")
    if not isinstance(rows, list):
        raise ValueError("OCR corrections must be a list")
    result: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for raw in rows:
        if not isinstance(raw, dict):
            raise ValueError("OCR correction entries must be mappings")
        unknown = set(raw) - CORRECTION_FIELDS
        missing = CORRECTION_FIELDS - set(raw)
        if unknown or missing:
            raise ValueError(f"invalid OCR correction fields: missing={sorted(missing)}, unknown={sorted(unknown)}")
        row = {key: str(raw[key]).strip() for key in CORRECTION_FIELDS}
        correction_id = row["correction_id"]
        if not all(row.values()):
            raise ValueError(f"OCR correction fields must be non-empty: {correction_id}")
        if correction_id in seen_ids:
            raise ValueError(f"duplicate OCR correction id: {correction_id}")
        if row["field"] not in ALLOWED_CORRECTION_FIELDS:
            raise ValueError(f"unsupported OCR correction field: {row['field']}")
        if row["reviewer_status"] != "reviewed":
            raise ValueError(f"OCR correction is not reviewed: {correction_id}")
        if row["original"] == row["corrected"]:
            raise ValueError(f"OCR correction has no change: {correction_id}")
        seen_ids.add(correction_id)
        result.append(row)
    return result


def apply_citation_quality(
    chunks: list[dict[str, Any]],
    registry: dict[str, dict[str, str]],
    corrections: list[dict[str, str]],
) -> list[dict[str, Any]]:
    doc_ids = {str(row.get("doc_id") or "") for row in chunks}
    if doc_ids != set(registry):
        raise ValueError(
            f"document registry mismatch: missing={sorted(doc_ids - set(registry))}, "
            f"extra={sorted(set(registry) - doc_ids)}"
        )
    by_id = {str(row.get("chunk_id") or ""): row for row in chunks}
    if len(by_id) != len(chunks):
        raise ValueError("OCR corrections require unique chunk IDs")
    grouped: dict[str, list[dict[str, str]]] = {}
    for correction in corrections:
        chunk_id = correction["chunk_id"]
        if chunk_id not in by_id:
            raise ValueError(f"OCR correction targets missing chunk: {chunk_id}")
        if str(by_id[chunk_id].get("doc_id") or "") != correction["doc_id"]:
            raise ValueError(f"OCR correction document mismatch: {correction['correction_id']}")
        grouped.setdefault(chunk_id, []).append(correction)

    result: list[dict[str, Any]] = []
    for source in chunks:
        row = copy.deepcopy(source)
        doc_id = str(row.get("doc_id") or "")
        metadata = registry[doc_id]
        row["title"] = metadata["title"]
        row["official_symbol"] = metadata["official_symbol"]
        row["document_type"] = metadata["document_type"]
        row["issuer"] = metadata["issuer"]
        row["short_display_name"] = metadata["short_display_name"]
        for correction in grouped.get(str(row.get("chunk_id") or ""), []):
            _apply_exact_correction(row, correction)
        row["enriched_text"] = _enriched_text(row)
        row["content_hash"] = _base_content_hash(row)
        result.append(row)
    return result


def _apply_exact_correction(row: dict[str, Any], correction: dict[str, str]) -> None:
    field = correction["field"]
    original = correction["original"]
    corrected = correction["corrected"]
    if field == "text":
        row["text"] = _replace_once(str(row.get("text") or ""), original, corrected, correction["correction_id"])
        return
    if field == "heading_chain":
        headings = list(row.get("heading_chain") or [])
        matches = sum(str(item).count(original) for item in headings)
        if matches != 1:
            raise ValueError(f"OCR correction must match exactly once: {correction['correction_id']} ({matches})")
        row["heading_chain"] = [str(item).replace(original, corrected, 1) for item in headings]
        return
    _, key = field.split(".", 1)
    article_path = dict(row.get("article_path") or {})
    article_path[key] = _replace_once(
        str(article_path.get(key) or ""), original, corrected, correction["correction_id"]
    )
    row["article_path"] = article_path
    headings = list(row.get("heading_chain") or [])
    row["heading_chain"] = [str(item).replace(original, corrected) for item in headings]


def _replace_once(value: str, original: str, corrected: str, correction_id: str) -> str:
    matches = value.count(original)
    if matches != 1:
        raise ValueError(f"OCR correction must match exactly once: {correction_id} ({matches})")
    return value.replace(original, corrected, 1)


def _enriched_text(row: dict[str, Any]) -> str:
    path = row.get("article_path") or {}
    location = " / ".join(
        str(value)
        for value in (
            path.get("chapter"),
            path.get("section"),
            path.get("article"),
            path.get("clause") and f"Khoản {path['clause']}",
            path.get("point") and f"Điểm {path['point']}",
            path.get("table"),
            path.get("appendix"),
        )
        if value
    )
    metadata = " | ".join(
        str(value)
        for value in (row.get("doc_id"), row.get("official_symbol"), row.get("title"), location)
        if value
    )
    return metadata + "\n" + str(row.get("text") or "").strip()


def _base_content_hash(row: dict[str, Any]) -> str:
    payload = {
        "doc_id": row.get("doc_id"),
        "article_path": row.get("article_path") or {},
        "text": row.get("text") or "",
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _load_yaml(path: Path) -> dict[str, Any]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(payload, dict):
        raise ValueError(f"YAML root must be a mapping: {path}")
    return payload
