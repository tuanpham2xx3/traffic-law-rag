"""Fail-closed preflight before authoring a new all-33 coverage question wave.

This command is read-only. It never creates questions or changes allocation.
It prevents an authoring agent from treating a requested batch size as quota.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REPORTS = ROOT / "reports" / "all33-coverage-v2-r5"
DEFAULT_LEGACY_LEDGER = ROOT / "reports" / "train33-eligibility-ledger-v4" / "summary.json"

REQUIRED_ARTIFACTS = (
    "02-answer-units/answer-units.jsonl",
    "02-answer-units/unit-dispositions.jsonl",
    "02-answer-units/summary.json",
    "02-answer-units/manifest.json",
    "03-components/components.jsonl",
    "03-components/unit-membership.jsonl",
    "03-components/unresolved-relations.jsonl",
    "03-components/summary.json",
    "03-components/manifest.json",
    "04-split/component-split.jsonl",
    "04-split/split-audit.json",
    "04-split/manifest.json",
    "05-allocation/question-slots.jsonl",
    "05-allocation/coverage-targets.json",
    "05-allocation/manifest.json",
)


class PreflightError(ValueError):
    pass


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PreflightError(f"invalid_json:{path}:{exc}") from exc


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, json.JSONDecodeError) as exc:
        raise PreflightError(f"invalid_jsonl:{path}:{exc}") from exc


def _verify_stage_manifest(stage: Path) -> list[str]:
    """Recompute hashes; a producer PASS flag cannot replace evidence."""
    manifest = _read_json(stage / "manifest.json")
    issues = []
    if not manifest.get("files") or not manifest.get("inputs"):
        return [f"manifest_has_no_pins:{stage.name}"]
    for row in manifest["files"]:
        candidate = (stage / row["path"]).resolve()
        if not candidate.is_relative_to(stage.resolve()):
            issues.append(f"manifest_path_escape:{stage.name}")
        elif not candidate.is_file():
            issues.append(f"manifest_output_missing:{stage.name}:{row['path']}")
        elif hashlib.sha256(candidate.read_bytes()).hexdigest() != row.get("sha256"):
            issues.append(f"manifest_output_hash_mismatch:{stage.name}:{row['path']}")
    for row in manifest["inputs"]:
        candidate = Path(row["path"])
        if not candidate.is_file():
            issues.append(f"manifest_input_missing:{stage.name}:{candidate.name}")
        elif hashlib.sha256(candidate.read_bytes()).hexdigest() != row.get("sha256"):
            issues.append(f"manifest_input_hash_mismatch:{stage.name}:{candidate.name}")
    return issues


def check_authoring_preflight(
    *, reports_root: Path = DEFAULT_REPORTS,
    legacy_ledger: Path = DEFAULT_LEGACY_LEDGER,
    requested_count: int = 50,
) -> dict[str, Any]:
    if requested_count <= 0:
        raise PreflightError("requested_count_must_be_positive")

    missing = [rel for rel in REQUIRED_ARTIFACTS if not (reports_root / rel).is_file()]
    result: dict[str, Any] = {
        "schema": "all33-wave-authoring-preflight-v1",
        "passed": False,
        "status": "STOP_PREREQUISITES_INCOMPLETE",
        "requested_count": requested_count,
        "authorized_train_slots": 0,
        "missing_prerequisites": missing,
        "legacy_locked_split_quota": None,
        "instruction": "Do not author or repair questions. Complete answer-unit, relation, split, and allocation gates first.",
    }

    if legacy_ledger.is_file():
        legacy = _read_json(legacy_ledger)
        result["legacy_locked_split_quota"] = legacy.get("new_question_quota")

    if missing:
        return result

    integrity_issues = []
    for stage in ("02-answer-units", "03-components", "04-split", "05-allocation"):
        integrity_issues.extend(_verify_stage_manifest(reports_root / stage))
    result["integrity_issues"] = integrity_issues
    if integrity_issues:
        result["status"] = "STOP_PINNED_ARTIFACT_INTEGRITY_FAILED"
        return result

    split_manifest = _read_json(reports_root / "04-split" / "manifest.json")
    split_audit = _read_json(reports_root / "04-split" / "split-audit.json")
    allocation_manifest = _read_json(reports_root / "05-allocation" / "manifest.json")
    targets = _read_json(reports_root / "05-allocation" / "coverage-targets.json")
    slots = _read_jsonl(reports_root / "05-allocation" / "question-slots.jsonl")
    unit_summary = _read_json(reports_root / "02-answer-units" / "summary.json")
    closure_summary = _read_json(reports_root / "03-components" / "summary.json")
    baseline_lineage_verified = split_audit.get("current_baseline_training_lineage_fully_certified") is True
    if reports_root.resolve() == DEFAULT_REPORTS.resolve():
        repair = ROOT / "reports/all33-lineage-repaired-split-v2"
        lineage = ROOT / "reports/all33-baseline-lineage-v1/audit-v2"
        reviewed = ROOT / "reports/all33-source-scope-review-v1"
        if all((stage / "manifest.json").is_file() for stage in (repair, lineage, reviewed)):
            overlay_issues = [issue for stage in (repair, lineage, reviewed) for issue in _verify_stage_manifest(stage)]
            result["downstream_evidence_integrity_issues"] = overlay_issues
            if overlay_issues:
                result["status"] = "STOP_PINNED_ARTIFACT_INTEGRITY_FAILED"
                return result
            repair_audit = _read_json(repair / "split-audit.json")
            lineage_summary = _read_json(lineage / "summary.json")
            reviewed_summary = _read_json(reviewed / "summary.json")
            baseline_lineage_verified = (
                lineage_summary.get("baseline_model_origin_hash_verified") is True
                and lineage_summary.get("training_lineage_recovered") is True
                and repair_audit.get("passed") is True
                and repair_audit.get("baseline_lineage_overlap_after_repair") == []
            )
            result["completed_downstream_evidence"] = {
                "source_scope_approved": reviewed_summary.get("source_scope_approved"),
                "baseline_original_train_queries": lineage_summary.get("original_train_queries"),
                "baseline_original_training_pairs": lineage_summary.get("original_training_pairs"),
                "baseline_eval_overlap_after_repair": repair_audit.get("baseline_lineage_overlap_after_repair"),
                "reviewed_semantic_alias_pairs": repair_audit.get("reviewed_alias_pairs"),
            }
            split_manifest = _read_json(repair / "manifest.json")
            split_audit = repair_audit

    prereq_checks = {
        "split_manifest_passed": split_manifest.get("passed") is True,
        "split_audit_passed": split_audit.get("passed") is True,
        "allocation_manifest_passed": allocation_manifest.get("passed") is True,
        "coverage_targets_passed": targets.get("passed") is True,
        "atomic_unit_denominator_reviewed": unit_summary.get("semantic_answer_unit_completeness_certified") is True,
        "semantic_component_closure_reviewed": closure_summary.get("semantic_duplicate_closure_reviewed") is True,
        "split_frozen_for_authoring": split_audit.get("split_frozen_for_authoring") is True,
        "baseline_training_lineage_verified": baseline_lineage_verified,
    }
    result["prerequisite_checks"] = prereq_checks
    if not all(prereq_checks.values()):
        result["status"] = "STOP_PREREQUISITE_GATE_FAILED"
        result["instruction"] = "Do not author. Fix the named prerequisite using a new immutable revision, then rerun preflight."
        return result

    slot_ids = [row.get("slot_id") for row in slots]
    if any(not isinstance(slot_id, str) or not slot_id for slot_id in slot_ids):
        raise PreflightError("allocation_slot_id_missing")
    if len(slot_ids) != len(set(slot_ids)):
        raise PreflightError("duplicate_allocation_slot_id")
    units = {row["unit_id"]: row for row in _read_jsonl(reports_root / "02-answer-units" / "answer-units.jsonl")}
    membership = {row["unit_id"]: row["component_id"] for row in _read_jsonl(reports_root / "03-components" / "unit-membership.jsonl")}
    split = {row["component_id"]: row["split"] for row in _read_jsonl(reports_root / "04-split" / "component-split.jsonl")}
    train_slots = [row for row in slots if row.get("split") == "train" and row.get("status") == "authorized"
                   and row.get("authoring_authorized") is True]
    for slot in train_slots:
        unit = units.get(slot.get("unit_id"))
        if not unit or unit.get("disposition") != "eligible" or unit.get("semantic_reviewed") is not True:
            raise PreflightError(f"authorized_slot_has_no_reviewed_unit:{slot['slot_id']}")
        cid = membership.get(unit["unit_id"])
        if not cid or slot.get("component_id") != cid or split.get(cid) != "train":
            raise PreflightError(f"authorized_slot_split_witness_mismatch:{slot['slot_id']}")
        if slot.get("source_sha256") != unit.get("source_sha256"):
            raise PreflightError(f"authorized_slot_source_hash_mismatch:{slot['slot_id']}")
    allowed = len(train_slots)
    result["authorized_train_slots"] = allowed
    result["authorized_slot_ids"] = [row["slot_id"] for row in train_slots]
    if allowed < requested_count:
        result["status"] = "STOP_INSUFFICIENT_ALLOCATED_TRAIN_SLOTS"
        result["instruction"] = "Author only up to the allocated slot count; do not pad with paraphrases or protected sources."
        return result

    result["passed"] = True
    result["status"] = "PASS_AUTHORIZED_TRAIN_SLOTS"
    result["instruction"] = "Author only against the listed TRAIN slots and exact source witnesses. Admission is still required."
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-root", type=Path, default=DEFAULT_REPORTS)
    parser.add_argument("--legacy-ledger", type=Path, default=DEFAULT_LEGACY_LEDGER)
    parser.add_argument("--count", type=int, default=50)
    args = parser.parse_args()
    result = check_authoring_preflight(
        reports_root=args.reports_root,
        legacy_ledger=args.legacy_ledger,
        requested_count=args.count,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
