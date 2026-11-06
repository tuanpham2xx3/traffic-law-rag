"""Read-only verification for TRAIN431 learning-curve artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_bundle(bundle: Path) -> dict[str, Any]:
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") not in {"train431-learning-curve-bundle-v1", "train431-learning-curve-bundle-v2"} or manifest.get("test_labels_exported") is not False:
        raise ValueError("bundle_manifest_or_test_policy_invalid")
    for name, digest in manifest.get("sha256", {}).items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or not path.is_file() or sha(path) != digest:
            raise ValueError(f"bundle_hash_mismatch:{name}")
    actual = {p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file() and p.name != "manifest.json"}
    if actual != set(manifest.get("sha256", {})):
        raise ValueError("bundle_file_set_mismatch")
    if manifest.get("schema") == "train431-learning-curve-bundle-v2":
        roles = [json.loads(line) for line in (bundle / "validation-roles.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        validation = [json.loads(line) for line in (bundle / "validation.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        role_map = {str(row.get("query_id")): row for row in roles}
        validation_map = {str(row.get("query_id")): row for row in validation}
        if len(roles) != 70 or len(role_map) != 70 or set(role_map) != set(validation_map):
            raise ValueError("validation_role_denominator_or_ids_invalid")
        import hashlib
        for qid, role in role_map.items():
            query = str(validation_map[qid].get("query", ""))
            if role.get("split") != "validation" or role.get("process_role") != "validation_selection":
                raise ValueError(f"validation_role_split_invalid:{qid}")
            if role.get("query_sha256") != hashlib.sha256(query.encode("utf-8")).hexdigest():
                raise ValueError(f"validation_role_query_binding_invalid:{qid}")
            if role.get("review_status") != "INDEPENDENT_LABEL_REVIEW_PASS":
                raise ValueError(f"validation_role_review_invalid:{qid}")
        contract = json.loads((bundle / "contract.json").read_text(encoding="utf-8"))
        if contract.get("role_sidecar", {}).get("sha256") != sha(bundle / "validation-roles.jsonl"):
            raise ValueError("contract_role_sidecar_hash_mismatch")
    return manifest


def verify_cpu_fixture(bundle: Path, fixture: Path) -> dict[str, Any]:
    manifest = verify_bundle(bundle)
    result = json.loads(fixture.read_text(encoding="utf-8"))
    if result.get("schema") != "train431-learning-curve-cpu-fixture-v1" or result.get("gate") != "PASS_CPU_FIXTURE":
        raise ValueError("cpu_fixture_schema_or_gate_invalid")
    if result.get("bundle_manifest_sha256") != sha(bundle / "manifest.json") or result.get("optimizer_steps") != 0:
        raise ValueError("cpu_fixture_binding_or_optimizer_invariant_failed")
    if result.get("bundle_test_labels_exported") is not False or manifest.get("test_labels_exported") is not False:
        raise ValueError("test_label_exclusion_failed")
    if result.get("query_count") != 70 or result.get("candidate_count") != 3500:
        raise ValueError("cpu_fixture_denominator_invalid")
    if manifest.get("schema") == "train431-learning-curve-bundle-v2":
        if result.get("topic_risk_groups_available") is not True or result.get("role_sidecar_sha256") != sha(bundle / "validation-roles.jsonl"):
            raise ValueError("cpu_fixture_role_sidecar_not_bound")
        if result.get("role_group_counts", {}).get("risk") != {"R2": 32, "R3": 38}:
            raise ValueError("cpu_fixture_risk_group_counts_invalid")
    if manifest.get("schema") == "train431-learning-curve-bundle-v2":
        return {"gate": "PASS_ROLE_AWARE_SELECTION_CONTRACT", "cpu_fixture": "PASS_CPU_FIXTURE_VERIFICATION",
                "role_rows": 70, "optimizer_steps": 0, "test_labels_exported": False,
                "minimum_group_n": 5, "selection_implementation": "full-validation-macro-plus-reviewed-groups"}
    return {"gate": "PASS_CPU_FIXTURE_VERIFICATION", "optimizer_steps": 0, "test_labels_exported": False}


def verify_training_runs(bundle: Path, runs_dir: Path) -> dict[str, Any]:
    manifest = verify_bundle(bundle)
    runs_path = runs_dir / "runs.json"
    result = json.loads(runs_path.read_text(encoding="utf-8"))
    if result.get("schema") != "train431-learning-curve-runs-v1" or result.get("gate") != "TRAINING_COMPLETE_VALIDATION_ONLY":
        raise ValueError("runs_receipt_invalid")
    if result.get("bundle_manifest_sha256") != sha(bundle / "manifest.json") or result.get("locked_test_read") is not False:
        raise ValueError("run_bundle_binding_or_test_lock_failed")
    if manifest.get("schema") == "train431-learning-curve-bundle-v2" and result.get("validation_roles_sha256") != sha(bundle / "validation-roles.jsonl"):
        raise ValueError("run_role_sidecar_binding_failed")
    baseline = result.get("baseline", {})
    baseline_summary = json.loads((runs_dir / "baseline/summary.json").read_text(encoding="utf-8"))
    if baseline != baseline_summary or baseline.get("base_model_sha256") != manifest["sha256"]["base-model/model.safetensors"]:
        raise ValueError("baseline_receipt_mismatch")
    expected_scores = {(str(row["query_id"]), str(candidate["chunk_id"]))
                       for row in (json.loads(line) for line in (bundle / "validation.jsonl").read_text(encoding="utf-8").splitlines())
                       for candidate in row["candidates"]}
    expected = {f"{subset}-epoch{epoch}" for subset in ("S150", "S300", "S431") for epoch in (1, 2)}
    if {row.get("run_id") for row in result.get("runs", [])} != expected:
        raise ValueError("six_run_matrix_incomplete")
    for row in result["runs"]:
        run_dir = runs_dir / row["run_id"]
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
        if summary != row:
            raise ValueError(f"summary_receipt_mismatch:{row['run_id']}")
        if row.get("locked_test_read") is not False or row.get("validation_sha256") != manifest["sha256"]["validation.jsonl"]:
            raise ValueError(f"run_test_or_validation_binding_failed:{row['run_id']}")
        for name, digest in row.get("checkpoint_files", {}).items():
            path = (run_dir / name).resolve()
            if not path.is_relative_to(run_dir.resolve()) or not path.is_file() or sha(path) != digest:
                raise ValueError(f"checkpoint_hash_mismatch:{row['run_id']}:{name}")
        score_path = run_dir / "validation-scores.jsonl"
        if not score_path.is_file():
            raise ValueError(f"validation_scores_missing:{row['run_id']}")
        score_rows = [json.loads(line) for line in score_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        observed_scores = {(str(item.get("query_id")), str(item.get("chunk_id"))) for item in score_rows}
        if len(score_rows) != 3500 or observed_scores != expected_scores or any(not isinstance(item.get("score"), (int, float)) for item in score_rows):
            raise ValueError(f"validation_score_coverage_invalid:{row['run_id']}")
    return {"gate": "PASS_SIX_RUNS_VALIDATION_ONLY", "runs": 6, "locked_test_read": False,
            "model_promoted": False, "selection_status": "NOT_RUN; role-aware selection is available" if manifest.get("schema") == "train431-learning-curve-bundle-v2" else "NOT_RUN; role labels are absent from this bundle"}


def verify_selection(bundle: Path, runs_dir: Path, selection_path: Path) -> dict[str, Any]:
    manifest = verify_bundle(bundle)
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    if selection.get("schema") not in {"train431-validation-selection-v1", "train431-validation-selection-v2"} or selection.get("runs_sha256") != sha(runs_dir / "runs.json"):
        raise ValueError("selection_receipt_binding_invalid")
    if selection.get("locked_test_read") is not False or selection.get("model_promoted") is not False:
        raise ValueError("selection_test_or_promotion_policy_failed")
    if selection.get("decision") == "HOLD_MISSING_TOPIC_RISK_LABELS" and selection.get("test_open_authorized") is not False:
        raise ValueError("selection_hold_must_keep_test_locked")
    if manifest.get("test_labels_exported") is not False:
        raise ValueError("test_exclusion_failed")
    if manifest.get("schema") == "train431-learning-curve-bundle-v2":
        if selection.get("schema") != "train431-validation-selection-v2" or selection.get("validation_roles_sha256") != sha(bundle / "validation-roles.jsonl"):
            raise ValueError("role_aware_selection_binding_failed")
        if selection.get("decision") == "HOLD_MISSING_TOPIC_RISK_LABELS":
            raise ValueError("role_aware_selection_unexpected_legacy_hold")
    return {"gate": "PASS_VALIDATION_SELECTION_RECEIPT", "decision": selection.get("decision"),
            "test_open_authorized": selection.get("test_open_authorized"), "locked_test_read": False}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--cpu-fixture", type=Path)
    group.add_argument("--training-runs", type=Path)
    group.add_argument("--selection", type=Path)
    parser.add_argument("--runs-dir", type=Path)
    args = parser.parse_args()
    if args.cpu_fixture:
        result = verify_cpu_fixture(args.bundle.resolve(), args.cpu_fixture.resolve())
    elif args.training_runs:
        result = verify_training_runs(args.bundle.resolve(), args.training_runs.resolve())
    else:
        if args.runs_dir is None:
            parser.error("--runs-dir is required for --selection")
        result = verify_selection(args.bundle.resolve(), args.runs_dir.resolve(), args.selection.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
