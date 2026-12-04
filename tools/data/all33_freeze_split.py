"""Freeze a leakage-safe split for a semantically closed bounded revision."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS


def freeze_split(
    components: list[dict],
    old_decisions: list[dict],
    baseline_metadata: list[dict],
    protected_instruments: set[str],
    semantic_closure_reviewed: bool,
    baseline_lineage_verified: bool,
    *,
    seed: int = 20261103,
) -> tuple[list[dict], list[dict], dict]:
    if not semantic_closure_reviewed:
        raise ValueError("semantic_component_closure_not_certified")
    if not baseline_lineage_verified:
        raise ValueError("baseline_lineage_not_verified")

    prior_train = {row.get("canonical_family") for row in old_decisions if row.get("split") == "train"}
    prior_eval = {
        row.get("canonical_family")
        for row in old_decisions
        if row.get("split") in {"gold_blocked", "heldout", "validation", "test"}
    }
    baseline_train_families = {
        row["family"] for row in baseline_metadata
        if row.get("role") == "train" and row.get("location_status") == "exact_chunk_family"
    }
    baseline_train_docs = {
        row["family"].split("::", 1)[0] for row in baseline_metadata
        if row.get("role") == "train" and row.get("location_status") != "exact_chunk_family"
    }
    baseline_eval_families: dict[str, set[str]] = {}
    baseline_eval_docs: dict[str, set[str]] = {}
    for row in baseline_metadata:
        role = row.get("role")
        if role not in {"validation", "test"}:
            continue
        family, doc = row["family"], row["family"].split("::", 1)[0]
        target = baseline_eval_families if row.get("location_status") == "exact_chunk_family" else baseline_eval_docs
        target.setdefault(family if target is baseline_eval_families else doc, set()).add(role)

    split_rows = []
    exposures = []
    for component in sorted(components, key=lambda row: row["component_id"]):
        families = set(component["families"])
        instruments = set(component["instruments"])
        training_exposure = sorted(
            (families & (prior_train | baseline_train_families))
            | {family for family in families if family.split("::", 1)[0] in baseline_train_docs}
        )
        eval_roles = set()
        for family in families:
            eval_roles.update(baseline_eval_families.get(family, set()))
        for instrument in instruments:
            eval_roles.update(baseline_eval_docs.get(instrument, set()))

        if component["disposition"] == "quarantined" or instruments & protected_instruments:
            split, basis = "quarantine", "quarantined_or_protected_component"
        elif component["disposition"] == "excluded":
            split, basis = "excluded", "no_eligible_reviewed_unit"
        elif training_exposure:
            split, basis = "train", "prior_or_baseline_training_exposure"
        elif len(eval_roles) == 1:
            split, basis = next(iter(eval_roles)), "preserve_baseline_protected_evaluation_role"
        elif len(eval_roles) > 1:
            split, basis = "quarantine", "conflicting_baseline_evaluation_roles"
        else:
            fraction = int(sha_bytes(f"{seed}:{component['component_id']}".encode())[:8], 16) / 2**32
            split = "train" if fraction < 0.70 else "validation" if fraction < 0.85 else "test"
            basis = "seeded_closed_component_assignment"

        row = {
            "component_id": component["component_id"],
            "families": component["families"],
            "instruments": component["instruments"],
            "candidate_units": component["candidate_units"],
            "split": split,
            "basis": basis,
            "baseline_or_prior_train_families": training_exposure,
            "status": "frozen",
            "authoring_authorized": split == "train" and component["disposition"] == "candidate",
            "train_admitted": False,
        }
        split_rows.append(row)
        if split == "train":
            for family in sorted(families & prior_eval):
                exposures.append({
                    "family": family,
                    "new_component_id": component["component_id"],
                    "new_split": "train",
                    "old_evaluation_status_for_this_revision": "exposed_regression",
                    "old_artifacts_modified": False,
                })

    baseline_train_eval_leaks = [
        family
        for row in split_rows if row["split"] in {"validation", "test"}
        for family in row["baseline_or_prior_train_families"]
    ]
    protected_train_leaks = [
        row["component_id"] for row in split_rows
        if row["split"] == "train" and set(row["instruments"]) & protected_instruments
    ]
    family_counts = Counter(family for row in split_rows for family in row["families"])
    duplicate_family_assignments = sorted(family for family, count in family_counts.items() if count != 1)
    passed = not baseline_train_eval_leaks and not protected_train_leaks and not duplicate_family_assignments
    audit = {
        "schema": "all33-bounded-frozen-split-v1",
        "passed": passed,
        "gate": "PASS_FROZEN_FOR_AUTHORIZED_ALLOCATION" if passed else "STOP_SPLIT_LEAKAGE",
        "components": len(split_rows),
        "component_split_counts": dict(Counter(row["split"] for row in split_rows)),
        "candidate_unit_split_counts": {
            split: sum(row["candidate_units"] for row in split_rows if row["split"] == split)
            for split in sorted({row["split"] for row in split_rows})
        },
        "baseline_training_eval_leaks": baseline_train_eval_leaks,
        "protected_train_leaks": protected_train_leaks,
        "duplicate_family_assignments": duplicate_family_assignments,
        "exposed_old_evaluation_families": len(exposures),
        "semantic_duplicate_closure_reviewed": True,
        "current_baseline_training_lineage_fully_certified": True,
        "split_frozen_for_authoring": passed,
        "authoring_authorized": passed,
        "train_admitted": False,
        "seed": seed,
    }
    return split_rows, exposures, audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r24-semantic-closed")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-coverage-v2-r24-semantic-closed/04-split")
    args = parser.parse_args()
    lineage = ROOT / "reports/all33-baseline-lineage-v1/audit-v2"
    repair = ROOT / "reports/all33-lineage-repaired-split-v2"
    lineage_summary = json.loads((lineage / "summary.json").read_text(encoding="utf-8"))
    repair_audit = json.loads((repair / "split-audit.json").read_text(encoding="utf-8"))
    closure_summary = json.loads((args.base / "03-components/summary.json").read_text(encoding="utf-8"))
    lineage_verified = (
        lineage_summary.get("baseline_model_origin_hash_verified") is True
        and lineage_summary.get("training_lineage_recovered") is True
        and repair_audit.get("passed") is True
        and repair_audit.get("baseline_lineage_overlap_after_repair") == []
    )
    metadata = load_jsonl(lineage / "baseline-train-chunks.jsonl") + load_jsonl(
        lineage / "baseline-protected-chunk-metadata.jsonl"
    )
    old_decisions = json.loads((ROOT / "reports/train332-freeze-v1/split-decisions.json").read_text(encoding="utf-8-sig"))
    split, exposures, audit = freeze_split(
        load_jsonl(args.base / "03-components/components.jsonl"),
        old_decisions,
        metadata,
        PROTECTED_INSTRUMENTS,
        closure_summary.get("semantic_duplicate_closure_reviewed") is True,
        lineage_verified,
    )
    write_stage(
        args.out,
        {
            "component-split.jsonl": split,
            "exposed-old-evaluation.jsonl": exposures,
            "split-audit.json": audit,
        },
        schema="all33-bounded-frozen-split-manifest-v1",
        inputs=[
            args.base / "03-components/manifest.json",
            lineage / "manifest.json",
            repair / "manifest.json",
            ROOT / "reports/train332-freeze-v1/split-decisions.json",
            Path(__file__),
        ],
        passed=audit["passed"],
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
