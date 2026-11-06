"""Freeze the input hashes and predeclared gates for the TRAIN431 experiment."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/train432-ready-to-train-v1"
BUNDLE = REPORT / "14-colab-bundle-v2/bundle"
EVAL = REPORT / "13-frozen-context-evaluation-v2"
OUT = ROOT / "reports/train431-learning-curve-v1/00-contract"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_snapshot(snapshot: Path) -> dict[str, Any]:
    manifest = read_json(snapshot / "manifest.json")
    if manifest.get("schema") != "train432-readiness-snapshot-v1":
        raise ValueError("evaluation_snapshot_schema_invalid")
    expected = manifest.get("output_hashes")
    if not isinstance(expected, dict):
        raise ValueError("evaluation_snapshot_hash_map_missing")
    actual = {path.relative_to(snapshot).as_posix() for path in snapshot.rglob("*") if path.is_file() and path.name != "manifest.json"}
    if actual != set(expected):
        raise ValueError("evaluation_snapshot_file_set_mismatch")
    for name, digest in expected.items():
        if sha(snapshot / name) != digest:
            raise ValueError(f"evaluation_snapshot_hash_mismatch:{name}")
    return manifest


def build_contract() -> dict[str, Any]:
    status = read_json(REPORT / "15-final-acceptance-v1/STATUS.json")
    if status.get("gate") != "READY_TO_TRAIN" or status.get("completed_stages") != 7 or not all(x.get("passed") for x in status.get("stages", [])):
        raise ValueError("readiness_authority_not_ready")
    readiness_manifest = read_json(REPORT / "15-final-acceptance-v1/manifest.json")
    eval_manifest = verify_snapshot(EVAL)
    bundle_manifest = read_json(BUNDLE / "manifest.json")
    if bundle_manifest.get("schema") != "train431-ready-bundle-v1" or bundle_manifest.get("model_trained") is not False:
        raise ValueError("parent_bundle_schema_or_model_state_invalid")
    if bundle_manifest.get("test_labels_exported") is not False:
        raise ValueError("parent_bundle_contains_test_labels")
    files = bundle_manifest.get("sha256", {})
    for name, expected in files.items():
        if sha(BUNDLE / name) != expected:
            raise ValueError(f"parent_bundle_hash_mismatch:{name}")
    if any("test" in name.casefold() or "gold" in name.casefold() for name in files):
        raise ValueError("parent_bundle_test_file_name_detected")
    config = read_json(BUNDLE / "config.json")
    if (config.get("base_model_revision") != bundle_manifest.get("base_model_revision")
            or config.get("seed") != 20261105 or config.get("epochs") != 2
            or config.get("learning_rate") != 2e-5 or config.get("max_length") != 384
            or config.get("effective_batch_size") != 8):
        raise ValueError("training_config_deviates_from_plan")
    expected_queries = {"S150": 150, "S300": 300, "S431": 431}
    query_sets: dict[str, set[str]] = {}
    train_stats: dict[str, dict[str, int | str]] = {}
    for subset, expected_count in expected_queries.items():
        path = BUNDLE / subset / "train-pairs.jsonl"
        rows = read_jsonl(path)
        ids = {str(row.get("query_id", "")) for row in rows}
        if len(ids) != expected_count or "" in ids or any(row.get("split") != "train" for row in rows):
            raise ValueError(f"train_subset_integrity_failed:{subset}")
        if any(row.get("label") not in (0, 1, 0.0, 1.0) for row in rows):
            raise ValueError(f"train_label_invalid:{subset}")
        query_sets[subset] = ids
        train_stats[subset] = {"queries": len(ids), "pairs": len(rows), "sha256": sha(path)}
    if not query_sets["S150"] < query_sets["S300"] or not query_sets["S300"] < query_sets["S431"]:
        raise ValueError("training_subsets_not_strictly_nested")
    validation = read_jsonl(BUNDLE / "validation.jsonl")
    if len(validation) != 70 or any(row.get("split") != "validation" or len(row.get("candidates", [])) != 50 for row in validation):
        raise ValueError("validation_shape_invalid")
    if (bundle_manifest.get("validation_source_sha256") != sha(EVAL / "validation.jsonl")
            or sha(BUNDLE / "validation.jsonl") != files.get("validation.jsonl")):
        raise ValueError("validation_source_or_bundle_binding_invalid")
    return {
        "schema": "train431-experiment-contract-v1",
        "gate": "PASS_EXPERIMENT_CONTRACT",
        "readiness": {"gate": status["gate"], "status_sha256": sha(REPORT / "15-final-acceptance-v1/STATUS.json"),
                      "manifest_sha256": sha(REPORT / "15-final-acceptance-v1/manifest.json")},
        "evaluation": {"snapshot_manifest_sha256": sha(EVAL / "manifest.json"),
                       "validation_sha256": sha(EVAL / "validation.jsonl"), "validation_questions": len(validation),
                       "candidates_per_question": 50, "locked_test_policy": "not packaged or opened in training/selection"},
        "parent_bundle": {"manifest_sha256": sha(BUNDLE / "manifest.json"), "manifest_schema": bundle_manifest["schema"],
                          "sha256": files, "test_labels_exported": False},
        "training": {"base_model": config["base_model"], "base_model_revision": config["base_model_revision"],
                     "seed": config["seed"], "epochs": config["epochs"], "learning_rate": config["learning_rate"],
                     "max_length": config["max_length"], "effective_batch_size": config["effective_batch_size"],
                     "per_device_batch_size": 4, "gradient_accumulation_steps": 2, "subsets": train_stats},
        "metric_contract": {"mrr10": "reciprocal rank of first SUPPORTS_ALL passage within top 10; zero if absent",
                            "ndcg10": "graded gains SUPPORTS_ALL=2, SUPPORTS_PARTIAL=1, ZERO_FACT=0",
                            "all_fact_coverage10": "all required facts appear in union of fully_supported_fact_indices in top 10",
                            "fact_recall10_20": "fraction of required facts represented in union of supported_fact_indices in top K",
                            "document_mismatch10": "1 if candidate pool contains SUPPORTS_ALL but reranked top 10 does not",
                            "aggregation": "macro mean per question; also retain per-question results",
                            "topic_risk": "unavailable in frozen validation rows; selection MUST HOLD until authoritative group labels are supplied"},
        "selection_policy": {"bootstrap": "paired query bootstrap, 95%, 5000 resamples, seed 20261105",
                             "lower_ci_delta_ndcg10": -0.01, "point_ndcg10_not_below_baseline": True,
                             "all_fact_coverage_drop_max": 0.01, "topic_ndcg_drop_max": 0.02,
                             "document_mismatch_must_not_increase": True, "tie_margin_ndcg10": 0.005,
                             "tie_break": ["smaller subset", "earlier epoch"],
                             "no_group_labels_behavior": "HOLD_MISSING_TOPIC_RISK_LABELS"},
        "locked_test": {"bytes_opened": False, "labels_copied": False, "opens_allowed": 1,
                        "precondition": "immutable validation selection receipt exists"},
        "output_policy": "create-only; fail if target exists; never edit parent readiness, TRAIN, evaluation, or production files",
        "optimizer_steps_performed": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    contract = build_contract()
    target = args.output.resolve()
    if target.exists():
        raise FileExistsError(f"immutable_output_exists:{target}")
    target.mkdir(parents=True)
    (target / "contract.json").write_text(json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (target / "manifest.json").write_text(json.dumps({"schema": "train431-experiment-contract-manifest-v1",
        "inputs": {"readiness_status": contract["readiness"]["status_sha256"],
                   "readiness_manifest": contract["readiness"]["manifest_sha256"],
                   "evaluation_manifest": contract["evaluation"]["snapshot_manifest_sha256"],
                   "parent_bundle_manifest": contract["parent_bundle"]["manifest_sha256"]},
        "outputs": {"contract.json": sha(target / "contract.json")}}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"gate": contract["gate"], "path": str(target), "topic_risk_labels_available": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
