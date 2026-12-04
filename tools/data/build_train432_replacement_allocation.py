"""Freeze the 14 replacement slots and quarantine exposed evaluation rows."""
from __future__ import annotations

import hashlib
import json
import itertools
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT

BASE = ROOT / "reports/train432-pretrain-v3"
FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "02-allocation-v2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def component_assignment(scopes: list[dict[str, Any]], retained: list[dict[str, Any]], slots: list[dict[str, Any]]) -> tuple[dict[str, str], list[dict[str, Any]]]:
    slot_by_id = {r["scope_id"]: r for r in slots}
    occupied: dict[str, set[str]] = defaultdict(set)
    witnesses = []
    for q in retained:
        scope_ids = q.get("evidence_scope_ids") or [q["primary_scope_id"]]
        if any(sid not in slot_by_id for sid in scope_ids):
            raise ValueError(f"unmapped_retained_scope:{q['id']}")
        components = sorted({slot_by_id[sid]["component_id"] for sid in scope_ids})
        for comp in components:
            occupied[comp].add(q["split"])
        witnesses.append({"query_id": q["id"], "split": q["split"], "scope_ids": scope_ids, "component_ids": components})
    if any(len(splits) != 1 for splits in occupied.values()):
        raise ValueError("retained_evaluation_already_has_cross_split_component")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for scope in scopes:
        groups[scope["component_id"]].append(scope)
    ordered = sorted(groups)
    choices = [sorted(occupied[c]) if c in occupied else ["validation", "test"] for c in ordered]
    feasible = []
    for selected in itertools.product(*choices):
        assignment = dict(zip(ordered, selected))
        counts = {split: sum(len(groups[c]) for c in ordered if assignment[c] == split) for split in ("validation", "test")}
        if counts != {"validation": 8, "test": 6}:
            continue
        changes = sum(assignment[s["component_id"]] != s["split"] for s in scopes)
        feasible.append((changes, selected, assignment))
    if not feasible:
        raise ValueError("no_8_6_allocation_preserves_retained_components")
    return min(feasible, key=lambda x: (x[0], x[1]))[2], witnesses


