"""Read-only validator for the selected 14 source-relative replacement scopes."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.data.all33_answer_units import ROOT

BASE = ROOT / "reports/train432-pretrain-v3"
FLOW = ROOT / "reports/train432-ready-to-train-v1/01-source-effect-closure"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify() -> dict[str, Any]:
    errors: list[str] = []
    manifest_path = FLOW / "manifest.json"
    status_path = FLOW / "STATUS.json"
    rows_path = FLOW / "replacement-scope-dispositions.jsonl"
    if not all(p.is_file() for p in (manifest_path, status_path, rows_path)):
        return {"gate": "HOLD_CLOSURE_ARTIFACTS_MISSING", "errors": ["closure_artifacts_missing"]}
    manifest = _json(manifest_path)
    status = _json(status_path)
    packet_path = BASE / "11-reserve-alltrain-secondary-screen-v3/review-packets.jsonl"
    identity_path = BASE / "12-official-source-identity-v2/receipt.json"
    locator_path = BASE / "10-registered-effect-scope-review-v2/registered-effect-scope-review.json"
    impact_path = BASE / "09-official-relation-discovery-v2/ND238-ND168-scope-impact.json"
    matrix_path = BASE / "09-relation-scope-audit-v7/scope-relation-matrix.jsonl"
    expected_inputs = {
        packet_path.relative_to(ROOT).as_posix(): packet_path,
        identity_path.relative_to(ROOT).as_posix(): identity_path,
        locator_path.relative_to(ROOT).as_posix(): locator_path,
        impact_path.relative_to(ROOT).as_posix(): impact_path,
        matrix_path.relative_to(ROOT).as_posix(): matrix_path,
    }
    if set(manifest.get("artifact_hashes", {})) != set(expected_inputs):
        errors.append("manifest_input_set_mismatch")
    for rel, path in expected_inputs.items():
        if not path.is_file() or manifest.get("artifact_hashes", {}).get(rel) != _sha(path):
            errors.append(f"input_hash_mismatch:{rel}")
    output_hashes = manifest.get("output_hashes", {})
    for name, path in (("replacement-scope-dispositions.jsonl", rows_path), ("STATUS.json", status_path)):
        if output_hashes.get(name) != _sha(path):
            errors.append(f"output_hash_mismatch:{name}")

    packets = {r["scope_id"]: r for r in (json.loads(x) for x in packet_path.read_text(encoding="utf-8").splitlines())}
    identity = _json(identity_path)
    identities = {r["instrument_id"]: r for r in identity.get("records", [])}
    rows = [json.loads(x) for x in rows_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if len(rows) != 14 or len({r.get("scope_id") for r in rows}) != 14:
        errors.append("replacement_scope_count_or_duplicate")
    by_split = defaultdict(list)
    components: dict[str, str] = {}
    for row in rows:
        sid = row.get("scope_id")
        packet = packets.get(sid)
        if not packet:
            errors.append(f"unknown_scope:{sid}")
            continue
        scope = packet["scope"]
        doc = scope["instrument_id"]
        if row.get("scope_digest") != packet.get("scope_digest"):
            errors.append(f"scope_digest_mismatch:{sid}")
        if row.get("instrument_id") != doc or row.get("component_id") != scope.get("component_id"):
            errors.append(f"scope_binding_mismatch:{sid}")
        if row.get("source_markdown_sha256") != scope.get("source_sha256") or row.get("scope_fact") != scope.get("fact_quote"):
            errors.append(f"scope_source_quote_mismatch:{sid}")
        if row.get("physical_pdf_pages") != scope.get("physical_pages"):
            errors.append(f"physical_page_binding_mismatch:{sid}")
        official_row = identities.get(doc)
        if not official_row or official_row.get("hash_match") is not True:
            errors.append(f"official_pdf_identity_missing:{sid}")
        elif row.get("official_pdf_sha256") != official_row.get("expected_official_pdf_sha256") or row.get("corpus_pdf_sha256") != official_row.get("corpus_pdf_sha256"):
            errors.append(f"official_pdf_hash_mismatch:{sid}")
        if row.get("source_mode") != "SOURCE_RELATIVE_ORIGINAL_SIGNED_EDITION" or row.get("current_law_claim") is not False:
            errors.append(f"source_relative_guard_missing:{sid}")
        if scope.get("exposure_family_screen") != "PASS_CURRENT_COMPONENT_SCREEN":
            errors.append(f"exposure_component_gate_not_pass:{sid}")
        review = row.get("alias_review", {})
        if review.get("input_screen") != "11-reserve-alltrain-secondary-screen-v3" or review.get("train_pair_rows_scored_per_scope") != 2390:
            errors.append(f"alltrain_alias_screen_missing:{sid}")
        if review.get("decision") != "PASS_NO_EXACT_OR_REQUIRED_FACT_ALIAS_IN_REVIEWED_FULL_CATALOG_SHORTLIST" or not review.get("related_distinction_note"):
            errors.append(f"alias_adjudication_missing:{sid}")
        if row.get("known_effects", {}).get("global_relation_discovery_complete") is not False:
            errors.append(f"global_effect_limit_not_disclosed:{sid}")
        if row.get("known_effects", {}).get("scope_relation_disposition") not in {
            "NO_DIRECT_TT13_TARGET", "NO_DIRECT_ND151_ARTICLE34_TARGET", "NO_DIRECT_ND218_TARGET", "NO_DIRECT_ND238_TARGET"
        }:
            errors.append(f"known_effect_disposition_missing:{sid}")
        split = row.get("split")
        if split not in {"validation", "test"}:
            errors.append(f"invalid_split:{sid}")
        else:
            by_split[split].append(row)
        comp = row.get("component_id")
        if comp in components and components[comp] != split:
            errors.append(f"component_cross_split:{comp}")
        components[comp] = split

    if len(by_split["validation"]) != 8 or len(by_split["test"]) != 6:
        errors.append("split_scope_counts_not_8_6")
    if status.get("gate") != "PASS_SOURCE_EFFECT_ALIAS_CLOSURE" or status.get("approved_replacement_scopes") != 14 or status.get("approved_validation_scopes") != 8 or status.get("approved_test_scopes") != 6:
        errors.append("closure_status_contract_mismatch")
    if status.get("unresolved_selected_scopes") != 0 or status.get("model_training_authorized") is not False or status.get("evaluation_authorized") is not False:
        errors.append("closure_status_authority_guard_failed")
    if status.get("current_law_validity_certified") is not False or status.get("global_effect_closure_complete") is not False:
        errors.append("closure_overclaims_currentness_or_global_effects")

    correction = next((r for r in rows if r["scope_id"] == "eval-scope::fbb3af18d556877aa01f6493"), None)
    if not correction or correction.get("source_quote_correction", {}).get("original_corpus_changed") is not False:
        errors.append("TT73_page_number_correction_receipt_missing")
    elif "29 tuyến" in correction.get("raw_source_quote_corrected_for_eval", ""):
        errors.append("TT73_page_number_artifact_not_removed_from_eval_scope")

    return {
        "gate": "PASS_SOURCE_RELATIVE_SCOPE_CLOSURE_RECEIPT" if not errors else "HOLD_SOURCE_RELATIVE_SCOPE_CLOSURE_RECEIPT",
        "approved_replacement_scopes": len(rows) if not errors else 0,
        "validation_scopes": len(by_split["validation"]),
        "test_scopes": len(by_split["test"]),
        "unique_components": len(components),
        "component_cross_split_conflicts": 0 if not any(x.startswith("component_cross_split:") for x in errors) else None,
        "current_law_validity_certified": False,
        "global_effect_closure_complete": False,
        "model_training_authorized": False,
        "evaluation_authorized": False,
        "errors": errors,
    }


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_SOURCE_RELATIVE_SCOPE_CLOSURE_RECEIPT" else 2)
