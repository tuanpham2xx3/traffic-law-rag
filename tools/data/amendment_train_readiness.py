"""Fail-closed qualification harness for the amendment OCR source edition.

This module does not clean sources or admit rows.  It reconstructs readiness
from pinned evidence and reports the first incomplete stage.  Historical
artifacts remain immutable; ``run_contract`` always writes a new directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PART_RE = re.compile(r"-PART\d+$", re.IGNORECASE)
STAGES = (
    ("source_edition", "PASS_SOURCE_EDITION"),
    ("chunk_revision", "PASS_CHUNK_REVISION"),
    ("split_isolation", "PASS_SPLIT_ISOLATION"),
    ("label_rejudge", "PASS_LABEL_REJUDGE"),
    ("pair384_visibility", "PASS_PAIR384_VISIBILITY"),
    ("dataset_contract", "PASS_DATASET_CONTRACT"),
)


def _stage_contract_issues(name: str, artifact: dict[str, Any], contract: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    expected = contract.get("expected") or {}
    runtime = contract.get("runtime") or {}
    if name == "source_edition":
        checks = {
            "source_file_count_mismatch": artifact.get("source_files") == expected.get("source_files"),
            "logical_instrument_count_mismatch": artifact.get("logical_instruments") == expected.get("logical_instruments"),
            "content_conservation_not_verified": artifact.get("content_conservation") is True,
            "nd151_revision_not_applied": artifact.get("nd151_revision_applied") is True,
            "unexplained_deletions_nonzero": artifact.get("unexplained_deletions") == 0,
            "unbound_edits_nonzero": artifact.get("unbound_edits") == 0,
        }
    elif name == "chunk_revision":
        checks = {
            "chunk_source_count_mismatch": artifact.get("source_files") == expected.get("source_files"),
            "empty_chunk_inventory": isinstance(artifact.get("chunks"), int) and artifact["chunks"] > 0,
            "empty_eligible_unit_inventory": isinstance(artifact.get("eligible_units"), int) and artifact["eligible_units"] > 0,
            "unmapped_eligible_units_nonzero": artifact.get("unmapped_eligible_units") == 0,
            "stale_chunk_ids_reused": artifact.get("stale_ids_reused") == 0,
            "heading_parser_audit_missing": artifact.get("heading_parser_audit") is True,
        }
    elif name == "split_isolation":
        checks = {
            "gold_registry_not_checked": artifact.get("gold_registry_checked") is True,
            "gold_train_overlap_nonzero": artifact.get("gold_train_overlap") == 0,
            "heldout_train_overlap_nonzero": artifact.get("heldout_train_overlap") == 0,
            "validation_train_overlap_nonzero": artifact.get("validation_train_overlap") == 0,
            "test_train_overlap_nonzero": artifact.get("test_train_overlap") == 0,
            "unassigned_train_families_nonzero": artifact.get("unassigned_train_families") == 0,
        }
    elif name == "label_rejudge":
        required = artifact.get("required_affected_ids")
        rejudged = artifact.get("rejudged_ids")
        checks = {
            "affected_id_inventory_missing": isinstance(required, list) and bool(required),
            "affected_ids_not_fully_rejudged": isinstance(required, list) and isinstance(rejudged, list) and set(required) == set(rejudged),
            "stale_verdicts_nonzero": artifact.get("stale_verdicts") == 0,
            "fact_revision_mismatches_nonzero": artifact.get("fact_revision_mismatches") == 0,
            "unlabeled_as_negative_nonzero": artifact.get("unlabeled_as_negative") == 0,
        }
    elif name == "pair384_visibility":
        checks = {
            "pair_max_length_mismatch": artifact.get("max_length") == runtime.get("max_length") == 384,
            "pair_mode_mismatch": artifact.get("pair_mode") == runtime.get("pair_mode") == "query_passage",
            "pair_tokenizer_hash_mismatch": artifact.get("tokenizer_sha256") == runtime.get("tokenizer_sha256"),
            "empty_pair_audit": isinstance(artifact.get("rows_audited"), int) and artifact["rows_audited"] > 0,
            "missing_fact_quotes_nonzero": artifact.get("missing_fact_quotes") == 0,
            "truncated_positive_quotes_nonzero": artifact.get("truncated_positive_quotes") == 0,
        }
    elif name == "dataset_contract":
        checks = {
            "empty_train_split": isinstance(artifact.get("train_rows"), int) and artifact["train_rows"] > 0,
            "empty_validation_split": isinstance(artifact.get("validation_rows"), int) and artifact["validation_rows"] > 0,
            "empty_test_split": isinstance(artifact.get("test_rows"), int) and artifact["test_rows"] > 0,
            "insufficient_verified_negatives": artifact.get("queries_with_lt2_verified_negatives") == 0,
            "partial_labels_coerced": artifact.get("partial_coerced") == 0,
            "baseline_not_recorded": artifact.get("baseline_recorded") is True,
            "manifest_not_reproducible": artifact.get("manifest_reproducible") is True,
        }
        minimum_expansion_rows = expected.get("min_expansion_train_rows")
        if isinstance(minimum_expansion_rows, int) and minimum_expansion_rows > 0:
            checks["expansion_train_coverage_missing"] = (
                isinstance(artifact.get("expansion_train_rows"), int)
                and artifact["expansion_train_rows"] >= minimum_expansion_rows
            )
    else:
        checks = {}
    issues.extend(message for message, passed in checks.items() if not passed)
    return issues


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _path(value: Any, root: Path) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("path_missing_or_not_string")
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"path_outside_root:{value}")
    return path


def _load_binding(name: str, binding: Any, root: Path, errors: list[str]) -> Any:
    if not isinstance(binding, dict):
        errors.append(f"input_binding_invalid:{name}")
        return None
    expected = binding.get("sha256")
    if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
        errors.append(f"input_hash_invalid:{name}")
        return None
    try:
        path = _path(binding.get("path"), root)
    except ValueError as exc:
        errors.append(f"input_path_invalid:{name}:{exc}")
        return None
    if not path.is_file():
        errors.append(f"input_missing:{name}")
        return None
    if digest(path) != expected:
        errors.append(f"input_hash_mismatch:{name}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return path


def _base_doc_id(doc_id: str) -> str:
    return PART_RE.sub("", doc_id)


def _audit_source_acceptance(contract: dict[str, Any], loaded: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    expected = contract.get("expected") or {}
    manifest = loaded.get("source_manifest")
    acceptance = loaded.get("human_acceptance")
    dd = loaded.get("dd_revision")
    if not isinstance(manifest, dict):
        issues.append("source_manifest_not_json")
        manifest = {}
    sources = manifest.get("sources") or []
    source_files = len(sources) if isinstance(sources, list) else 0
    pages = sum(row.get("page_count", 0) for row in sources if isinstance(row, dict))
    logical = len({_base_doc_id(row.get("doc_id", "")) for row in sources if isinstance(row, dict) and row.get("doc_id")})
    if source_files != expected.get("source_files"):
        issues.append("source_file_count_mismatch")
    if pages != expected.get("pages"):
        issues.append("source_page_count_mismatch")
    if logical != expected.get("logical_instruments"):
        issues.append("logical_instrument_count_mismatch")
    if not isinstance(acceptance, dict):
        issues.append("human_acceptance_not_json")
        acceptance = {}
    required_acceptance = {
        "manual_review_gate": "PASS_USER_REVIEW_COMPLETE",
        "appendix_scope_records_accepted_by_user": expected.get("appendix_acceptances"),
        "dd_cases_resolved": 1,
        "remaining_manual_requests": 0,
        "source_pairs_rehashed_unchanged": expected.get("source_files"),
        "train_admitted": False,
    }
    for field, value in required_acceptance.items():
        if acceptance.get(field) != value or isinstance(acceptance.get(field), str) and isinstance(value, bool):
            issues.append(f"human_acceptance_mismatch:{field}")
    if not isinstance(dd, dict):
        issues.append("dd_revision_not_json")
        dd = {}
    if dd.get("confirmed_choice") != "d" or dd.get("exact_replacements") != 1:
        issues.append("dd_revision_decision_mismatch")
    if dd.get("downstream_rebinding_required") is not True:
        issues.append("dd_revision_rebinding_contract_missing")
    return {
        "passed": not issues,
        "issues": issues,
        "source_files": source_files,
        "logical_instruments": logical,
        "pages": pages,
        "legacy_manifest_stage": manifest.get("stage"),
        "legacy_clean_certified": manifest.get("clean_certified"),
        "legacy_train_admitted": manifest.get("train_admitted"),
    }


def _audit_resolutions(contract: dict[str, Any], root: Path, integrity: list[str]) -> list[dict[str, Any]]:
    results = []
    for index, row in enumerate(contract.get("source_resolutions") or []):
        issues: list[str] = []
        if not isinstance(row, dict):
            results.append({"id": f"index-{index}", "passed": False, "issues": ["resolution_not_object"]})
            continue
        loaded = {}
        for key in ("official_pdf", "tvpl_snapshot"):
            value = _load_binding(f"source_resolution:{row.get('id')}:{key}", row.get(key), root, integrity)
            loaded[key] = value
        literal = row.get("literal_reference")
        quote = row.get("official_literal_quote")
        if row.get("disposition") != "KEEP_LITERAL_SOURCE":
            issues.append("unsupported_resolution_disposition")
        if row.get("current_law_certified") is not False:
            issues.append("current_law_certified_must_be_false")
        if not isinstance(literal, str) or not literal:
            issues.append("literal_reference_missing")
        if not isinstance(quote, str) or literal not in quote:
            issues.append("literal_reference_not_in_official_quote")
        tvpl = loaded.get("tvpl_snapshot")
        if isinstance(tvpl, Path):
            try:
                tvpl_text = tvpl.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                tvpl_text = ""
        elif isinstance(tvpl, (dict, list)):
            tvpl_text = json.dumps(tvpl, ensure_ascii=False)
        else:
            tvpl_text = ""
        if isinstance(literal, str) and literal not in tvpl_text:
            issues.append("literal_reference_not_in_tvpl_snapshot")
        results.append({
            "id": row.get("id"), "passed": not issues,
            "issues": issues, "disposition": row.get("disposition"),
            "current_law_certified": False,
        })
    if not results:
        results.append({"id": None, "passed": False, "issues": ["source_resolution_missing"],
                        "current_law_certified": False})
    return results


def audit_contract(contract: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    integrity: list[str] = []
    if contract.get("schema") != "amendment-train-readiness-contract-v1":
        integrity.append("unsupported_schema")
    if not isinstance(contract.get("train_admitted"), bool):
        integrity.append("train_admitted_must_be_boolean")
    elif contract.get("train_admitted"):
        integrity.append("pre_admitted_contract_forbidden")
    runtime = contract.get("runtime") or {}
    if runtime.get("max_length") != 384 or runtime.get("pair_mode") != "query_passage":
        integrity.append("runtime_pair_contract_mismatch")
    if not SHA256_RE.fullmatch(str(runtime.get("tokenizer_sha256", ""))):
        integrity.append("tokenizer_hash_invalid")

    loaded = {}
    for name in ("source_manifest", "human_acceptance", "dd_revision"):
        loaded[name] = _load_binding(name, (contract.get("inputs") or {}).get(name), root, integrity)
    source_acceptance = _audit_source_acceptance(contract, loaded)
    resolutions = _audit_resolutions(contract, root, integrity)

    stages: list[dict[str, Any]] = []
    stage_artifacts = contract.get("stage_artifacts") or {}
    first_incomplete = None
    for name, expected_gate in STAGES:
        binding = stage_artifacts.get(name)
        if binding is None:
            stages.append({"name": name, "passed": False, "issues": ["artifact_missing"]})
            first_incomplete = first_incomplete or name
            continue
        artifact = _load_binding(f"stage:{name}", binding, root, integrity)
        issues = []
        if not isinstance(artifact, dict):
            issues.append("artifact_not_json")
        else:
            if artifact.get("gate") != expected_gate:
                issues.append(f"gate_mismatch:{expected_gate}")
            if artifact.get("passed") is not True:
                issues.append("passed_must_be_true")
            issues.extend(_stage_contract_issues(name, artifact, contract))
        stages.append({"name": name, "passed": not issues, "issues": issues})
        if issues:
            first_incomplete = first_incomplete or name

    if integrity:
        gate = "ERROR_INTEGRITY"
    elif not source_acceptance["passed"] or any(not row["passed"] for row in resolutions):
        gate = "STOP_NOT_MET_SOURCE_ACCEPTANCE"
    elif first_incomplete:
        gate = "STOP_NOT_MET_" + first_incomplete.upper()
    else:
        gate = "PASS_TRAIN_READY"
    return {
        "schema": "amendment-train-readiness-audit-v1",
        "gate": gate,
        "train_ready": gate == "PASS_TRAIN_READY",
        "train_admitted": False,
        "integrity_errors": sorted(set(integrity)),
        "source_acceptance": source_acceptance,
        "source_resolutions": resolutions,
        "stages": stages,
        "next_action": ({
            "ERROR_INTEGRITY": "Repair pinned input/hash/schema integrity before any data work.",
            "STOP_NOT_MET_SOURCE_ACCEPTANCE": "Resolve source acceptance evidence without mutating historical inputs.",
        }.get(gate) or (f"Build and verify stage {first_incomplete}." if first_incomplete else "Freeze explicit train package.")),
    }


def run_contract(contract_path: Path, output: Path, root: Path = ROOT) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(str(output))
    contract_path = contract_path.resolve()
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    report = audit_contract(contract, root)
    output.mkdir(parents=True, exist_ok=False)
    (output / "contract.json").write_bytes(contract_path.read_bytes())
    (output / "source-resolution.json").write_text(
        json.dumps(contract.get("source_resolutions") or [], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "gate": report["gate"], "train_ready": report["train_ready"],
        "train_admitted": False,
        "source_files": report["source_acceptance"]["source_files"],
        "logical_instruments": report["source_acceptance"]["logical_instruments"],
        "pages": report["source_acceptance"]["pages"],
        "next_action": report["next_action"],
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    report_md = ("# Amendment train-readiness\n\n"
                 f"- Gate: `{report['gate']}`\n"
                 f"- Train ready: `{str(report['train_ready']).lower()}`\n"
                 f"- Train admitted: `false`\n"
                 f"- Sources: {summary['source_files']} PDF / {summary['logical_instruments']} instruments / {summary['pages']} pages\n"
                 f"- Next: {report['next_action']}\n")
    (output / "REPORT.md").write_text(report_md, encoding="utf-8")
    files = [path for path in output.iterdir() if path.name != "manifest.json"]
    manifest = {"inputs": {str(contract_path): digest(contract_path)},
                "outputs": {path.name: digest(path) for path in sorted(files)}}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run_contract(args.contract, args.output), ensure_ascii=False))


if __name__ == "__main__":
    main()
