"""Build a fail-closed feasibility proposal for evaluation coverage beyond Val70.

This does not author questions, freeze a split, or read locked-test content.
It applies TRAIN431 family protection to the existing all33 structural graph.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from tools.data.all33_split_v2 import assign_components

ROOT = Path(__file__).resolve().parents[2]
R6 = ROOT / "reports/all33-coverage-v2-r6"
OLD_SPLIT = ROOT / "reports/train332-freeze-v1/split-decisions.json"
TRAIN = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/S431/train-pairs.jsonl"
CURRENT_VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
CURRENT_EVAL_MANIFEST = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/manifest.json"
OUT = ROOT / "reports/train431-question-roles-v1/02-eval-v2-feasibility"

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise FileExistsError(f"immutable_output_exists:{out}")

    units_path = R6 / "02-answer-units/answer-units.jsonl"
    units_manifest = R6 / "02-answer-units/manifest.json"
    components_path = R6 / "03-components/components.jsonl"
    membership_path = R6 / "03-components/unit-membership.jsonl"
    components_manifest = R6 / "03-components/manifest.json"
    units_manifest_doc, components_manifest_doc = read_json(units_manifest), read_json(components_manifest)
    if units_manifest_doc.get("passed") is not True or components_manifest_doc.get("passed") is not True:
        raise ValueError("structural_stage_manifest_not_passed")
    if components_manifest_doc.get("inputs", [])[0].get("sha256") != sha(units_path):
        raise ValueError("component_graph_not_bound_to_r6_answer_units")

    old_decisions = read_json(OLD_SPLIT)
    train_rows = read_jsonl(TRAIN)
    train_families = {str(row["canonical_family"]) for row in train_rows if row.get("canonical_family")}
    if len(train_families) < 100 or len({str(row["query_id"]) for row in train_rows}) != 431:
        raise ValueError("safeTRAIN431_shape_or_family_inventory_invalid")
    protected_eval_families = {str(row.get("canonical_family")) for row in old_decisions
                               if row.get("split") in {"gold_blocked", "heldout", "validation", "test"}
                               and row.get("canonical_family")}
    # Current validation is known and may not be recycled into the new selection revision.
    val_records = read_jsonl(CURRENT_VALIDATION)
    if len(val_records) != 70:
        raise ValueError("current_validation_count_changed")
    for row in val_records:
        vscope = row.get("version_scope", {})
        instrument = vscope.get("instrument_id")
        citation = (row.get("positive_evidence") or [{}])[0].get("citation", {})
        article = citation.get("article")
        if instrument and article:
            protected_eval_families.add(f"{instrument}::dieu_{int(article)}")

    merged_prior = list(old_decisions)
    merged_prior.extend({"canonical_family": family, "split": "train"} for family in sorted(train_families))
    components = read_jsonl(components_path)
    split_rows, exposure_rows, audit = assign_components(components, merged_prior, seed=20261105)
    # Do not recycle known prior eval families as a new validation/test case.
    for row in split_rows:
        if set(row.get("families", [])) & protected_eval_families and row.get("split") in {"validation", "test"}:
            row["split"] = "exposed_regression"
            row["basis"] = "known_prior_evaluation_family_excluded_from_new_metrics"
            row["status"] = "proposed_exposed_regression_pending_semantic_review"

    membership = {row["unit_id"]: row for row in read_jsonl(membership_path)}
    split_by_component = {row["component_id"]: row for row in split_rows}
    units = read_jsonl(units_path)
    by_split = {name: [] for name in ("train", "validation", "test", "exposed_regression", "quarantine", "excluded")}
    for unit in units:
        member = membership[unit["unit_id"]]
        by_split[split_by_component[member["component_id"]]["split"]].append(unit)
    topics = sorted({u["topic"] for u in units})
    coverage = {split: {topic: sum(u.get("disposition") == "eligible" and member.get("component_disposition") == "candidate"
                                   for u in rows if (member := membership[u["unit_id"]]) and u.get("topic") == topic)
                       for topic in topics} for split, rows in by_split.items()}
    filtered_candidate_units = {}
    for split in ("validation", "test"):
        filtered_candidate_units[split] = sum(
            u.get("disposition") == "eligible"
            and membership[u["unit_id"]].get("component_disposition") == "candidate"
            and u.get("family") not in train_families
            and u.get("family") not in protected_eval_families
            for u in by_split[split]
        )
    train_overlap = sorted({family for row in split_rows if row["split"] in {"validation", "test"}
                            for family in row.get("families", []) if family in train_families})
    if train_overlap:
        raise ValueError(f"TRAIN431_FAMILY_LEAKS_REMAIN:{train_overlap[:10]}")

    audit.update({"schema": "train431-eval-v2-structural-feasibility-v1",
                  "gate": "HOLD_SEMANTIC_CLOSURE_AND_TEST_COMPONENT_IDENTITY",
                  "passed": False, "train431_family_overlap_after_reallocation": 0,
                  "known_prior_eval_families_protected": len(protected_eval_families),
                  "unopened_locked_test": True,
                  "new_eval_split_frozen": False,
                  "semantic_duplicate_closure_reviewed": False,
                  "baseline_training_lineage_fully_certified": False,
                  "authoring_authorized": False,
                  "limitations": [
                      "This is only a structural proposal; it does not certify semantic uniqueness or legal facts.",
                      "The locked test was not read. Its source/component identities were not added to the protected registry.",
                      "The previous all33 proposal's 4 validation and 7 test exact-family overlaps with TRAIN431 are rerouted to TRAIN by this derivative.",
                      "No questions, candidate pools, labels, or evaluation metrics were created.",
                  ]})

    out.mkdir(parents=True)
    write_jsonl(out / "component-split-proposal.jsonl", split_rows)
    write_jsonl(out / "exposed-family-receipts.jsonl", exposure_rows)
    summary = {"schema": "train431-eval-v2-feasibility-summary-v1", "gate": audit["gate"],
               "passed": False, "locked_test_content_read": False,
               "train431_questions": 431, "train431_pairs": len(train_rows),
               "train431_families_protected": len(train_families),
               "component_splits": dict(Counter(r["split"] for r in split_rows)),
               "eligible_structural_units_by_split_and_topic": coverage,
               "candidate_validation_units_after_exact_family_protection": filtered_candidate_units["validation"],
               "candidate_test_units_after_exact_family_protection": filtered_candidate_units["test"],
               "known_prior_evaluation_families_protected": len(protected_eval_families),
               "train_family_overlap_in_proposed_validation_test": 0,
               "semantic_closure_complete": False,
               "unopened_locked_test_component_identity_available": False,
               "authoring_authorized": False,
               "next_gates": ["review semantic duplicates for selected source components", "bind current locked-test replacement component IDs without exposing labels", "review source-bound facts and answerability", "freeze a new validation component split", "build and review candidate pools", "then run coverage-stratification verifier"]}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (out / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = {"answer_units_manifest": sha(units_manifest), "components_manifest": sha(components_manifest),
              "old_split_decisions": sha(OLD_SPLIT), "safeTRAIN431_pairs": sha(TRAIN),
              "current_validation_questions": sha(CURRENT_VALIDATION),
              "current_evaluation_manifest": sha(CURRENT_EVAL_MANIFEST),
              "split_builder": sha(ROOT / "tools/data/all33_split_v2.py"),
              "feasibility_builder": sha(Path(__file__))}
    outputs = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / "manifest.json").write_text(json.dumps({"schema": "train431-eval-v2-feasibility-manifest-v1",
        "input_hashes": inputs, "output_hashes": outputs, "test_content_read": False,
        "optimizer_steps": 0, "provider_calls": 0}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
