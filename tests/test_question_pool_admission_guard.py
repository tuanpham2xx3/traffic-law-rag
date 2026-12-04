"""Source containment is executable and cannot become TRAIN certification."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.data import question_pool_admission_guard as guard

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def gate():
    return guard.load_source_gate(ROOT)


def test_real_138_source_proofs_never_certify_train(gate):
    receipts = [gate.require(row) for row in gate.eligible.values()]
    assert len(receipts) == 138
    assert all(r["source_prerequisite_pass"] is True and r["train_admitted"] is False for r in receipts)
    assert all(r["label_token_split_final_gate_pass"] is False for r in receipts)
    assert all(r["independent_admission_contract_required"] is True for r in receipts)
    assert sum(r["current_exact_witness_train_admitted"] is False for r in receipts) == 72


@pytest.mark.parametrize("role", sorted(guard.ROLES))
def test_blocked_id_or_family_applies_to_every_export_role(gate, role):
    row = copy.deepcopy(next(iter(gate.eligible.values())))
    row["id"] = next(iter(gate.blocked_ids))
    with pytest.raises(ValueError, match="source_quarantined"):
        gate.require(row, role)
    row["id"] = next(iter(gate.eligible))
    row["canonical_family"] = next(iter(gate.blocked_families))
    with pytest.raises(ValueError, match="source_quarantined"):
        gate.require(row, role)


@pytest.mark.parametrize("change,reason", [
    ({"id": "unknown"}, "source_id_unknown"),
    ({"split_status": "unknown"}, "source_status_unverified"),
    ({"positive_runtime384_recomputed": "true"}, "source_token_proof"),
    ({"positive_quote_visibility_recomputed": False}, "source_token_proof"),
    ({"direct_gold_registry_match": "false"}, "source_protected"),
    ({"protected_component_matches": None}, "source_protected"),
    ({"fact_revision_sha256": "new"}, "source_revision_mismatch"),
    ({"source_block_ledger_sha256": "new"}, "source_block_ledger_binding"),
    ({"split_witnesses": []}, "source_group_missing"),
])
def test_unknown_or_unverified_flags_cannot_pass(gate, change, reason):
    row = {**next(iter(gate.eligible.values())), **change}
    with pytest.raises(ValueError, match=reason):
        gate.require(row)


def test_missing_group_and_unknown_role_fail(gate):
    row = copy.deepcopy(next(iter(gate.eligible.values())))
    row["split_witnesses"][0]["claimed_group"] = None
    row["split_witnesses"][0]["proposed_source_group"] = None
    with pytest.raises(ValueError, match="source_group_unverified"):
        gate.require(row)
    with pytest.raises(ValueError, match="source_role_unknown"):
        gate.require(row, "invented")


def test_unchanged_id_cannot_rebind_pinned_proof_metadata(gate):
    row = copy.deepcopy(next(iter(gate.eligible.values())))
    row["split_witnesses"][0]["claimed_group"] = "invented"
    with pytest.raises(ValueError, match="source_proof_metadata_mismatch"):
        gate.require(row)


def test_negative_candidate_family_and_current_group_enforced(gate):
    row = next(iter(gate.eligible.values()))
    with pytest.raises(ValueError, match="source_negative_candidate_missing"):
        gate.require(row, "negative")
    with pytest.raises(ValueError, match="source_quarantined"):
        gate.require(row, "negative", [{"canonical_family": next(iter(gate.blocked_families))}])
    source = next(iter(gate.chunks.values()))
    receipt = gate.require(row, "negative", [source])
    assert receipt["train_admitted"] is False
    with pytest.raises(ValueError, match="source_candidate_group_mismatch"):
        gate.require(row, "negative", [{**source, "source_group_id": "invented"}])
    with pytest.raises(ValueError, match="source_candidate_unknown"):
        gate.require(row, "negative", [{"chunk_id": "unverified", "canonical_family": "unknown"}])


def test_negative_candidate_must_be_actually_admitted_not_merely_assigned_train(gate):
    row = next(iter(gate.eligible.values()))
    unadmitted = next(chunk for chunk in gate.chunks.values()
                      if chunk.get("split") == "train" and chunk.get("train_admitted") is False)
    candidate = {"chunk_id": unadmitted["chunk_id"],
                 "canonical_family": unadmitted["canonical_family"]}
    with pytest.raises(ValueError, match="source_candidate_unverified"):
        gate.require(row, "negative", [candidate])


@pytest.mark.parametrize("name", list(guard.PINS))
def test_any_pinned_artifact_mutation_fails(tmp_path, name):
    folder = tmp_path / guard.FOLDER
    folder.mkdir(parents=True)
    for source in guard.PINS:
        (folder / source).write_bytes((ROOT / guard.FOLDER / source).read_bytes())
    with (folder / name).open("ab") as output:
        output.write(b" ")
    with pytest.raises(ValueError, match="source_gate_artifact_hash_mismatch"):
        guard.load_source_gate(tmp_path)


def test_current_registry_rehashed_instead_of_trusting_match_flag(monkeypatch):
    original = guard._sha
    def changed(path):
        if Path(path).name == "dev.yaml":
            return "0" * 64
        return original(path)
    monkeypatch.setattr(guard, "_sha", changed)
    with pytest.raises(ValueError, match="source_gate_current_registry_drift"):
        guard.load_source_gate(ROOT)


def test_all_coverage_units_contained_even_13_supported():
    gate = guard.load_coverage_gate(ROOT)
    receipts = [gate.inspect_unit(unit) for unit in gate.units.values()]
    assert len(receipts) == 613
    assert sum(r["semantic_supported"] is True for r in receipts) == 13
    assert sum(r["verdict_effective"] == "unreviewed_blocked" for r in receipts) == 600
    assert all(r["dataset_eligible"] is False and r["train_admitted"] is False for r in receipts)
    for unit in gate.units.values():
        for role in guard.ROLES:
            with pytest.raises(ValueError, match="coverage_semantic_unreviewed_or_blocked|coverage_independent_dataset_admission_missing"):
                gate.require_unit(unit, role)


def test_coverage_unknown_mutated_and_duplicate_ids_rejected(tmp_path, monkeypatch):
    gate = guard.load_coverage_gate(ROOT)
    with pytest.raises(ValueError, match="coverage_unit_unknown"):
        gate.require_unit({"id": "invented"})
    unit = next(iter(gate.units.values()))
    with pytest.raises(ValueError, match="coverage_revision_mismatch"):
        gate.require_unit({**unit, "fact_sha256": "invented"})
    with pytest.raises(ValueError, match="coverage_proof_metadata_mismatch"):
        gate.require_unit({**unit, "dataset_eligible": True})
    folder = tmp_path / guard.FOLDER
    folder.mkdir(parents=True)
    path = folder / guard.COVERAGE_LEDGER
    path.write_text(json.dumps(unit) + "\n" + json.dumps(unit) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="coverage_ledger_hash_mismatch"):
        guard.load_coverage_gate(tmp_path)
    monkeypatch.setattr(guard, "COVERAGE_PIN", hashlib.sha256(path.read_bytes()).hexdigest())
    with pytest.raises(ValueError, match="coverage_unknown_or_duplicate_id"):
        guard.load_coverage_gate(tmp_path)


def test_coverage_supported_raw_evidence_must_still_match(monkeypatch):
    gate = guard.load_coverage_gate(ROOT)
    unit = next(u for u in gate.units.values() if u.get("schema_valid") is True)
    monkeypatch.setattr(guard, "_sha", lambda path: "0" * 64)
    with pytest.raises(ValueError, match="coverage_raw_hash_mismatch"):
        gate.inspect_unit(unit)
