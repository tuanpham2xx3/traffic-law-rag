"""Create-only salvage audit for the frozen reranker draft.

This module never admits rows.  It identifies the mechanically reusable TRAIN
subset and records the work still required before a dataset can be frozen.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _family(chunk_id: str, decisions: dict[str, dict[str, Any]]) -> str | None:
    row = decisions.get(chunk_id)
    if row and row.get("canonical_family"):
        return row["canonical_family"]
    # Gold can point to an older chunk edition.  The article family is still
    # explicit in the immutable identifier, but the exact chunk must be rebound.
    match = re.match(r"^(.+?::dieu_[^:]+)(?:::|$)", chunk_id)
    return match.group(1) if match else None


def audit_salvage(
    positives: list[dict[str, Any]],
    negatives: list[dict[str, Any]],
    split_rows: list[dict[str, Any]],
    validation_cases: list[dict[str, Any]],
    test_cases: list[dict[str, Any]],
) -> dict[str, Any]:
    decisions = {row["chunk_id"]: row for row in split_rows}
    train_negatives: dict[str, set[str]] = {}
    for row in negatives:
        decision = decisions.get(row.get("candidate_chunk_id"))
        if not decision or decision.get("split") != "train" or row.get("verified_negative") is not True:
            continue
        passage_hash = row.get("passage_sha256")
        if isinstance(passage_hash, str) and passage_hash:
            train_negatives.setdefault(row.get("query_id"), set()).add(passage_hash)

    train_positive = []
    for row in positives:
        decision = decisions.get(row.get("positive_chunk_id"))
        if decision and decision.get("split") == "train":
            train_positive.append(row)
    reusable = sorted(row["id"] for row in train_positive if len(train_negatives.get(row["id"], set())) >= 2)
    missing = sorted(row["id"] for row in train_positive if len(train_negatives.get(row["id"], set())) < 2)
    reusable_families = sorted(
        {_family(row["positive_chunk_id"], decisions) for row in train_positive if row["id"] in reusable}
        - {None}
    )

    def eval_inventory(cases: list[dict[str, Any]], split: str) -> dict[str, Any]:
        families = sorted(
            {
                _family(chunk_id, decisions)
                for case in cases
                for chunk_id in case.get("relevant_chunk_ids", [])
            }
            - {None}
        )
        unresolved = sorted(
            {
                chunk_id
                for case in cases
                for chunk_id in case.get("relevant_chunk_ids", [])
                if chunk_id not in decisions
            }
        )
        return {
            "split": split,
            "case_count": len(cases),
            "case_ids": [case.get("id") for case in cases],
            "human_approved": sum(case.get("status") == "human_approved" for case in cases),
            "families": families,
            "family_count": len(families),
            "family_identity_basis": "split_registry_else_declared_article_prefix",
            "train_family_overlap": sorted(set(families) & set(reusable_families)),
            "unresolved_relevant_chunk_ids": unresolved,
            "reranker_pairs_materialized": False,
        }

    validation = eval_inventory(validation_cases, "validation")
    test = eval_inventory(test_cases, "test")
    blockers = [
        "remine_and_rejudge_negatives_for_missing_train_queries",
        "rebind_validation_to_current_chunk_revision_and_materialize_reranker_pairs",
        "rebind_test_to_current_chunk_revision_and_materialize_reranker_pairs",
        "run_pair384_audit_on_current_validation_and_test_pairs",
        "record_same_protocol_unfinetuned_baseline",
        "establish_or_explicitly_bound_dataset_representativeness",
    ]
    issues = []
    if validation["train_family_overlap"] or test["train_family_overlap"]:
        issues.append("evaluation_train_family_overlap")
    if validation["unresolved_relevant_chunk_ids"] or test["unresolved_relevant_chunk_ids"]:
        issues.append("evaluation_chunks_not_in_split_registry")
    return {
        "schema": "amendment-train-salvage-audit-v1",
        "gate": "STOP_NOT_MET_DATASET_CONTRACT",
        "passed": False,
        "train_ready": False,
        "train_admitted": False,
        "frozen_positive_rows": len(positives),
        "frozen_negative_rows": len(negatives),
        "train_positive_rows": len(train_positive),
        "minimal_reusable_train_rows": len(reusable),
        "minimal_reusable_query_ids": reusable,
        "train_queries_missing_verified_negatives": len(missing),
        "missing_negative_query_ids": missing,
        "minimal_reusable_families": reusable_families,
        "validation": validation,
        "test": test,
        "integrity_issues": issues,
        "blockers": blockers,
        "recommendation": "Repair the 30 negative deficits and package independent evaluation pairs before baseline or training.",
    }


def run(
    frozen: Path,
    negatives: Path,
    split: Path,
    validation: Path,
    test: Path,
    output: Path,
) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    inputs = [frozen, negatives, split, validation, test]
    result = audit_salvage(
        read_jsonl(frozen),
        read_jsonl(negatives),
        json.loads(split.read_text(encoding="utf-8")),
        yaml.safe_load(validation.read_text(encoding="utf-8"))["cases"],
        yaml.safe_load(test.read_text(encoding="utf-8"))["cases"],
    )
    output.mkdir(parents=True, exist_ok=False)
    (output / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "REPORT.md").write_text(
        "# Frozen299 salvage audit\n\n"
        f"- Gate: `{result['gate']}`\n"
        f"- Minimal reusable TRAIN rows: {result['minimal_reusable_train_rows']}\n"
        f"- TRAIN rows missing negatives: {result['train_queries_missing_verified_negatives']}\n"
        f"- Validation/test cases: {result['validation']['case_count']}/{result['test']['case_count']}\n"
        "- Train admitted: `false`\n",
        encoding="utf-8",
    )
    outputs = [output / "audit.json", output / "REPORT.md"]
    manifest = {
        "schema": "amendment-train-salvage-manifest-v1",
        "inputs": {str(path): digest(path) for path in inputs},
        "outputs": {path.name: digest(path) for path in outputs},
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--negatives", type=Path, required=True)
    parser.add_argument("--split", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.frozen, args.negatives, args.split, args.validation, args.test, args.output)))


if __name__ == "__main__":
    main()
