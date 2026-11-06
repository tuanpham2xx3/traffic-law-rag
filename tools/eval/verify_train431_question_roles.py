"""Read-only integrity/coverage gate for TRAIN431 process-role metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "reports/train431-question-roles-v1/01-train-validation-labels-v5"
TAXONOMY = ROOT / "reports/train431-question-roles-v1/00-taxonomy/taxonomy-v1.json"
FROZEN = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2"

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", type=Path, default=DEFAULT)
    args = parser.parse_args()
    artifact = args.artifact.resolve()
    manifest = read_json(artifact / "manifest.json")
    if manifest.get("schema") != "train431-question-roles-v1":
        raise ValueError("role_manifest_schema_invalid")
    for name, expected in manifest["output_hashes"].items():
        if sha(artifact / name) != expected:
            raise ValueError(f"role_output_hash_mismatch:{name}")
    for name, expected in manifest["input_hashes"].items():
        path = ROOT / name if name.startswith(("reports/", "docs/")) else None
        # Input keys are logical labels; map to the fixed files used by builder.
        mapping = {
            "train_pairs": ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/S431/train-pairs.jsonl",
            "validation_pool": ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/validation.jsonl",
            "validation_question_review_source": ROOT / "reports/train432-pretrain-v3/05-validation-reviewed-v2/questions.jsonl",
            "validation_replacement_question_source": ROOT / "reports/train432-ready-to-train-v1/03-replacement-questions-v3/questions.jsonl",
            "exposed_regression_receipt": ROOT / "reports/train432-ready-to-train-v1/02-allocation-v2/regression-only-rows.jsonl",
            "canonical_validation": FROZEN / "validation.jsonl",
            "canonical_pools": FROZEN / "pools.jsonl",
            "canonical_judgments": FROZEN / "judgments.jsonl",
            "taxonomy_receipt": ROOT / "reports/train431-question-roles-v1/00-taxonomy/receipt.json",
            "frozen_evaluation_manifest": FROZEN / "manifest.json",
        }
        if name not in mapping or sha(mapping[name]) != expected:
            raise ValueError(f"role_input_hash_mismatch:{name}")
    taxonomy = read_json(TAXONOMY)
    receipt = read_json(artifact / "independent-review-receipt.json")
    sealed = read_json(artifact / "sealed-test-role-receipt.json")
    coverage = read_json(artifact / "coverage-matrix.json")
    rows = read_jsonl(artifact / "question-roles.jsonl")
    train = [r for r in rows if r.get("split") == "train"]
    validation = [r for r in rows if r.get("split") == "validation"]
    regression = [r for r in rows if r.get("split") == "regression"]
    if len(train) != 431 or len(validation) != 70 or len(regression) != 14 or len(rows) != 515:
        raise ValueError("role_row_counts_invalid")
    expected_role = {"train": "train_optimization", "validation": "validation_selection", "regression": "exposed_regression"}
    if any(r.get("process_role") != expected_role[r["split"]] for r in rows):
        raise ValueError("process_role_split_mismatch")
    ids = [r.get("query_id") for r in rows]
    if len(set(ids)) != len(ids) or set(r["query_id"] for r in train) & set(r["query_id"] for r in validation):
        raise ValueError("duplicate_or_cross_split_query_id")
    topics = set(taxonomy["topics"])
    risks = set(taxonomy["legal_risk"])
    difficulties = set(taxonomy["difficulty"])
    diagnostics = set(taxonomy["diagnostic_roles"])
    styles = set(taxonomy["style"])
    for row in validation:
        if row.get("topic") not in topics or row.get("legal_risk") not in risks or row.get("difficulty") not in difficulties or row.get("style") not in styles:
            raise ValueError(f"validation_enum_invalid:{row.get('query_id')}")
        if not row.get("diagnostic_roles") or not set(row["diagnostic_roles"]).issubset(diagnostics):
            raise ValueError(f"validation_diagnostic_role_invalid:{row.get('query_id')}")
        if (row["required_fact_count"] > 1) != ("multi_fact_completeness" in row["diagnostic_roles"]):
            raise ValueError(f"multi_fact_role_not_aligned_to_required_facts:{row.get('query_id')}")
        if row["style"] in {"scenario", "resolved_followup", "colloquial"} and "natural_language_robustness" not in row["diagnostic_roles"]:
            raise ValueError(f"natural_language_role_missing_for_style:{row.get('query_id')}")
        if row.get("review_status") != "INDEPENDENT_LABEL_REVIEW_PASS" or row.get("reviewer") != receipt.get("reviewer"):
            raise ValueError(f"validation_review_receipt_missing:{row.get('query_id')}")
    if receipt.get("independent_review_rows") != 70 or receipt.get("unresolved_topic_risk_labels") != 0:
        raise ValueError("independent_review_receipt_incomplete")
    if receipt.get("all_required_facts_covered_by_pool_union") is not True:
        raise ValueError("validation_pool_fact_union_not_certified")
    if any(r.get("source_record_immutable") is not True or r.get("original_split") not in {"validation", "test"} for r in regression):
        raise ValueError("exposed_regression_role_receipt_invalid")
    if sealed.get("question_count") != 100 or sealed.get("test_content_read") is not False or sealed.get("test_ids_or_labels_exported") is not False or sealed.get("opened") is not False:
        raise ValueError("sealed_test_role_receipt_invalid")
    eval_manifest = read_json(FROZEN / "manifest.json")
    if sealed.get("locked_test_content_sha256_from_manifest") != eval_manifest["output_hashes"].get("locked-test.jsonl"):
        raise ValueError("sealed_test_hash_receipt_mismatch")
    if manifest.get("test_content_opened") is not False or manifest.get("optimizer_steps") != 0 or manifest.get("provider_calls") != 0:
        raise ValueError("prohibited_side_effect_receipt_invalid")
    zero_topics = [topic for topic, count in coverage["topic"].items() if count == 0 and topic != "unknown"]
    thin_topics = [topic for topic, count in coverage["topic"].items() if 0 < count < 5]
    zero_risks = [risk for risk, count in coverage["risk"].items() if count == 0 and risk != "unknown"]
    zero_diagnostics = [tag for tag, count in coverage["diagnostic_roles"].items() if count == 0]
    gap_ids = receipt.get("no_single_chunk_supports_all_rows", [])
    multi_passage_rows = [r for r in validation if r.get("single_chunk_support_status") == "NO_SINGLE_CHUNK_SUPPORTS_ALL"]
    if len(gap_ids) != 6 or len(multi_passage_rows) != 6 or any(r["required_fact_count"] != 2 for r in multi_passage_rows):
        raise ValueError("multi_passage_diagnostic_receipt_invalid")
    gate = "HOLD_STRATIFICATION_GAP" if zero_topics or thin_topics or zero_risks or zero_diagnostics else "PASS_VALIDATION_STRATIFICATION"
    result = {
        "gate": gate,
        "integrity": "PASS_ROLE_ASSIGNMENT_AND_TEST_SEAL",
        "train_questions": len(train), "train_pairs": coverage["train_pairs"],
        "validation_questions": len(validation), "validation_reviewed": receipt["independent_review_rows"],
        "exposed_regression_questions": len(regression),
        "locked_test": {"question_count": sealed["question_count"], "content_read": False, "opened": False},
        "multi_passage_completeness_cases": len(gap_ids),
        "topic_zero": zero_topics, "topic_thin_lt5": thin_topics,
        "risk_zero": zero_risks, "diagnostic_role_zero": zero_diagnostics,
        "optimizer_steps": 0, "provider_calls": 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
