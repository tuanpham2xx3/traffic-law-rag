import json
from pathlib import Path

from traffic_eval.rf15_coverage.execution_contract import (
    CONTRACT_VERSION,
    build_evaluation_envelope,
    load_jsonl,
    validate_contract_rows,
)
from traffic_eval.gates.rf15_execution_contract_gate import build_report


def _fixture_row() -> dict:
    return {
        "id": "case-1", "category": "signal", "query": "Xe máy vượt đèn đỏ",
        "expected_outcome": "answer", "expected_plan": {}, "expected_leaf_rules": [],
        "expected_source_verdict": "passed", "expected_policy_reason": "reviewed",
        "source_basis": {"document_ids": ["ND-168-2024"], "chunk_ids": ["chunk-1"]}, "notes": "reviewed",
    }


def _contract_row() -> dict:
    return {
        "id": "case-1", "contract_version": CONTRACT_VERSION, "mode": "rf15_single_leaf",
        "route_contract": {"expected_route": "single_leaf_focused", "policy_reason": "reviewed_profile_selected", "required_action_occurrences": [{"action_key": "traffic_light_violation", "occurrence": 1}]},
        "evidence_contract": {"profile_ids": ["traffic_light_motorcycle"], "citation_ids": ["chunk-1"], "validity_required": True},
        "outcome_contract": {"expected_outcome": "answer", "source_verdict": "passed"},
        "source_basis": {"reviewer": "legal-owner", "review_ref": "review-1"},
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_contract_linter_accepts_reviewed_leaf_contract() -> None:
    assert validate_contract_rows((_fixture_row(),), (_contract_row(),)) == []


def test_contract_linter_rejects_missing_contract_and_unreviewed_basis() -> None:
    assert validate_contract_rows((_fixture_row(),), ()) == ["case-1:missing_execution_contract"]
    broken = _contract_row()
    broken["source_basis"] = {"reviewer": "", "review_ref": ""}
    assert "case-1:missing_review_source" in validate_contract_rows((_fixture_row(),), (broken,))


def test_contract_linter_rejects_fake_root_policy_citation() -> None:
    contract = _contract_row()
    contract.update({
        "mode": "root_policy",
        "route_contract": {"policy_reason": "speed_excess_missing"},
        "evidence_contract": {"citation_ids": ["chunk-1"]},
        "outcome_contract": {"expected_outcome": "answer"},
    })
    assert "case-1:root_policy_has_citations" in validate_contract_rows((_fixture_row(),), (contract,))


def test_contract_gate_blocks_without_sidecar(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.jsonl"
    _write_jsonl(fixture, [_fixture_row()])
    report = build_report(fixture=fixture, contract=tmp_path / "missing.jsonl")
    assert report["decision"] == "rf15_execution_contract_blocked"


def test_evaluation_envelope_redacts_key_fields(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.jsonl"
    profile = tmp_path / "profiles.py"
    policy = tmp_path / "policy.py"
    _write_jsonl(fixture, [_fixture_row()])
    profile.write_text("profiles", encoding="utf-8")
    policy.write_text("policy", encoding="utf-8")
    envelope = build_evaluation_envelope(
        fixture_path=fixture, corpus_fingerprint="corpus", runtime_commit="commit",
        profile_registry_path=profile, policy_registry_path=policy,
        model_config={"model_id": "mock", "api_key": "must-not-appear"},
    )
    assert envelope["fixture_case_count"] == 1
    assert envelope["model_config"] == {"model_id": "mock"}
    assert len(load_jsonl(fixture)) == 1
