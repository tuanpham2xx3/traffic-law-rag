import hashlib
import json
from pathlib import Path

import pytest

from tools.data.amendment_train_readiness import audit_contract, run_contract


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture_contract(tmp_path: Path) -> dict:
    source_manifest = tmp_path / "sources.json"
    source_manifest.write_text(json.dumps({
        "stage": "unapproved_source_review",
        "train_admitted": 0,
        "clean_certified": False,
        "sources": [
            {"doc_id": ([f"DOC-{index}" for index in range(12)] +
                        [f"SPLIT-{index}-PART1" for index in range(3)] +
                        [f"SPLIT-{index}-PART2" for index in range(3)])[index], "page_count": 10,
             "draft_sha256": "a" * 64, "source_sha256": "b" * 64}
            for index in range(18)
        ],
    }), encoding="utf-8")
    acceptance = tmp_path / "acceptance.json"
    acceptance.write_text(json.dumps({
        "manual_review_gate": "PASS_USER_REVIEW_COMPLETE",
        "appendix_scope_records_accepted_by_user": 79,
        "dd_cases_resolved": 1,
        "remaining_manual_requests": 0,
        "source_pairs_rehashed_unchanged": 18,
        "train_admitted": False,
    }), encoding="utf-8")
    dd = tmp_path / "dd.json"
    dd.write_text(json.dumps({
        "confirmed_choice": "d", "exact_replacements": 1,
        "downstream_rebinding_required": True,
    }), encoding="utf-8")
    pdf = tmp_path / "nd236.pdf"
    pdf.write_bytes(b"%PDF literal Dieu 12 01-07-2027")
    tvpl = tmp_path / "nd236-tvpl.txt"
    tvpl.write_text("Điều 18 dẫn chiếu tại Điều 12 Nghị định này; ngày 01 tháng 7 năm 2027", encoding="utf-8")
    return {
        "schema": "amendment-train-readiness-contract-v1",
        "expected": {"source_files": 18, "logical_instruments": 15,
                     "pages": 180, "appendix_acceptances": 79},
        "inputs": {
            "source_manifest": {"path": str(source_manifest), "sha256": sha(source_manifest)},
            "human_acceptance": {"path": str(acceptance), "sha256": sha(acceptance)},
            "dd_revision": {"path": str(dd), "sha256": sha(dd)},
        },
        "source_resolutions": [{
            "id": "ND236_LITERAL_ARTICLE12",
            "official_pdf": {"path": str(pdf), "sha256": sha(pdf)},
            "tvpl_snapshot": {"path": str(tvpl), "sha256": sha(tvpl)},
            "literal_reference": "Điều 12",
            "official_literal_quote": "tại Điều 12 Nghị định này",
            "disposition": "KEEP_LITERAL_SOURCE",
            "current_law_certified": False,
        }],
        "runtime": {"max_length": 384, "pair_mode": "query_passage",
                    "tokenizer_sha256": "c" * 64},
        "stage_artifacts": {},
        "train_admitted": False,
    }


def add_stage(contract: dict, tmp_path: Path, name: str, data: dict) -> None:
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"][name] = {"path": str(path), "sha256": sha(path)}


def add_valid_stages(contract: dict, tmp_path: Path) -> None:
    token_hash = contract["runtime"]["tokenizer_sha256"]
    artifacts = {
        "source_edition": {"gate": "PASS_SOURCE_EDITION", "passed": True,
            "source_files": 18, "logical_instruments": 15, "content_conservation": True,
            "nd151_revision_applied": True, "blocked_items_quarantined": 129,
            "unexplained_deletions": 0, "unbound_edits": 0},
        "chunk_revision": {"gate": "PASS_CHUNK_REVISION", "passed": True,
            "source_files": 18, "chunks": 200, "eligible_units": 180,
            "unmapped_eligible_units": 0, "stale_ids_reused": 0,
            "heading_parser_audit": True},
        "split_isolation": {"gate": "PASS_SPLIT_ISOLATION", "passed": True,
            "gold_registry_checked": True, "gold_train_overlap": 0,
            "heldout_train_overlap": 0, "validation_train_overlap": 0,
            "test_train_overlap": 0, "unassigned_train_families": 0},
        "label_rejudge": {"gate": "PASS_LABEL_REJUDGE", "passed": True,
            "required_affected_ids": ["a", "b", "c"], "rejudged_ids": ["a", "b", "c"],
            "stale_verdicts": 0, "fact_revision_mismatches": 0,
            "unlabeled_as_negative": 0},
        "pair384_visibility": {"gate": "PASS_PAIR384_VISIBILITY", "passed": True,
            "max_length": 384, "pair_mode": "query_passage", "tokenizer_sha256": token_hash,
            "rows_audited": 12, "missing_fact_quotes": 0, "truncated_positive_quotes": 0},
        "dataset_contract": {"gate": "PASS_DATASET_CONTRACT", "passed": True,
            "train_rows": 8, "validation_rows": 2, "test_rows": 2,
            "queries_with_lt2_verified_negatives": 0, "partial_coerced": 0,
            "baseline_recorded": True, "manifest_reproducible": True},
    }
    for name, data in artifacts.items():
        add_stage(contract, tmp_path, name, data)


def test_hash_drift_is_integrity_error(tmp_path):
    contract = fixture_contract(tmp_path)
    contract["inputs"]["source_manifest"]["sha256"] = "0" * 64
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "ERROR_INTEGRITY"
    assert any("input_hash_mismatch:source_manifest" in item for item in result["integrity_errors"])


