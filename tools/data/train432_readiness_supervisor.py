"""Fail-closed supervisor for the TRAIN432 READY_TO_TRAIN plan.

The command is read-only. It inspects immutable/current receipts, reports the
first incomplete stage, and names the exact artifact contract required next.
It never authors questions, changes flags, calls a provider, or trains a model.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT
from tools.data.verify_train432_source_relative_closure import verify as verify_source_relative_closure
from tools.data.verify_train432_replacement_allocation import verify as verify_replacement_allocation
from tools.data.verify_train432_replacement_questions_v2 import verify as verify_replacement_questions
from tools.data.train432_readiness_artifacts import verify_snapshot
from tools.data.verify_train432_readiness_baseline import verify as verify_baseline
from tools.data.finalize_train432_replacement_questions import verify_reviewed_handoff
from tools.data.verify_train432_replacement_pools import verify as verify_pool_receipts
from tools.data.finalize_train432_replacement_pools import verify_accepted_pools
from tools.data.freeze_train432_context_evaluation import verify as verify_frozen_evaluation
from tools.data.verify_train432_colab_bundle import verify as verify_colab_bundle

BASE = ROOT / "reports/train432-pretrain-v3"
FLOW = ROOT / "reports/train432-ready-to-train-v1"
PLAN = ROOT / "docs/superpowers/plans/2026-11-05-train432-ready-to-train.md"


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def stage(name: str, passed: bool, evidence: list[str], blockers: list[str], next_action: str) -> dict[str, Any]:
    return {
        "stage": name,
        "passed": passed,
        "evidence": evidence,
        "blockers": blockers,
        "next_action": next_action,
    }


def inspect() -> dict[str, Any]:
    train = read_json(BASE / "06-safe-training-data-v3/summary.json")
    nested = read_json(BASE / "06-nested-safe-train431-v4/nested-summary.json")
    pool = read_json(BASE / "05-independent-eval-pools-v2/summary.json")
    review = read_json(BASE / "06-independent-pool-reviews/verified-summary-848f5497ad43008d.json")
    capacity = read_json(BASE / "08-evaluation-capacity-feasibility-v4/feasibility.json")
    locator = read_json(BASE / "10-registered-effect-scope-review-v2/manifest.json")

    stages: list[dict[str, Any]] = []
    baseline_errors: list[str] = verify_baseline()
    expected_train = {"questions": 431, "pairs": 1349, "positive_pairs": 431, "negative_pairs": 918}
    for key, value in expected_train.items():
        if train.get(key) != value:
            baseline_errors.append(f"train_{key}:{train.get(key)}!={value}")
    if train.get("gate") != "PASS_FINAL_TRAIN431_SOURCE_RELATIVE_DERIVATIVE_INTEGRITY":
        baseline_errors.append("train_integrity_gate_not_pass")
    for subset, questions in (("S150", 150), ("S300", 300), ("S431", 431)):
        if nested.get(subset, {}).get("questions") != questions:
            baseline_errors.append(f"nested_{subset}_count")
    if pool.get("queries") != 170 or pool.get("candidate_pairs") != 8500 or pool.get("pool_min") != 50:
        baseline_errors.append("evaluation_pool_shape")
    if review.get("reviewed_pairs") != 8500 or review.get("expected_pairs") != 8500:
        baseline_errors.append("evaluation_pool_review_coverage")
    if review.get("counts", {}).get("UNCERTAIN", 0) != 0:
        baseline_errors.append("evaluation_pool_uncertain_labels")
    union = capacity.get("exposure_union", {})
    if (union.get("count"), union.get("validation_count"), union.get("test_count")) != (14, 8, 6):
        baseline_errors.append("exposure_union_not_14_8_6")
    s0_pass = not baseline_errors
    stages.append(stage(
        "S0_BASELINE_INTEGRITY",
        s0_pass,
        ["TRAIN431=431 questions/1349 pairs", "nested=S150/S300/S431", "evaluation=170x50", "reviewed judgments=8500", "exposure union=14 (8 validation, 6 test)"] if s0_pass else [],
        baseline_errors,
        "Repair or repin the failing immutable derivative; do not proceed to source closure." if baseline_errors else "Close source/effect/alias obligations for at least 14 independent replacement scopes.",
    ))

    closure_path = FLOW / "01-source-effect-closure/STATUS.json"
    closure = read_json(closure_path)
    closure_receipt = verify_source_relative_closure()
    closure_pass = (
        closure.get("gate") == "PASS_SOURCE_EFFECT_ALIAS_CLOSURE"
        and closure.get("approved_replacement_scopes", 0) >= 14
        and closure.get("approved_validation_scopes", 0) >= 8
        and closure.get("approved_test_scopes", 0) >= 6
        and closure.get("unresolved_selected_scopes", 1) == 0
        and closure_receipt.get("gate") == "PASS_SOURCE_RELATIVE_SCOPE_CLOSURE_RECEIPT"
        and closure_receipt.get("errors") == []
    )
    closure_blockers: list[str] = []
    if not closure_path.is_file():
        closure_blockers.append("source_effect_closure_status_missing")
    elif not closure_pass:
        closure_blockers.append("source_effect_alias_closure_not_pass")
    if locator.get("source_effect_closure_complete") is not False:
        closure_blockers.append("bounded_locator_receipt_contract_changed")
    stages.append(stage(
        "S1_SOURCE_EFFECT_ALIAS_CLOSURE",
        s0_pass and closure_pass,
        [
            f"source-relative scopes={closure_receipt.get('approved_replacement_scopes')} (8 validation/6 test)",
            "official PDF identity pinned; selected-article effects and all-TRAIN shortlist adjudicated",
            "global current-law/effect closure remains explicitly uncertified",
        ] if closure_pass else ["source/effect/alias closure receipt failed or is incomplete"],
        closure_blockers,
        "Select candidate scopes; pin source/effect/alias/component receipts. If fewer than 14 survive, expand from the 121 no-shortlist reserve scopes and rerun closure.",
    ))

    allocation_path = FLOW / "02-allocation-v2/STATUS.json"
    allocation = read_json(allocation_path)
    allocation_receipt = verify_replacement_allocation()
    allocation_pass = (
        closure_pass
        and allocation.get("gate") == "PASS_FROZEN_REPLACEMENT_ALLOCATION"
        and allocation.get("validation_replacements") == 8
        and allocation.get("test_replacements") == 6
        and allocation.get("component_conflicts", 1) == 0
        and allocation.get("split_frozen") is True
        and allocation_receipt.get("gate") == "PASS_FROZEN_REPLACEMENT_ALLOCATION"
        and allocation_receipt.get("errors") == []
    )
    stages.append(stage(
        "S2_ALLOCATION_AND_SPLIT_FREEZE",
        allocation_pass,
        ["8 validation + 6 test replacement slots frozen", "14 exposed source rows kept regression-only", "immutable allocation verifier PASS"] if allocation_pass else [],
        [] if allocation_pass else ["replacement_allocation_not_frozen", *allocation_receipt.get("errors", [])],
        "Allocate exactly 8 validation and 6 test scopes from S1-approved independent components; move the 14 exposed rows to regression-only.",
    ))

    questions_path = FLOW / "03-reviewed-replacements-v1/STATUS.json"
    questions = read_json(questions_path)
    question_receipt = verify_replacement_questions()
    questions_pass = (
        allocation_pass
        and questions.get("gate") == "PASS_REPLACEMENT_QUESTION_REVIEW"
        and questions.get("questions") == 14
        and questions.get("independent_pass") == 14
        and questions.get("holds", 1) == 0
        and question_receipt.get("gate") == "PASS_INDEPENDENT_REPLACEMENT_QUESTION_REVIEW"
        and question_receipt.get("errors") == []
        and verify_reviewed_handoff() == []
    )
    stages.append(stage(
        "S3_AUTHOR_AND_REVIEW_14_REPLACEMENTS",
        questions_pass,
        ["14/14 independently reviewed questions", "exact source/page binding verified"] if questions_pass else (["14/14 drafts source-bound", "independent review is not recorded"] if question_receipt.get("gate") == "PASS_DRAFT_SOURCE_BINDING_ONLY" else []),
        [] if questions_pass else ["replacement_questions_not_reviewed", *question_receipt.get("errors", [])],
        "Obtain a separate reviewer decision for every one of the 14 source-bound drafts; self-review cannot certify this gate.",
    ))

    pools_path = FLOW / "04-reviewed-replacement-pools-v1/STATUS.json"
    pools = read_json(pools_path)
    pool_receipt = verify_pool_receipts() if pools_path.is_file() else {}
    pools_pass = (
        questions_pass
        and pools.get("gate") == "PASS_REPLACEMENT_POOL_REVIEW"
        and pools.get("queries") == 14
        and pools.get("reviewed_pairs", 0) >= 700
        and pools.get("uncertain", 1) == 0
        and pools.get("all_required_facts_retrieved") is True
        and pool_receipt.get("gate") == "PASS_REPLACEMENT_POOL_REVIEW"
        and pool_receipt.get("errors") == []
        and verify_accepted_pools() == []
    )
    stages.append(stage(
        "S4_BUILD_AND_REVIEW_REPLACEMENT_POOLS",
        pools_pass,
        ["14 pools, >=50 candidates each, all labels reviewed"] if pools_pass else [],
        [] if pools_pass else ["replacement_candidate_pools_not_pass"],
        "Build production-retrieved 50-candidate pools for the 14 rows; review at least 700 labels. Record retrieval misses instead of injecting positives.",
    ))

    frozen_path = FLOW / "13-frozen-context-evaluation-v2/STATUS.json"
    frozen = read_json(frozen_path)
    frozen_receipt = verify_frozen_evaluation() if frozen_path.is_file() else {}
    frozen_pass = (
        pools_pass
        and frozen.get("gate") == "PASS_FROZEN_ISOLATED_EVALUATION"
        and frozen.get("validation_questions") == 70
        and frozen.get("test_questions") == 100
        and frozen.get("exposed_rows", 1) == 0
        and frozen.get("uncertain_rows", 1) == 0
        and frozen.get("split_frozen") is True
        and frozen.get("test_metrics_locked") is True
        and frozen_receipt.get("gate") == "PASS_FROZEN_ISOLATED_EVALUATION"
        and frozen_receipt.get("errors") == []
    )
    stages.append(stage(
        "S5_REFREEZE_VALIDATION70_TEST100",
        frozen_pass,
        ["validation=70, test=100, exposure=0, test locked"] if frozen_pass else [],
        [] if frozen_pass else ["isolated_evaluation_not_frozen", *frozen_receipt.get("errors", [])],
        "Finish exact-visible-text review of8500 generic-context candidates; verify16prior evidence misses resolved, refreeze170 unchanged questions and keep test metrics locked.",
    ))

    bundle = verify_colab_bundle()
    bundle_pass = (
        frozen_pass
        and bundle.get("gate") == "PASS_REPRODUCIBLE_COLAB_BUNDLE"
        and bundle.get("subsets") == ["S150", "S300", "S431"]
        and bundle.get("validation_questions") == 70
        and bundle.get("test_labels_exported") is False
        and bundle.get("fresh_runtime_dry_run") == "PASS"
    )
    stages.append(stage(
        "S6_REPRODUCIBLE_COLAB_BUNDLE",
        bundle_pass,
        ["S150/S300/S431 + validation70; test labels excluded; dry run PASS"] if bundle_pass else [],
        [] if bundle_pass else ["reproducible_colab_bundle_not_pass"],
        "Export hash-pinned data/model/tokenizer/config/notebook and run a fresh-runtime one-batch dry run; never export test labels to training.",
    ))

    first_incomplete = next((s for s in stages if not s["passed"]), None)
    ready = first_incomplete is None
    gate = "READY_TO_TRAIN" if ready else (
        "HOLD_BASELINE_INTEGRITY" if not s0_pass else
        "STOP_SOURCE_EFFECT_CLOSURE" if not closure_pass else
        "STOP_REPLACEMENT_ALLOCATION" if not allocation_pass else
        "STOP_REPLACEMENT_AUTHORING" if not questions_pass else
        "STOP_REPLACEMENT_POOL_REVIEW" if not pools_pass else
        "STOP_EVALUATION_REFREEZE" if not frozen_pass else
        "STOP_REPRODUCIBLE_BUNDLE"
    )
    return {
        "schema": "train432-readiness-supervisor-v1",
        "plan": str(PLAN.relative_to(ROOT)).replace("\\", "/"),
        "gate": gate,
        "model_training_authorized": ready,
        "provider_calls": 0,
        "mutations": 0,
        "completed_stages": sum(1 for s in stages if s["passed"]),
        "total_stages": len(stages),
        "current_stage": first_incomplete["stage"] if first_incomplete else "DONE",
        "next_action": first_incomplete["next_action"] if first_incomplete else "Run the controlled S150/S300/S431 learning-curve experiment; select checkpoint on validation only.",
        "stages": stages,
    }


def format_text(result: dict[str, Any]) -> str:
    lines = [
        f"Gate: {result['gate']}",
        f"Progress: {result['completed_stages']}/{result['total_stages']} stages",
        f"Current: {result['current_stage']}",
        f"Training authorized: {str(result['model_training_authorized']).lower()}",
        f"Next: {result['next_action']}",
        "",
    ]
    for item in result["stages"]:
        marker = "PASS" if item["passed"] else "STOP"
        lines.append(f"[{marker}] {item['stage']}")
        if item["blockers"]:
            lines.append("  blockers: " + ", ".join(item["blockers"]))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the complete machine-readable status")
    args = parser.parse_args()
    result = inspect()
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else format_text(result))
    raise SystemExit(0 if result["gate"] == "READY_TO_TRAIN" else 2)


if __name__ == "__main__":
    main()
