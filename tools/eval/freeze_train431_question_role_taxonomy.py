"""Freeze enums and process-role separation for TRAIN431 question metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "reports/train432-ready-to-train-v1"
OUT = ROOT / "reports/train431-question-roles-v1/00-taxonomy"

TAXONOMY: dict[str, Any] = {
    "schema": "train431-question-role-taxonomy-v1",
    "process_roles": {
        "train_optimization": "TRAIN-only rows used to update reranker weights.",
        "validation_selection": "Validation-only rows used to compare baseline and six checkpoints.",
        "locked_test_acceptance": "Test-only role; content remains unopened until one final-test run.",
        "exposed_regression": "Previously exposed rows used only to detect regressions.",
        "engineering_fixture": "Synthetic rows used only to test code and invariants.",
        "production_monitoring": "Post-release observations for a future, separate data revision.",
    },
    "topics": [
        "registration_plates", "inspection_technical", "fees_finance", "road_infrastructure",
        "transport_business", "sanctions_violations", "licensing_points_training",
        "traffic_rules_safety", "amendment_validity", "unknown",
    ],
    "diagnostic_roles": [
        "atomic_fact_ranking", "hard_negative_disambiguation", "multi_fact_completeness",
        "numeric_or_threshold", "condition_exception_polarity", "actor_vehicle_scope",
        "table_row_interpretation", "cross_reference_relation", "amendment_temporal",
        "natural_language_robustness", "source_identity",
    ],
    "difficulty": ["D1", "D2", "D3", "D4", "unknown"],
    "legal_risk": ["R1", "R2", "R3", "R4", "unknown"],
    "style": ["direct", "scenario", "resolved_followup", "colloquial", "multi_claim", "unknown"],
    "risk_definitions": {
        "R1": "Definitions or routine process with low impact and few numeric/exception details.",
        "R2": "Obligations, actors, eligibility, or process where a wrong answer may misdirect action.",
        "R3": "Penalty, fee, duration, threshold, exception, or material right/obligation.",
        "R4": "Validity, amendment, repeal, transition, or current-law interpretation; source-relative scope only.",
    },
    "difficulty_definitions": {
        "D1": "One direct fact with a plain query and clear evidence.",
        "D2": "Single fact with a numeric, actor, condition, or close-distraction distinction.",
        "D3": "Multiple facts, scenario/follow-up, or combined conditions/exceptions.",
        "D4": "Temporal/amendment relation or difficult source/version disambiguation.",
    },
    "invariants": [
        "Each question has exactly one process_role, determined only by the frozen split.",
        "topic, diagnostic_roles, difficulty, and legal_risk are separate axes and do not alter split or training labels.",
        "Unknown/ambiguous labels remain unknown and block a hard-gate claim; do not force category quotas.",
        "Locked-test content and labels are not read or exported before validation selection is frozen.",
        "Labels do not authorize current-law claims; global legal-effect closure is uncertified.",
    ],
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    target = args.output.resolve()
    if target.exists():
        raise FileExistsError(f"immutable_output_exists:{target}")
    readiness = REPORT / "15-final-acceptance-v1/STATUS.json"
    eval_manifest = REPORT / "13-frozen-context-evaluation-v2/manifest.json"
    parent_bundle = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/manifest.json"
    manifest_doc = json.loads(eval_manifest.read_text(encoding="utf-8"))
    test_hash = manifest_doc["output_hashes"].get("locked-test.jsonl")
    if not test_hash:
        raise ValueError("locked_test_hash_missing_from_frozen_manifest")
    status = json.loads(readiness.read_text(encoding="utf-8"))
    if status.get("gate") != "READY_TO_TRAIN" or status.get("completed_stages") != 7:
        raise ValueError("readiness_receipt_not_ready")
    target.mkdir(parents=True)
    taxonomy_path = target / "taxonomy-v1.json"
    taxonomy_path.write_text(json.dumps(TAXONOMY, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    receipt = {
        "schema": "train431-question-role-taxonomy-receipt-v1",
        "gate": "PASS_ROLE_TAXONOMY",
        "taxonomy_sha256": sha(taxonomy_path),
        "inputs": {
            "readiness_status_sha256": sha(readiness),
            "evaluation_manifest_sha256": sha(eval_manifest),
            "parent_bundle_manifest_sha256": sha(parent_bundle),
        },
        "split_roles": {"train_optimization": 431, "validation_selection": 70, "locked_test_acceptance": 100,
                        "test_content_read": False, "test_content_sha256_from_manifest": test_hash},
        "optimizer_steps": 0,
        "provider_calls": 0,
    }
    receipt_path = target / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    output_hashes = {p.name: sha(p) for p in (taxonomy_path, receipt_path)}
    manifest = {"schema": "train431-question-role-taxonomy-manifest-v1",
                "input_hashes": {"readiness_status": sha(readiness), "evaluation_manifest": sha(eval_manifest), "parent_bundle_manifest": sha(parent_bundle)},
                "output_hashes": output_hashes}
    (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"gate": receipt["gate"], "output": str(target), "locked_test_content_read": False,
                      "roles": receipt["split_roles"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
