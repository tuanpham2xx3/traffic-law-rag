"""Propose deterministic component splits and coverage-derived review slots.

The proposal stays closed for authoring until semantic duplicate/component review
is complete. Previously training-designated families can never enter new eval.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage


def assign_components(components: list[dict], old_decisions: list[dict], *, seed: int = 20261103) -> tuple[list[dict], list[dict], dict]:
    prior_train = {row.get("canonical_family") for row in old_decisions if row.get("split") == "train"}
    prior_eval = {row.get("canonical_family") for row in old_decisions if row.get("split") in {"gold_blocked", "heldout", "validation", "test"}}
    proposals = []
    exposures = []
    for component in sorted(components, key=lambda row: row["component_id"]):
        families = set(component["families"])
        prior_train_overlap = sorted(families & prior_train)
        if component["disposition"] == "quarantined":
            split, basis = "quarantine", "unresolved_effect_or_declaration"
        elif component["disposition"] == "excluded":
            split, basis = "excluded", "no_eligible_normative_candidate"
        elif prior_train_overlap:
            split, basis = "train", "prior_training_designation_forces_train"
        else:
            fraction = int(sha_bytes(f"{seed}:{component['component_id']}".encode())[:8], 16) / 2**32
            split = "train" if fraction < .70 else "validation" if fraction < .85 else "test"
            basis = "seeded_component_assignment"
        proposals.append({"component_id": component["component_id"], "families": component["families"],
                          "instruments": component["instruments"], "split": split, "basis": basis,
                          "prior_training_families": prior_train_overlap, "candidate_units": component["candidate_units"],
                          "status": "proposed_pending_semantic_component_review", "train_admitted": False})
        if split == "train":
            for family in sorted(families & prior_eval):
                exposures.append({"family": family, "new_component_id": component["component_id"],
                                  "new_split": "train", "old_evaluation_status_for_this_revision": "exposed_regression",
                                  "old_artifacts_modified": False})
    eval_leaks = [family for row in proposals if row["split"] in {"validation", "test"} for family in row["prior_training_families"]]
    duplicates = [family for family, count in Counter(f for row in proposals for f in row["families"]).items() if count != 1]
    passed_structural = not eval_leaks and not duplicates and len(proposals) == len(components)
    audit = {"schema": "all33-proposed-split-audit-v1", "passed": False,
             "gate": "STOP_SEMANTIC_COMPONENT_REVIEW_REQUIRED", "structural_checks_passed": passed_structural,
             "components": len(proposals), "split_components": dict(Counter(row["split"] for row in proposals)),
             "split_candidate_units": dict(Counter({split: sum(row["candidate_units"] for row in proposals if row["split"] == split)
                                                      for split in {row["split"] for row in proposals}})),
             "prior_training_family_eval_leaks": eval_leaks, "duplicate_family_assignments": duplicates,
             "exposed_old_evaluation_families": len(exposures), "seed": seed,
             "semantic_duplicate_closure_reviewed": False, "split_frozen_for_authoring": False,
             "current_baseline_training_lineage_fully_certified": False,
             "limitations": ["The candidate split accounts for the corrected TRAIN332 split registry.",
                             "Historical baseline model lineage beyond this registry still needs verification before calling new test blind.",
                             "No question authoring or model selection is authorized by a proposed split."]}
    return proposals, exposures, audit


def allocate_questions(units: list[dict], memberships: list[dict], split: list[dict], *, review_batch: int = 50) -> tuple[list[dict], dict]:
    by_component = {row["component_id"]: row for row in split}
    membership = {row["unit_id"]: row for row in memberships}
    train_units = [unit for unit in units if unit["disposition"] == "eligible" and
                   by_component[membership[unit["unit_id"]]["component_id"]]["split"] == "train"]
    # Raw paragraph multiplicity never inflates quota; literal equivalent bodies
    # are one slot. Same article/context is reviewed together at component level.
    seen = set()
    unique = []
    for unit in sorted(train_units, key=lambda row: (row["instrument_id"], row["unit_id"])):
        key = " ".join((unit["inherited_clause_context"] + " " + unit["quote"]).casefold().split())
        if key not in seen:
            unique.append(unit)
            seen.add(key)
    grouped = defaultdict(list)
    for unit in unique:
        grouped[unit["instrument_id"]].append(unit)
    # Round-robin instruments for the first review batch, then content priority.
    ordered = []
    while any(grouped.values()):
        for instrument in sorted(grouped):
            if grouped[instrument]:
                ordered.append(grouped[instrument].pop(0))
    slots = []
    for index, unit in enumerate(ordered):
        cid = membership[unit["unit_id"]]["component_id"]
        slots.append({"slot_id": "slot::" + unit["unit_id"], "unit_id": unit["unit_id"],
                      "component_id": cid, "instrument_id": unit["instrument_id"], "source_id": unit["source_id"],
                      "source_sha256": unit["source_sha256"], "family": unit["family"], "split": "train",
                      "topic": unit["topic"], "priority": unit["priority"],
                      "status": "pending_component_and_unit_semantic_review", "authoring_authorized": False,
                      "review_batch": 1 if index < review_batch else None})
    priority_a = sum(row["priority"] == "A" for row in slots)
    summary = {"schema": "all33-question-allocation-proposal-v1", "passed": False,
               "gate": "STOP_SPLIT_AND_UNIT_REVIEW_REQUIRED", "proposal_train_slots": len(slots),
               "authorized_train_slots": 0, "review_batch_size": min(review_batch, len(slots)),
               "proposed_train_instrument_presence": len({row["instrument_id"] for row in slots}),
               "proposed_train_topic_counts": dict(Counter(row["topic"] for row in slots)),
               "priority_a_structural_slots": priority_a,
               "structural_80pct_priority_a_target": (priority_a * 8 + 9) // 10,
               "structural_60pct_overall_target": (len(slots) * 6 + 9) // 10,
               "coverage_denominator_semantic_reviewed": False,
               "target_note": "These are structural review workload estimates. Final question quota requires atomic-fact/duplicate review.",
               "authoring_allowed": False, "train_admitted": False}
    return slots, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2")
    parser.add_argument("--old-split", type=Path, default=ROOT / "reports/train332-freeze-v1/split-decisions.json")
    parser.add_argument("--stage", choices=("split", "allocation"), required=True)
    args = parser.parse_args()
    if args.stage == "split":
        component_file = args.base / "03-components/components.jsonl"
        old = json.loads(args.old_split.read_text(encoding="utf-8-sig"))
        split, exposures, audit = assign_components(load_jsonl(component_file), old)
        write_stage(args.base / "04-split", {"component-split.jsonl": split, "exposed-old-evaluation.jsonl": exposures,
                                           "split-audit.json": audit}, schema="all33-proposed-component-split-manifest-v1",
                    inputs=[component_file, args.old_split, Path(__file__)], passed=False)
        print(json.dumps(audit, ensure_ascii=False, indent=2))
    else:
        unit_file = args.base / "02-answer-units/answer-units.jsonl"
        member_file = args.base / "03-components/unit-membership.jsonl"
        split_file = args.base / "04-split/component-split.jsonl"
        slots, summary = allocate_questions(load_jsonl(unit_file), load_jsonl(member_file), load_jsonl(split_file))
        blockers = [{"code": "semantic_component_and_unit_review_pending", "authoring_authorized": False}]
        write_stage(args.base / "05-allocation", {"question-slots.jsonl": slots, "coverage-targets.json": summary,
                                                "blockers.jsonl": blockers}, schema="all33-proposed-allocation-manifest-v1",
                    inputs=[unit_file, member_file, split_file, Path(__file__)], passed=False)
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
