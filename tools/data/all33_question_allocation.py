"""Allocate one source-bound authoring slot per reviewed TRAIN component."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage


def allocate_reviewed_train_slots(
    units: list[dict],
    memberships: list[dict],
    split_rows: list[dict],
) -> tuple[list[dict], dict, list[dict]]:
    membership = {row["unit_id"]: row["component_id"] for row in memberships}
    train_components = {
        row["component_id"] for row in split_rows
        if row.get("split") == "train" and row.get("status") == "frozen"
    }
    by_component = defaultdict(list)
    for unit in units:
        cid = membership.get(unit["unit_id"])
        if cid in train_components and unit.get("disposition") == "eligible" and unit.get("semantic_reviewed") is True:
            by_component[cid].append(unit)

    missing = sorted(train_components - set(by_component))
    if missing:
        raise ValueError(f"train_component_has_no_reviewed_eligible_unit:{missing[0]}")

    selected = []
    for cid in sorted(train_components):
        candidates = sorted(
            by_component[cid],
            key=lambda row: (row.get("priority") != "A", row["instrument_id"], row["unit_id"]),
        )
        selected.append((cid, candidates[0]))

    # Round-robin instruments avoids allowing large statutes to occupy the
    # entire first authoring wave while preserving one fact per component.
    grouped = defaultdict(list)
    for cid, unit in selected:
        grouped[unit["instrument_id"]].append((cid, unit))
    ordered = []
    while any(grouped.values()):
        for instrument in sorted(grouped):
            if grouped[instrument]:
                ordered.append(grouped[instrument].pop(0))

    slots = []
    for index, (cid, unit) in enumerate(ordered, start=1):
        slots.append({
            "slot_id": f"all33-slot-{index:03d}-{unit['unit_id'].split('::')[-1]}",
            "unit_id": unit["unit_id"],
            "component_id": cid,
            "instrument_id": unit["instrument_id"],
            "source_id": unit["source_id"],
            "source_sha256": unit["source_sha256"],
            "family": unit["family"],
            "split": "train",
            "topic": unit["topic"],
            "priority": unit["priority"],
            "status": "authorized",
            "authoring_authorized": True,
            "allocation_basis": "one_reviewed_fact_per_frozen_train_component",
            "train_admitted": False,
        })

    covered_components = {row["component_id"] for row in slots}
    blockers = []
    passed = covered_components == train_components and len(slots) == len(train_components)
    if not passed:
        blockers.append({
            "code": "train_component_coverage_incomplete",
            "missing_component_ids": sorted(train_components - covered_components),
            "authoring_authorized": False,
        })
    targets = {
        "schema": "all33-bounded-question-allocation-v1",
        "passed": passed,
        "gate": "PASS_REVIEWED_COMPONENT_DERIVED_ALLOCATION" if passed else "STOP_ALLOCATION_INCOMPLETE",
        "authorized_train_slots": len(slots) if passed else 0,
        "train_components": len(train_components),
        "train_component_coverage": len(covered_components) / max(1, len(train_components)),
        "train_instrument_presence": len({row["instrument_id"] for row in slots}),
        "topic_counts": dict(Counter(row["topic"] for row in slots)),
        "priority_counts": dict(Counter(row["priority"] for row in slots)),
        "quota_derivation": "one slot per semantically reviewed frozen TRAIN component; no requested-count padding",
        "authoring_allowed": passed,
        "train_admitted": False,
    }
    return slots, targets, blockers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r24-semantic-closed")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-coverage-v2-r24-semantic-closed/05-allocation")
    args = parser.parse_args()
    slots, targets, blockers = allocate_reviewed_train_slots(
        load_jsonl(args.base / "02-answer-units/answer-units.jsonl"),
        load_jsonl(args.base / "03-components/unit-membership.jsonl"),
        load_jsonl(args.base / "04-split/component-split.jsonl"),
    )
    write_stage(
        args.out,
        {
            "question-slots.jsonl": slots,
            "coverage-targets.json": targets,
            "blockers.jsonl": blockers,
        },
        schema="all33-bounded-question-allocation-manifest-v1",
        inputs=[
            args.base / "02-answer-units/manifest.json",
            args.base / "03-components/manifest.json",
            args.base / "04-split/manifest.json",
            Path(__file__),
        ],
        passed=targets["passed"],
    )
    print(json.dumps(targets, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