def test_string_boolean_is_rejected(tmp_path):
    contract = fixture_contract(tmp_path)
    contract["train_admitted"] = "false"
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "ERROR_INTEGRITY"
    assert "train_admitted_must_be_boolean" in result["integrity_errors"]


def test_literal_nd236_resolution_is_source_fidelity_not_current_law(tmp_path):
    contract = fixture_contract(tmp_path)
    result = audit_contract(contract, tmp_path)
    assert result["source_acceptance"]["passed"] is True
    assert result["source_resolutions"][0]["passed"] is True
    assert result["source_resolutions"][0]["current_law_certified"] is False
    assert result["gate"] == "STOP_NOT_MET_SOURCE_EDITION"


def test_missing_literal_in_tvpl_does_not_resolve_source(tmp_path):
    contract = fixture_contract(tmp_path)
    tvpl = Path(contract["source_resolutions"][0]["tvpl_snapshot"]["path"])
    tvpl.write_text("Điều 18 không có dẫn chiếu", encoding="utf-8")
    contract["source_resolutions"][0]["tvpl_snapshot"]["sha256"] = sha(tvpl)
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_SOURCE_ACCEPTANCE"
    assert "literal_reference_not_in_tvpl_snapshot" in result["source_resolutions"][0]["issues"]


def test_old_unapproved_manifest_can_be_superseded_only_by_pinned_acceptance(tmp_path):
    contract = fixture_contract(tmp_path)
    result = audit_contract(contract, tmp_path)
    assert result["source_acceptance"]["legacy_manifest_stage"] == "unapproved_source_review"
    assert result["source_acceptance"]["passed"] is True
    Path(contract["inputs"]["human_acceptance"]["path"]).write_text("{}", encoding="utf-8")
    contract["inputs"]["human_acceptance"]["sha256"] = sha(Path(contract["inputs"]["human_acceptance"]["path"]))
    assert audit_contract(contract, tmp_path)["gate"] == "STOP_NOT_MET_SOURCE_ACCEPTANCE"


def test_existing_output_is_never_overwritten(tmp_path):
    contract = fixture_contract(tmp_path)
    contract_path = tmp_path / "contract.json"
    contract_path.write_text(json.dumps(contract), encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    (output / "sentinel.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_contract(contract_path, output)
    assert (output / "sentinel.txt").read_text(encoding="utf-8") == "keep"


def test_forged_stage_pass_without_source_contract_is_rejected(tmp_path):
    contract = fixture_contract(tmp_path)
    add_stage(contract, tmp_path, "source_edition", {"gate": "PASS_SOURCE_EDITION", "passed": True})
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_SOURCE_EDITION"
    assert "content_conservation_not_verified" in result["stages"][0]["issues"]


def test_split_overlap_blocks_even_when_artifact_says_pass(tmp_path):
    contract = fixture_contract(tmp_path)
    add_valid_stages(contract, tmp_path)
    path = Path(contract["stage_artifacts"]["split_isolation"]["path"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["gold_train_overlap"] = 1
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"]["split_isolation"]["sha256"] = sha(path)
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_SPLIT_ISOLATION"
    assert "gold_train_overlap_nonzero" in result["stages"][2]["issues"]


def test_all_affected_labels_must_be_rejudged(tmp_path):
    contract = fixture_contract(tmp_path)
    add_valid_stages(contract, tmp_path)
    path = Path(contract["stage_artifacts"]["label_rejudge"]["path"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["rejudged_ids"] = ["a", "b"]
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"]["label_rejudge"]["sha256"] = sha(path)
    assert audit_contract(contract, tmp_path)["gate"] == "STOP_NOT_MET_LABEL_REJUDGE"


def test_pair384_contract_rejects_truncated_positive(tmp_path):
    contract = fixture_contract(tmp_path)
    add_valid_stages(contract, tmp_path)
    path = Path(contract["stage_artifacts"]["pair384_visibility"]["path"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["truncated_positive_quotes"] = 1
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"]["pair384_visibility"]["sha256"] = sha(path)
    assert audit_contract(contract, tmp_path)["gate"] == "STOP_NOT_MET_PAIR384_VISIBILITY"


def test_pass_train_ready_requires_independent_splits_and_baseline(tmp_path):
    contract = fixture_contract(tmp_path)
    add_valid_stages(contract, tmp_path)
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "PASS_TRAIN_READY"
    path = Path(contract["stage_artifacts"]["dataset_contract"]["path"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["test_rows"] = 0
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"]["dataset_contract"]["sha256"] = sha(path)
    assert audit_contract(contract, tmp_path)["gate"] == "STOP_NOT_MET_DATASET_CONTRACT"


def test_expansion_coverage_is_required_when_contract_declares_it(tmp_path):
    contract = fixture_contract(tmp_path)
    contract["expected"]["min_expansion_train_rows"] = 1
    add_valid_stages(contract, tmp_path)
    path = Path(contract["stage_artifacts"]["dataset_contract"]["path"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["expansion_train_rows"] = 0
    path.write_text(json.dumps(data), encoding="utf-8")
    contract["stage_artifacts"]["dataset_contract"]["sha256"] = sha(path)
    result = audit_contract(contract, tmp_path)
    assert result["gate"] == "STOP_NOT_MET_DATASET_CONTRACT"
    stage = next(row for row in result["stages"] if row["name"] == "dataset_contract")
    assert "expansion_train_coverage_missing" in stage["issues"]