def build() -> dict[str, Any]:
    closure_path = FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl"
    held_path = BASE / "08-evaluation-capacity-feasibility-v4/held-evaluation-rows.jsonl"
    validation_path = BASE / "05-validation-reviewed-v2/questions.jsonl"
    test_path = BASE / "05-test-reviewed-v2/questions.jsonl"
    slots_path = BASE / "04-frozen-evaluation-final/evaluation-slots.jsonl"
    inputs = [closure_path, held_path, validation_path, test_path, slots_path]
    if OUT.exists():
        raise FileExistsError(f"immutable_output_exists:{OUT}")
    if any(not p.is_file() for p in inputs):
        raise FileNotFoundError("allocation input missing")
    scopes = rows(closure_path)
    held = rows(held_path)
    old_questions = rows(validation_path) + rows(test_path)
    held_ids = {r["query_id"] for r in held}
    val_held = sorted(x for x in held_ids if x.startswith("v3-val-"))
    test_held = sorted(x for x in held_ids if x.startswith("v3-test-"))
    if len(scopes) != 14 or (len(val_held), len(test_held)) != (8, 6):
        raise ValueError("expected 14 approved scopes and held rows 8/6")
    if len(old_questions) != 170 or len({q["id"] for q in old_questions}) != 170:
        raise ValueError("expected exactly 170 unique original evaluation questions")
    if not held_ids.issubset({q["id"] for q in old_questions}):
        raise ValueError("held row is absent from immutable question source")

    retained = [q for q in old_questions if q["id"] not in held_ids]
    assignment, retained_witnesses = component_assignment(scopes, retained, rows(slots_path))
    by_split: dict[str, list[dict[str, Any]]] = {"validation": [], "test": []}
    for scope in scopes:
        if scope.get("authorization") != "REPLACEMENT_SCOPE_ONLY":
            raise ValueError(f"scope not approved: {scope.get('scope_id')}")
        by_split[assignment[scope["component_id"]]].append(scope)
    if len(by_split["validation"]) != 8 or len(by_split["test"]) != 6:
        raise ValueError("approved scope split counts not 8/6")
    components: dict[str, str] = {}
    for split, group in by_split.items():
        for scope in group:
            comp = scope["component_id"]
            if comp in components and components[comp] != split:
                raise ValueError(f"cross-split component conflict: {comp}")
            components[comp] = split

    allocations = []
    for split in ("validation", "test"):
        scopes_for_split = sorted(by_split[split], key=lambda x: x["scope_id"])
        old_for_split = val_held if split == "validation" else test_held
        for i, (scope, old_id) in enumerate(zip(scopes_for_split, old_for_split), 1):
            allocations.append({
                "allocation_id": f"train432-{split}-replacement-{i:02d}",
                "split": split,
                "scope_id": scope["scope_id"],
                "scope_digest": scope["scope_digest"],
                "instrument_id": scope["instrument_id"],
                "component_id": scope["component_id"],
                "physical_pdf_pages": scope["physical_pdf_pages"],
                "source_markdown_sha256": scope["source_markdown_sha256"],
                "source_quote_sha256": hashlib.sha256(scope["raw_source_quote_corrected_for_eval"].encode("utf-8") if scope.get("raw_source_quote_corrected_for_eval") else scope["raw_source_quote"].encode("utf-8")).hexdigest(),
                "displaces_query_id": old_id,
                "displaced_row_disposition": "REGRESSION_ONLY_EXCLUDED_FROM_METRICS",
                "authoring_authorized": True,
                "question_id": None,
            })
    OUT.mkdir(parents=True, exist_ok=True)
    allocation_path = OUT / "allocation.jsonl"
    allocation_path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in allocations), encoding="utf-8")
    regression_path = OUT / "regression-only-rows.jsonl"
    regression_rows = [{"query_id": qid, "split": "validation" if qid.startswith("v3-val-") else "test", "disposition": "REGRESSION_ONLY_EXCLUDED_FROM_METRICS", "source_question_sha256": hashlib.sha256(next(q for q in old_questions if q["id"] == qid)["query"].encode("utf-8")).hexdigest(), "source_record_immutable": True} for qid in sorted(held_ids)]
    regression_path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in regression_rows), encoding="utf-8")
    retained_path = OUT / "retained-component-witnesses.jsonl"
    retained_path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in retained_witnesses), encoding="utf-8")
    status = {
        "schema": "train432-replacement-allocation-v1",
        "gate": "PASS_FROZEN_REPLACEMENT_ALLOCATION",
        "validation_replacements": 8,
        "test_replacements": 6,
        "component_conflicts": 0,
        "split_frozen": True,
        "original_evaluation_questions_mutated": False,
        "exposed_rows_moved_to_regression_only": 14,
        "training_authorized": False,
        "evaluation_metrics_authorized": False,
        "current_law_validity_certified": False,
        "global_effect_closure_complete": False,
        "retained_evaluation_rows_checked": 156,
        "supersedes": "02-allocation (missed retained-component conflicts)",
    }
    status_path = OUT / "STATUS.json"
    write_json(status_path, status)
    manifest = {
        "schema": "train432-replacement-allocation-manifest-v1",
        "immutable_inputs": {p.relative_to(ROOT).as_posix(): sha(p) for p in inputs},
        "allocation_sha256": sha(allocation_path),
        "regression_only_sha256": sha(regression_path),
        "status_sha256": sha(status_path),
        "retained_witnesses_sha256": sha(retained_path),
        "allocation_count": len(allocations),
        "displaced_ids": sorted(held_ids),
    }
    write_json(OUT / "manifest.json", manifest)
    return status


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
