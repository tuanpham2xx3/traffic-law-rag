"""Expand RF11 legal locations into deterministic legal unit subtrees."""

from __future__ import annotations

from typing import Any, Mapping

from .schema import EvidenceIntent, EvidenceWarning


def _ancestors(legal_unit_id: str) -> list[str]:
    parts = legal_unit_id.split("::")
    ancestors: list[str] = []
    if len(parts) >= 2:
        ancestors.append("::".join(parts[:2]))
    if len(parts) >= 3:
        ancestors.append("::".join(parts[:3]))
    return [item for item in ancestors if item != legal_unit_id]


def _descendants(
    legal_unit_id: str,
    children_by_parent: Mapping[str, list[str]],
    *,
    max_units: int,
) -> list[str]:
    out: list[str] = []
    stack = list(reversed(children_by_parent.get(legal_unit_id, [])))
    while stack and len(out) < max_units:
        current = stack.pop()
        if current in out:
            continue
        out.append(current)
        for child in reversed(children_by_parent.get(current, [])):
            stack.append(child)
    return out


def expand_legal_units(
    *,
    primary_legal_units: list[str],
    intent: EvidenceIntent,
    parent_child_index: Mapping[str, Any],
    warnings: list[EvidenceWarning],
    max_units: int = 80,
) -> tuple[list[str], list[str]]:
    children_by_parent = parent_child_index.get("children_by_parent") or {}
    expanded: list[str] = []
    required: list[str] = []
    for unit_id in primary_legal_units:
        for ancestor in _ancestors(unit_id):
            if ancestor not in expanded:
                expanded.append(ancestor)
        if unit_id not in expanded:
            expanded.append(unit_id)
        should_expand_children = intent == "enumerate_violations" or ("::khoan_" in unit_id and "::diem_" not in unit_id)
        if should_expand_children:
            children = _descendants(unit_id, children_by_parent, max_units=max_units)
            for child in children:
                if child not in expanded:
                    expanded.append(child)
                if "::diem_" in child and child not in required:
                    required.append(child)
    if len(expanded) >= max_units:
        warnings.append(
            EvidenceWarning(
                code="subtree_truncated",
                message="Legal unit expansion reached max_units cap.",
                detail={"max_units": max_units},
            )
        )
    return expanded[:max_units], required[:max_units]


def chunk_ids_for_units(legal_unit_ids: list[str], location_index: Mapping[str, Any]) -> list[str]:
    locations = location_index.get("locations") or {}
    chunk_ids: list[str] = []
    for unit_id in legal_unit_ids:
        for chunk_id in locations.get(unit_id, []):
            if chunk_id not in chunk_ids:
                chunk_ids.append(str(chunk_id))
    return chunk_ids

