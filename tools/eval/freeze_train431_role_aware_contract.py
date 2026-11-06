"""Create a role-aware contract derivative without changing the v1 contract."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / "reports/train431-learning-curve-v1/00-contract"
ROLE_DIR = ROOT / "reports/train431-question-roles-v1/01-train-validation-labels-v5"
VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
DEFAULT_OUT = ROOT / "reports/train431-learning-curve-v1/00-contract-v2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"immutable_output_exists:{output}")
    parent_contract = read_json(PARENT / "contract.json")
    parent_manifest = read_json(PARENT / "manifest.json")
    if parent_contract.get("gate") != "PASS_EXPERIMENT_CONTRACT":
        raise ValueError("parent_experiment_contract_not_passed")
    if parent_manifest.get("outputs", {}).get("contract.json") != sha(PARENT / "contract.json"):
        raise ValueError("parent_contract_manifest_hash_mismatch")
    role_manifest = read_json(ROLE_DIR / "manifest.json")
    roles_path = ROLE_DIR / "question-roles.jsonl"
    if role_manifest.get("schema") != "train431-question-roles-v1":
        raise ValueError("role_manifest_schema_invalid")
    if role_manifest.get("output_hashes", {}).get("question-roles.jsonl") != sha(roles_path):
        raise ValueError("role_file_manifest_hash_mismatch")
    if role_manifest.get("input_hashes", {}).get("canonical_validation") != sha(
            ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"):
        raise ValueError("role_source_validation_hash_mismatch")

    frozen_rows = read_jsonl(VALIDATION)
    validation_by_id = {str(row["id"]): row for row in frozen_rows}
    role_rows = [row for row in read_jsonl(roles_path) if row.get("split") == "validation"]
    role_by_id = {str(row.get("query_id")): row for row in role_rows}
    if len(frozen_rows) != 70 or len(validation_by_id) != 70 or len(role_rows) != 70 or len(role_by_id) != 70:
        raise ValueError("role_sidecar_denominator_invalid")
    for qid, role in role_by_id.items():
        query = validation_by_id.get(qid, {}).get("query")
        if query is None or role.get("query_sha256") != hashlib.sha256(query.encode("utf-8")).hexdigest():
            raise ValueError(f"role_sidecar_query_binding_invalid:{qid}")
        if role.get("review_status") != "INDEPENDENT_LABEL_REVIEW_PASS":
            raise ValueError(f"role_sidecar_review_not_pass:{qid}")
    if set(role_by_id) != set(validation_by_id):
        raise ValueError("role_sidecar_query_set_mismatch")

    contract = dict(parent_contract)
    contract["schema"] = "train431-experiment-contract-v2"
    contract["parent_contract_sha256"] = sha(PARENT / "contract.json")
    sidecar_text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in role_rows)
    sidecar_bytes = sidecar_text.encode("utf-8")
    contract["role_sidecar"] = {
        "path": "validation-roles.jsonl", "sha256": hashlib.sha256(sidecar_bytes).hexdigest(), "rows": 70,
        "source_manifest_sha256": sha(ROLE_DIR / "manifest.json"),
        "review_receipt_sha256": sha(ROLE_DIR / "independent-review-receipt.json"),
        "binding": "query_id plus sha256(query); exactly 70/70 frozen validation rows",
        "dimensions": ["topic", "risk", "difficulty", "style", "diagnostic_role"],
    }
    contract["metric_contract"] = dict(parent_contract["metric_contract"])
    contract["metric_contract"]["role_groups"] = (
        "Explicit independently reviewed role sidecar. Report topic, legal-risk, difficulty, style, and diagnostic slices. "
        "No label inference from query text."
    )
    contract["metric_contract"]["small_groups"] = (
        "n>=5 participates in the declared group nDCG@10 guard; n=1..4 is descriptive_only; "
        "n=0 is not_measured_in_revision_v1. These groups cannot support broad quality claims."
    )
    contract["selection_policy"] = dict(parent_contract["selection_policy"])
    contract["selection_policy"].update({
        "no_group_labels_behavior": "HOLD_ROLE_LABELS_REQUIRED",
        "minimum_group_n": 5,
        "group_ndcg_drop_max": 0.02,
        "group_dimensions": ["topic", "risk", "difficulty", "style", "diagnostic_role"],
        "group_below_minimum": "descriptive_only",
        "group_zero_count": "not_measured_in_revision_v1",
        "unknown_label_behavior": "exclude_from_group_guard_and_report",
    })

    output.mkdir(parents=True)
    (output / "validation-roles.jsonl").write_bytes(sidecar_bytes)
    (output / "contract.json").write_text(json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema": "train431-role-aware-contract-manifest-v1",
        "inputs": {
            "parent_contract": sha(PARENT / "contract.json"),
            "parent_contract_manifest": sha(PARENT / "manifest.json"),
            "question_roles": sha(roles_path),
            "role_manifest": sha(ROLE_DIR / "manifest.json"),
            "independent_role_review": sha(ROLE_DIR / "independent-review-receipt.json"),
            "frozen_validation": sha(VALIDATION),
        },
        "outputs": {"contract.json": sha(output / "contract.json"), "validation-roles.jsonl": sha(output / "validation-roles.jsonl")},
        "test_content_opened": False, "optimizer_steps": 0, "provider_calls": 0,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"gate": "PASS_ROLE_AWARE_CONTRACT_DERIVATIVE", "path": str(output),
            "validation_rows": 70, "test_content_opened": False, "optimizer_steps": 0}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    print(json.dumps(build(args.output.resolve()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
