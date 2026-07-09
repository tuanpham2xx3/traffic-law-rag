"""Validation for deterministic legal unit indexes."""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping

from .schema import LegalIndexWarning


def validate_indexes(
    *,
    rows: list[dict[str, Any]],
    unit_index: Mapping[str, Any],
    location_index: Mapping[str, Any],
    parent_child_index: Mapping[str, Any],
    warnings: list[LegalIndexWarning],
) -> dict[str, Any]:
    corpus_chunk_ids = {str(row.get("chunk_id") or "") for row in rows if row.get("chunk_id")}
    units = unit_index.get("units") or {}
    locations = location_index.get("locations") or {}
    children_by_parent = parent_child_index.get("children_by_parent") or {}
    parent_by_child = parent_child_index.get("parent_by_child") or {}
    indexed_chunk_ids = set(units)
    level_counts = Counter(str(unit.get("level") or "unknown") for unit in units.values())
    missing_corpus_refs = sorted(indexed_chunk_ids - corpus_chunk_ids)
    location_ids = set(locations)
    child_wrong_parent: list[dict[str, str]] = []
    missing_parents: list[dict[str, str]] = []
    for child, parent in parent_by_child.items():
        if child not in location_ids:
            continue
        if parent not in location_ids:
            missing_parents.append({"child_legal_unit_id": child, "parent_legal_unit_id": parent})
        if "::diem_" in child and "::khoan_" in child:
            expected = child.rsplit("::diem_", 1)[0]
            if parent != expected:
                child_wrong_parent.append({"child_legal_unit_id": child, "parent_legal_unit_id": parent, "expected": expected})
        if "::khoan_" in child and "::diem_" not in child:
            expected = child.rsplit("::khoan_", 1)[0]
            if parent != expected:
                child_wrong_parent.append({"child_legal_unit_id": child, "parent_legal_unit_id": parent, "expected": expected})

    duplicate_locations = {
        legal_unit_id: chunk_ids
        for legal_unit_id, chunk_ids in locations.items()
        if isinstance(chunk_ids, list) and len(chunk_ids) > 1
    }
    warning_counts = Counter(warning.code for warning in warnings)
    fatal_errors = []
    if not rows:
        fatal_errors.append("corpus_rows_empty")
    if not units:
        fatal_errors.append("indexed_units_empty")
    for required in ("article", "clause", "point"):
        if level_counts.get(required, 0) == 0:
            fatal_errors.append(f"missing_{required}_units")
    if missing_corpus_refs:
        fatal_errors.append("indexed_chunk_id_not_in_corpus")
    if child_wrong_parent:
        fatal_errors.append("wrong_parent_relationship")

    parent_child_relation_counts = {
        "parents": len(children_by_parent),
        "children": len(parent_by_child),
        "clause_children": sum(1 for child in parent_by_child if "::khoan_" in child and "::diem_" not in child),
        "point_children": sum(1 for child in parent_by_child if "::diem_" in child),
    }
    return {
        "schema_version": "rf11_0_legal_index_validation_report_v1",
        "decision_basis": {
            "fatal_errors": fatal_errors,
            "has_article_clause_point": all(level_counts.get(required, 0) > 0 for required in ("article", "clause", "point")),
            "has_clause_parent_child_relations": parent_child_relation_counts["clause_children"] > 0,
            "has_point_parent_child_relations": parent_child_relation_counts["point_children"] > 0,
        },
        "counts": {
            "corpus_rows": len(rows),
            "indexed_units": len(units),
            "location_count": len(locations),
            "level_counts": dict(sorted(level_counts.items())),
            "warnings": dict(sorted(warning_counts.items())),
            "duplicate_locations": len(duplicate_locations),
            "unparsed_chunk_ids": warning_counts.get("unparsed_chunk_id", 0),
            "orphan_units": len(missing_parents),
        },
        "parent_child_relation_counts": parent_child_relation_counts,
        "missing_corpus_refs": missing_corpus_refs,
        "wrong_parent_relationships": child_wrong_parent,
        "missing_parents": missing_parents,
        "duplicate_locations": duplicate_locations,
    }
