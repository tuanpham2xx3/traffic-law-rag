"""Read-only verification of the frozen TRAIN432 replacement allocation."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT

BASE = ROOT / "reports/train432-pretrain-v3"
FLOW = ROOT / "reports/train432-ready-to-train-v1"
OUT = FLOW / "02-allocation-v2"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify() -> dict[str, Any]:
    errors: list[str] = []
    inputs = {
        "reports/train432-ready-to-train-v1/01-source-effect-closure/replacement-scope-dispositions.jsonl": FLOW / "01-source-effect-closure/replacement-scope-dispositions.jsonl",
        "reports/train432-pretrain-v3/08-evaluation-capacity-feasibility-v4/held-evaluation-rows.jsonl": BASE / "08-evaluation-capacity-feasibility-v4/held-evaluation-rows.jsonl",
        "reports/train432-pretrain-v3/05-validation-reviewed-v2/questions.jsonl": BASE / "05-validation-reviewed-v2/questions.jsonl",
        "reports/train432-pretrain-v3/05-test-reviewed-v2/questions.jsonl": BASE / "05-test-reviewed-v2/questions.jsonl",
        "reports/train432-pretrain-v3/04-frozen-evaluation-final/evaluation-slots.jsonl": BASE / "04-frozen-evaluation-final/evaluation-slots.jsonl",
    }
    manifest_path, status_path = OUT / "manifest.json", OUT / "STATUS.json"
    allocation_path, regression_path = OUT / "allocation.jsonl", OUT / "regression-only-rows.jsonl"
    retained_path = OUT / "retained-component-witnesses.jsonl"
    required = [manifest_path, status_path, allocation_path, regression_path, retained_path]
    if any(not p.is_file() for p in required):
        return {"gate": "HOLD_ALLOCATION_ARTIFACTS_MISSING", "errors": ["allocation_artifacts_missing"]}
    manifest, status = read_json(manifest_path), read_json(status_path)
    hashes = manifest.get("immutable_inputs", {})
    if set(hashes) != set(inputs):
        errors.append("input_hash_set_mismatch")
    for rel, path in inputs.items():
        if not path.is_file() or hashes.get(rel) != sha(path):
            errors.append(f"input_hash_mismatch:{rel}")
    for key, path in (("allocation_sha256", allocation_path), ("regression_only_sha256", regression_path), ("status_sha256", status_path), ("retained_witnesses_sha256", retained_path)):
        if manifest.get(key) != sha(path):
            errors.append(f"output_hash_mismatch:{key}")

    scopes = {r["scope_id"]: r for r in read_rows(inputs["reports/train432-ready-to-train-v1/01-source-effect-closure/replacement-scope-dispositions.jsonl"])}
    held = read_rows(inputs["reports/train432-pretrain-v3/08-evaluation-capacity-feasibility-v4/held-evaluation-rows.jsonl"])
    original = read_rows(inputs["reports/train432-pretrain-v3/05-validation-reviewed-v2/questions.jsonl"]) + read_rows(inputs["reports/train432-pretrain-v3/05-test-reviewed-v2/questions.jsonl"])
    allocations, regression = read_rows(allocation_path), read_rows(regression_path)
    old_ids = {r.get("query_id") for r in held}
    original_by_id = {r["id"]: r for r in original}
    if len(original_by_id) != 170 or not old_ids.issubset(original_by_id):
        errors.append("original_evaluation_shape_or_held_ids_invalid")
    if len(allocations) != 14 or len({r.get("allocation_id") for r in allocations}) != 14:
        errors.append("allocation_count_or_id_duplicate")
    if {r.get("scope_id") for r in allocations} != set(scopes) or len({r.get("scope_id") for r in allocations}) != 14:
        errors.append("approved_scope_set_missing_or_duplicate")
    if {r.get("displaces_query_id") for r in allocations} != old_ids:
        errors.append("allocation_displaced_ids_mismatch")
    if {r.get("query_id") for r in regression} != old_ids or len(regression) != 14:
        errors.append("regression_only_rows_mismatch")
    for rec in regression:
        qid = rec.get("query_id")
        if rec.get("source_record_immutable") is not True or rec.get("disposition") != "REGRESSION_ONLY_EXCLUDED_FROM_METRICS":
            errors.append(f"regression_disposition_invalid:{qid}")
        elif hashlib.sha256(original_by_id[qid]["query"].encode("utf-8")).hexdigest() != rec.get("source_question_sha256"):
            errors.append(f"regression_original_question_hash_mismatch:{qid}")

    by_split: dict[str, list[dict[str, Any]]] = defaultdict(list)
    component_split: dict[str, str] = {}
    slot_by_id = {r["scope_id"]: r for r in read_rows(inputs["reports/train432-pretrain-v3/04-frozen-evaluation-final/evaluation-slots.jsonl"])}
    expected_witnesses = []
    for q in original:
        if q["id"] in old_ids:
            continue
        scope_ids = q.get("evidence_scope_ids") or [q["primary_scope_id"]]
        if any(sid not in slot_by_id for sid in scope_ids):
            errors.append(f"retained_scope_unmapped:{q['id']}")
            continue
        comps = sorted({slot_by_id[sid]["component_id"] for sid in scope_ids})
        expected_witnesses.append({"query_id": q["id"], "split": q["split"], "scope_ids": scope_ids, "component_ids": comps})
        for comp in comps:
            if comp in component_split and component_split[comp] != q["split"]:
                errors.append(f"component_cross_split:{comp}")
            component_split[comp] = q["split"]
    if read_rows(retained_path) != expected_witnesses or len(expected_witnesses) != 156:
        errors.append("retained_component_witness_mismatch")
    for row in allocations:
        scope = scopes.get(row.get("scope_id"))
        if not scope:
            errors.append(f"unknown_scope:{row.get('scope_id')}")
            continue
        if row.get("split") not in {"validation", "test"} or row.get("scope_digest") != scope.get("scope_digest"):
            errors.append(f"scope_binding_mismatch:{row.get('allocation_id')}")
        for field in ("instrument_id", "component_id", "physical_pdf_pages", "source_markdown_sha256"):
            scope_field = {"physical_pdf_pages": "physical_pdf_pages", "source_markdown_sha256": "source_markdown_sha256"}.get(field, field)
            if row.get(field) != scope.get(scope_field):
                errors.append(f"{field}_mismatch:{row.get('allocation_id')}")
        if scope.get("authorization") != "REPLACEMENT_SCOPE_ONLY":
            errors.append(f"scope_authority_invalid:{row.get('scope_id')}")
        quote = scope.get("raw_source_quote_corrected_for_eval") or scope["raw_source_quote"]
        if row.get("source_quote_sha256") != hashlib.sha256(quote.encode("utf-8")).hexdigest():
            errors.append(f"scope_quote_hash_mismatch:{row.get('scope_id')}")
        if row.get("displaced_row_disposition") != "REGRESSION_ONLY_EXCLUDED_FROM_METRICS" or row.get("authoring_authorized") is not True or row.get("question_id") is not None:
            errors.append(f"allocation_authority_or_disposition_invalid:{row.get('allocation_id')}")
        split = row.get("split")
        by_split[split].append(row)
        comp = row.get("component_id")
        if comp in component_split and component_split[comp] != split:
            errors.append(f"component_cross_split:{comp}")
        component_split[comp] = split
        expected_prefix = "v3-val-" if split == "validation" else "v3-test-"
        if not str(row.get("displaces_query_id", "")).startswith(expected_prefix):
            errors.append(f"displaced_split_mismatch:{row.get('allocation_id')}")
    if len(by_split["validation"]) != 8 or len(by_split["test"]) != 6:
        errors.append("split_counts_not_8_6")
    if status != {
        "schema": "train432-replacement-allocation-v1",
        "gate": "PASS_FROZEN_REPLACEMENT_ALLOCATION",
        "validation_replacements": 8,
        "test_replacements": 6,
        "component_conflicts": 0,
        "split_frozen": True,
        "original_evaluation_questions_mutated": False,
        "exposed_rows_moved_to_regression_only": 14,
        "training_authorized": False,
        "evaluation_metrics_authorized": False,
        "current_law_validity_certified": False,
        "global_effect_closure_complete": False,
        "retained_evaluation_rows_checked": 156,
        "supersedes": "02-allocation (missed retained-component conflicts)",
    }:
        errors.append("status_contract_mismatch")
    return {
        "gate": "PASS_FROZEN_REPLACEMENT_ALLOCATION" if not errors else "HOLD_FROZEN_REPLACEMENT_ALLOCATION",
        "validation_replacements": len(by_split["validation"]),
        "test_replacements": len(by_split["test"]),
        "regression_only_rows": len(regression),
        "component_conflicts": 0 if not any(e.startswith("component_cross_split:") for e in errors) else None,
        "split_frozen": not errors,
        "training_authorized": False,
        "errors": errors,
    }


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_FROZEN_REPLACEMENT_ALLOCATION" else 2)
