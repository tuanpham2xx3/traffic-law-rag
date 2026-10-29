"""Fail-closed source-family split audit for reranker training candidates."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ALLOWED_SPLITS = {
    "train", "validation", "test", "gold_blocked", "quarantine",
    "excluded_noncanonical", "excluded_domain", "excluded_unknown",
}


def _component_sets(rows: list[dict[str, Any]]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        component = row.get("component_id")
        split = row.get("split")
        if component and split in {"train", "validation", "test", "gold_blocked"}:
            result[str(component)].add(str(split))
    return result


def audit_split(rows: list[dict[str, Any]], components: list[dict[str, Any]]) -> dict[str, Any]:
    integrity: list[str] = []
    component_by_id: dict[str, dict[str, Any]] = {}
    family_components: dict[str, set[str]] = defaultdict(set)
    gold_families: set[str] = set()
    for component in components:
        cid = component.get("component_id")
        if not isinstance(cid, str) or not cid:
            integrity.append("component_id_missing")
            continue
        if cid in component_by_id:
            integrity.append(f"duplicate_component:{cid}")
        component_by_id[cid] = component
        families = component.get("families") or []
        if not isinstance(families, list):
            integrity.append(f"families_not_list:{cid}")
            families = []
        for family in families:
            if isinstance(family, str) and family:
                family_components[family].add(cid)
            else:
                integrity.append(f"invalid_family:{cid}")
        for family in component.get("gold_members") or []:
            if isinstance(family, str) and family:
                gold_families.add(family)
        if component.get("split") == "gold_blocked":
            gold_families.update(f for f in families if isinstance(f, str))

    train_families: set[str] = set()
    split_families: dict[str, set[str]] = defaultdict(set)
    unassigned_train: set[str] = set()
    for index, row in enumerate(rows):
        split = row.get("split")
        if split not in ALLOWED_SPLITS:
            integrity.append(f"invalid_split:{index}:{split}")
        if not isinstance(row.get("train_admitted"), bool):
            integrity.append(f"train_admitted_must_be_boolean:{index}")
        family = row.get("canonical_family")
        component = row.get("component_id")
        if split == "train":
            if not isinstance(family, str) or not family:
                integrity.append(f"train_family_missing:{index}")
                continue
            train_families.add(family)
            if not isinstance(component, str) or component not in component_by_id:
                unassigned_train.add(family)
        if isinstance(family, str) and split in {"train", "validation", "test", "gold_blocked"}:
            split_families[str(split)].add(family)
        if isinstance(family, str) and isinstance(component, str):
            if component not in family_components.get(family, set()):
                integrity.append(f"row_component_family_mismatch:{index}")

    for family, ids in family_components.items():
        if len(ids) > 1:
            integrity.append(f"family_in_multiple_components:{family}")

    component_splits = _component_sets(rows)
    train_components = {cid for cid, splits in component_splits.items() if "train" in splits}
    validation_train = sum(1 for cid in train_components if "validation" in component_splits[cid])
    test_train = sum(1 for cid in train_components if "test" in component_splits[cid])
    gold_train_components = {
        cid for cid in train_components
        if "gold_blocked" in component_splits[cid]
        or any(f in gold_families for f in (component_by_id.get(cid, {}).get("families") or []))
    }
    # Direct family intersections catch malformed decisions even without rows for
    # both splits; component intersections catch related-family leakage.
    gold_train = len((train_families & gold_families) | {
        family for cid in gold_train_components
        for family in (component_by_id.get(cid, {}).get("families") or [])
        if family in train_families
    })
    validation_train += len(split_families["train"] & split_families["validation"])
    test_train += len(split_families["train"] & split_families["test"])

    blockers = []
    if gold_train:
        blockers.append("gold_train_overlap_nonzero")
    if validation_train:
        blockers.append("validation_train_overlap_nonzero")
    if test_train:
        blockers.append("test_train_overlap_nonzero")
    if unassigned_train:
        blockers.append("unassigned_train_families_nonzero")
    if integrity:
        gate = "ERROR_INTEGRITY"
    elif blockers:
        gate = "STOP_NOT_MET_SPLIT_ISOLATION"
    else:
        gate = "PASS_SPLIT_ISOLATION"
    return {
        "gate": gate,
        "passed": gate == "PASS_SPLIT_ISOLATION",
        "rows": len(rows),
        "components": len(components),
        "family_splits": dict(Counter(row.get("split") for row in rows)),
        "gold_registry_checked": True,
        "gold_train_overlap": gold_train,
        "heldout_train_overlap": gold_train,
        "validation_train_overlap": validation_train,
        "test_train_overlap": test_train,
        "unassigned_train_families": len(unassigned_train),
        "integrity_errors": sorted(set(integrity)),
        "blockers": blockers,
        "train_admitted": False,
    }


def _read_binding(binding: dict[str, str], root: Path) -> Any:
    path = Path(binding.get("path", ""))
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError("input_missing_or_outside_root")
    if hashlib.sha256(path.read_bytes()).hexdigest() != binding.get("sha256"):
        raise ValueError("input_hash_mismatch")
    return json.loads(path.read_text(encoding="utf-8"))


def audit_split_files(decisions_binding: dict[str, str], components_binding: dict[str, str], *, root: Path) -> dict[str, Any]:
    try:
        rows = _read_binding(decisions_binding, root)
        components = _read_binding(components_binding, root)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        return {"gate": "ERROR_INTEGRITY", "passed": False,
                "integrity_errors": [str(exc)], "train_admitted": False}
    if not isinstance(rows, list) or not isinstance(components, list):
        return {"gate": "ERROR_INTEGRITY", "passed": False,
                "integrity_errors": ["split_inputs_must_be_lists"], "train_admitted": False}
    return audit_split(rows, components)
