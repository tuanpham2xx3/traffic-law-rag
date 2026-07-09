"""Build deterministic legal unit indexes from corpus chunks."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from .parser import parse_row_location
from .schema import BuildResult, LegalIndexWarning, LegalUnit
from .validator import validate_indexes


def load_corpus_rows(corpus_path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {corpus_path}:{line_number}: {exc}") from exc
            if isinstance(row, dict):
                rows.append(row)
    return rows


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _status_hint(validity: Any, row: Mapping[str, Any]) -> str | None:
    if isinstance(validity, Mapping) and validity.get("status_hint"):
        return str(validity["status_hint"])
    if row.get("status_hint"):
        return str(row["status_hint"])
    return None


def _effective_date(validity: Any, row: Mapping[str, Any]) -> str | None:
    if row.get("effective_date"):
        return str(row["effective_date"])
    if isinstance(validity, Mapping) and validity.get("effective_date"):
        return str(validity["effective_date"])
    return None


def build_legal_indexes(rows: list[dict[str, Any]], *, corpus_path: Path | None = None) -> BuildResult:
    warnings: list[LegalIndexWarning] = []
    units: dict[str, LegalUnit] = {}
    location_to_chunk_ids: dict[str, list[str]] = defaultdict(list)
    chunk_ids = {str(row.get("chunk_id") or "") for row in rows if row.get("chunk_id")}
    level_counts: Counter[str] = Counter()

    for row in rows:
        chunk_id = str(row.get("chunk_id") or "").strip()
        if not chunk_id:
            warnings.append(
                LegalIndexWarning(
                    code="unparsed_chunk_id",
                    chunk_id=None,
                    legal_unit_id=None,
                    message="Corpus row is missing chunk_id.",
                )
            )
            continue
        location = parse_row_location(row, warnings)
        if location is None:
            continue
        validity = row.get("validity") if isinstance(row.get("validity"), Mapping) else None
        unit = LegalUnit(
            chunk_id=chunk_id,
            legal_unit_id=location.legal_unit_id,
            doc_id=location.doc_id,
            level=location.level,
            article=location.article,
            clause=location.clause,
            point=location.point,
            article_path=dict(row.get("article_path") or {}) if isinstance(row.get("article_path"), Mapping) else None,
            heading_chain=[str(item) for item in (row.get("heading_chain") or [])],
            parent_id=location.parent_legal_unit_id,
            validity=dict(validity) if validity else None,
            status_hint=_status_hint(validity, row),
            effective_date=_effective_date(validity, row),
            original_level=str(row.get("level") or "") or None,
        )
        units[chunk_id] = unit
        location_to_chunk_ids[unit.legal_unit_id].append(chunk_id)
        level_counts[unit.level] += 1

    for legal_unit_id, candidates in location_to_chunk_ids.items():
        if len(candidates) > 1:
            warnings.append(
                LegalIndexWarning(
                    code="duplicate_location",
                    chunk_id=None,
                    legal_unit_id=legal_unit_id,
                    message="Multiple corpus chunks map to the same normalized legal location.",
                    detail={"chunk_ids": sorted(candidates)},
                )
            )

    children_by_parent: dict[str, set[str]] = defaultdict(set)
    parent_by_child: dict[str, str] = {}
    legal_ids = set(location_to_chunk_ids)
    for unit in units.values():
        if not unit.parent_id:
            continue
        parent_by_child[unit.legal_unit_id] = unit.parent_id
        children_by_parent[unit.parent_id].add(unit.legal_unit_id)
        if unit.parent_id not in legal_ids:
            unit.parent_missing = True
            warnings.append(
                LegalIndexWarning(
                    code="missing_parent",
                    chunk_id=unit.chunk_id,
                    legal_unit_id=unit.legal_unit_id,
                    message="Parent legal unit is referenced but no parent chunk exists.",
                    detail={"parent_legal_unit_id": unit.parent_id},
                )
            )

    children_by_parent_sorted = {parent: sorted(children) for parent, children in sorted(children_by_parent.items())}
    parent_by_child_sorted = dict(sorted(parent_by_child.items()))

    siblings_by_unit: dict[str, list[str]] = {}
    for parent, children in children_by_parent_sorted.items():
        for child in children:
            siblings_by_unit[child] = [candidate for candidate in children if candidate != child]

    for unit in units.values():
        unit.children_ids = children_by_parent_sorted.get(unit.legal_unit_id, [])
        unit.sibling_ids = siblings_by_unit.get(unit.legal_unit_id, [])

    unit_index = {
        "schema_version": "rf11_0_legal_unit_index_v1",
        "units": {chunk_id: units[chunk_id].as_dict() for chunk_id in sorted(units)},
    }
    location_index = {
        "schema_version": "rf11_0_legal_location_index_v1",
        "locations": {key: sorted(value) for key, value in sorted(location_to_chunk_ids.items())},
    }
    parent_child_index = {
        "schema_version": "rf11_0_legal_parent_child_index_v1",
        "children_by_parent": children_by_parent_sorted,
        "parent_by_child": parent_by_child_sorted,
    }
    sibling_index = {
        "schema_version": "rf11_0_legal_sibling_index_v1",
        "siblings_by_unit": dict(sorted((key, sorted(value)) for key, value in siblings_by_unit.items())),
    }

    validation_report = validate_indexes(
        rows=rows,
        unit_index=unit_index,
        location_index=location_index,
        parent_child_index=parent_child_index,
        warnings=warnings,
    )
    manifest = {
        "schema_version": "rf11_0_legal_index_manifest_v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "corpus_path": str(corpus_path) if corpus_path else None,
        "corpus_sha256": _sha256_file(corpus_path) if corpus_path and corpus_path.is_file() else None,
        "corpus_rows": len(rows),
        "indexed_units": len(units),
        "location_count": len(location_to_chunk_ids),
        "level_counts": dict(sorted(level_counts.items())),
        "warning_count": len(warnings),
        "artifact_names": [
            "legal_unit_index.json",
            "legal_parent_child_index.json",
            "legal_location_index.json",
            "legal_sibling_index.json",
            "legal_index_manifest.json",
            "legal_index_validation_report.json",
            "legal_index_warnings.jsonl",
        ],
    }
    validation_report["manifest_summary"] = {
        "corpus_rows": len(rows),
        "indexed_units": len(units),
        "location_count": len(location_to_chunk_ids),
        "level_counts": dict(sorted(level_counts.items())),
    }
    return BuildResult(
        unit_index=unit_index,
        parent_child_index=parent_child_index,
        location_index=location_index,
        sibling_index=sibling_index,
        manifest=manifest,
        validation_report=validation_report,
        warnings=warnings,
    )
