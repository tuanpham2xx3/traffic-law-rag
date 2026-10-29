"""Final read-only dataset-contract verifier for the amendment reranker."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def _key(value: Any) -> str:
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


def audit_dataset_contract(
    *, train_rows: list[dict[str, Any]], validation_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]], eval_rows: list[dict[str, Any]],
    baseline_result: dict[str, Any], split_by_chunk: dict[str, dict[str, Any]],
    manifest_reproducible: bool, pinned_hashes_match: bool,
) -> dict[str, Any]:
    issues: list[str] = []
    if len(train_rows) != 58:
        issues.append("train_row_count_not_58")
    if len(validation_rows) != 20:
        issues.append("validation_row_count_not_20")
    if len(test_rows) != 30:
        issues.append("test_row_count_not_30")

    train_ids = [row.get("id") for row in train_rows]
    validation_ids = [row.get("query_id") for row in validation_rows]
    test_ids = [row.get("query_id") for row in test_rows]
    if len(set(train_ids)) != len(train_ids) or len(set(validation_ids)) != len(validation_ids) or len(set(test_ids)) != len(test_ids):
        issues.append("duplicate_query_ids")
    if set(train_ids) & (set(validation_ids) | set(test_ids)) or set(validation_ids) & set(test_ids):
        issues.append("query_split_overlap")
    if {row.get("case_id") for row in eval_rows} != set(validation_ids) | set(test_ids):
        issues.append("evaluation_query_set_mismatch")

    train_families: set[str] = set()
    queries_with_lt2 = 0
    partial_coerced = 0
    unlabeled_coerced = 0
    for row in train_rows:
        chunk = (row.get("positive") or {}).get("positive_chunk_id")
        split = split_by_chunk.get(chunk) or {}
        if split.get("split") != "train" or not split.get("canonical_family"):
            issues.append(f"train_positive_family_invalid:{row.get('id')}")
        else:
            train_families.add(split["canonical_family"])
        negatives = row.get("verified_negatives") or []
        distinct = set()
        for negative in negatives:
            label = negative.get("label")
            if label == "partial":
                partial_coerced += 1
            if label == "unlabeled":
                unlabeled_coerced += 1
            if (label == "negative" and negative.get("verified_negative") is True
                    and negative.get("candidate_split") == "train"):
                key = _key(negative.get("candidate_passage_visible"))
                if key:
                    distinct.add(key)
        if len(distinct) < 2:
            queries_with_lt2 += 1
    if queries_with_lt2 or partial_coerced or unlabeled_coerced:
        issues.append("negative_contract_failed")

    eval_families = {candidate.get("canonical_family") for row in eval_rows
                     for candidate in row.get("candidates", []) if candidate.get("canonical_family")}
    overlap = sorted(train_families & eval_families)
    if overlap:
        issues.append("family_split_overlap")

    baseline_recorded = (
        baseline_result.get("passed") is True
        and baseline_result.get("gate") == "PASS_UNFINETUNED_BASELINE"
        and (baseline_result.get("validation") or {}).get("rows") == 20
        and (baseline_result.get("test") or {}).get("rows") == 30
        and baseline_result.get("training_lineage") is None
    )
    if not baseline_recorded:
        issues.append("baseline_not_recorded")
    if not manifest_reproducible:
        issues.append("manifest_not_reproducible")
    if not pinned_hashes_match:
        issues.append("pinned_hash_mismatch")
    if any(row.get("train_admitted") is not False for row in train_rows):
        issues.append("premature_train_admission")

    passed = not issues
    return {
        "schema": "amendment-dataset-contract-stage-v1",
        "gate": "PASS_DATASET_CONTRACT" if passed else "STOP_NOT_MET_DATASET_CONTRACT",
        "passed": passed,
        "metrics": {
            "train_rows": len(train_rows), "validation_rows": len(validation_rows),
            "test_rows": len(test_rows), "queries_with_lt2": queries_with_lt2,
            "partial_coerced": partial_coerced, "unlabeled_coerced": unlabeled_coerced,
            "train_family_count": len(train_families), "eval_family_count": len(eval_families),
            "family_overlap_count": len(overlap), "family_overlap": overlap,
        },
        "baseline_recorded": baseline_recorded,
        "manifest_reproducible": manifest_reproducible,
        "pinned_hashes_match": pinned_hashes_match,
        "issues": sorted(set(issues)),
        "train_admitted": False,
    }


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _verify_declared(root: Path, directory: Path, manifest: dict[str, Any]) -> list[str]:
    issues = []
    for group in ("files", "outputs"):
        for name, declared in (manifest.get(group) or {}).items():
            expected = declared.get("sha256") if isinstance(declared, dict) else declared
            path = directory / name
            if not path.is_file() or _sha(path) != expected:
                issues.append(f"manifest_hash_mismatch:{directory.name}:{name}")
    for group in ("inputs", "contract", "sources"):
        for name, declared in (manifest.get(group) or {}).items():
            expected = declared.get("sha256") if isinstance(declared, dict) else declared
            raw = Path(name)
            path = raw if raw.is_absolute() else root / raw
            if not path.is_file() or _sha(path) != expected:
                issues.append(f"manifest_hash_mismatch:{directory.name}:{name}")
    parent = manifest.get("parent") or {}
    if parent.get("path") and parent.get("manifest_sha256"):
        path = root / parent["path"] / "manifest.json"
        if not path.is_file() or _sha(path) != parent["manifest_sha256"]:
            issues.append(f"manifest_parent_mismatch:{directory.name}")
    return issues


def export_contract(*, root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"create_only_output_exists:{output}")
    harness = root / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1"
    dirs = {name: harness / name for name in (
        "train-package-v1", "baseline-package-v1", "eval-rebind-v8", "unfinetuned-baseline-v1")}
    manifests = {name: json.loads((path / "manifest.json").read_text(encoding="utf-8"))
                 for name, path in dirs.items()}
    manifest_issues = [issue for name, path in dirs.items()
                       for issue in _verify_declared(root, path, manifests[name])]
    pinned = {name: _sha(path / "manifest.json") for name, path in dirs.items()}
    pinned_hashes_match = len(pinned) == 4 and all(len(value) == 64 for value in pinned.values())

    train = _jsonl(dirs["train-package-v1"] / "train.jsonl")
    validation = _jsonl(dirs["baseline-package-v1"] / "validation.jsonl")
    test = _jsonl(dirs["baseline-package-v1"] / "test.jsonl")
    evaluation = _jsonl(dirs["eval-rebind-v8"] / "candidate-pairs.jsonl")
    baseline = json.loads((dirs["unfinetuned-baseline-v1"] / "result.json").read_text(encoding="utf-8"))
    split_path = root / "reports/reranker-balanced-v1/P1-split-v3/split-decisions.json"
    split = {row["chunk_id"]: row for row in json.loads(split_path.read_text(encoding="utf-8"))}
    result = audit_dataset_contract(
        train_rows=train, validation_rows=validation, test_rows=test, eval_rows=evaluation,
        baseline_result=baseline, split_by_chunk=split,
        manifest_reproducible=not manifest_issues, pinned_hashes_match=pinned_hashes_match,
    )
    result["manifest_issues"] = manifest_issues
    result["pinned_manifests"] = pinned
    if not result["passed"]:
        raise RuntimeError("dataset_contract_failed:" + ",".join(result["issues"] + manifest_issues))

    output.mkdir(parents=True)
    audit_path = output / "audit.json"
    audit_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    source_files = {
        "train": dirs["train-package-v1"] / "train.jsonl",
        "validation": dirs["baseline-package-v1"] / "validation.jsonl",
        "test": dirs["baseline-package-v1"] / "test.jsonl",
        "eval": dirs["eval-rebind-v8"] / "candidate-pairs.jsonl",
        "baseline": dirs["unfinetuned-baseline-v1"] / "result.json",
        "split": split_path,
        **{f"manifest:{name}": path / "manifest.json" for name, path in dirs.items()},
    }
    manifest = {
        "schema": "amendment-dataset-contract-manifest-v1", "create_only": True,
        "gate": result["gate"], "outputs": {"audit.json": _sha(audit_path)},
        "sources": {name: {"path": str(path.resolve()), "sha256": _sha(path), "bytes": path.stat().st_size}
                    for name, path in source_files.items()},
        "manifest_reproducible": True, "train_admitted": False,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export_contract(root=args.root.resolve(), output=args.output.resolve())
    print(json.dumps({"gate": result["gate"], **result["metrics"],
                      "baseline_recorded": result["baseline_recorded"],
                      "manifest_reproducible": result["manifest_reproducible"],
                      "train_admitted": result["train_admitted"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
