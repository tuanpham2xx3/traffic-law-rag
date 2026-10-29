"""Deterministic chunk revision mapping for train-readiness qualification."""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from typing import Any


INLINE_REFERENCE_HEADING = re.compile(r"^Điều\s+\d+\s*[,;]\s*Điều\s+\d+", re.IGNORECASE)


def _body_hash(row: dict[str, Any]) -> str:
    return hashlib.sha256(str(row.get("text") or "").encode("utf-8")).hexdigest()


def _location(row: dict[str, Any]) -> tuple[Any, Any, Any, Any, Any]:
    path = row.get("article_path") or {}
    return (path.get("article"), path.get("clause"), path.get("point"),
            row.get("page_start"), row.get("page_end"))


def map_chunk_rows(old_rows: list[dict[str, Any]], new_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map by exact legal body; metadata changes never inherit label eligibility."""
    by_body: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in new_rows:
        by_body[(str(row.get("doc_id")), _body_hash(row))].append(row)
    result = []
    new_ids = {str(row.get("chunk_id")) for row in new_rows}
    for old in old_rows:
        matches = by_body.get((str(old.get("doc_id")), _body_hash(old)), [])
        if len(matches) > 1:
            status = "ambiguous"
        elif not matches:
            status = "unmatched"
        elif _location(old) == _location(matches[0]):
            status = "exact_body_same_location"
        else:
            status = "exact_body_metadata_changed"
        result.append({
            "old_id": old.get("chunk_id"),
            "new_ids": [row.get("chunk_id") for row in matches],
            "status": status,
            "old_body_sha256": _body_hash(old),
            "new_body_sha256": [_body_hash(row) for row in matches],
            "eligible_for_label_rebind": status == "exact_body_same_location",
            "stale_id_reused": str(old.get("chunk_id")) in new_ids,
        })
    return result


def audit_chunk_revision(new_rows: list[dict[str, Any]], mapping: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(str(row.get("chunk_id")) for row in new_rows)
    duplicates = sorted(chunk_id for chunk_id, count in counts.items() if count > 1)
    traps = []
    for row in new_rows:
        headings = row.get("heading_chain") or []
        article = str((row.get("article_path") or {}).get("article") or "")
        if any(INLINE_REFERENCE_HEADING.match(str(heading).strip()) for heading in headings) or INLINE_REFERENCE_HEADING.match(article):
            traps.append(str(row.get("chunk_id")))
    unmapped = sum(row.get("status") == "unmatched" for row in mapping)
    ambiguous = sum(row.get("status") == "ambiguous" for row in mapping)
    stale = sum(bool(row.get("stale_id_reused")) for row in mapping)
    passed = bool(new_rows) and not duplicates and not traps and not unmapped and not ambiguous and not stale
    return {
        "gate": "PASS_CHUNK_REVISION" if passed else "STOP_NOT_MET_CHUNK_REVISION",
        "passed": passed,
        "chunks": len(new_rows),
        "eligible_units": len(mapping) if mapping else len(new_rows),
        "unmapped_eligible_units": unmapped,
        "ambiguous_mappings": ambiguous,
        "duplicate_new_ids": duplicates,
        "heading_reference_traps": sorted(set(traps)),
        "stale_ids_reused": stale,
        "heading_parser_audit": not traps,
        "mapping_statuses": dict(Counter(row.get("status") for row in mapping)),
    }
