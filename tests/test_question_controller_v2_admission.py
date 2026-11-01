import hashlib
import json

from tools.data.question_controller_v2_admission import admit_question


def base_row():
    return {
        "id": "q1",
        "fact_revision_sha256": "e" * 64,
        "gate_results": {"source": True, "unit": True, "labels": True,
                         "pair384": True, "split_witness": True,
                         "protected_scope": True, "controller_admission": False},
        "source_valid": True,
        "gate_valid": True,
        "train_admitted": False,
        "disposition": "BLOCKED",
        "blockers": ["awaiting_controller_publication"],
        "candidates": [{
            "label": "positive", "chunk_id": "DOC::article::chunk",
            "canonical_family": "DOC::article", "source_group_id": "sg::doc",
        "fact_revision_sha256": "e" * 64,
            "source_revision_sha256": "a" * 64,
        }],
    }


def witness():
    row = {"chunk_id": "DOC::article::chunk", "canonical_family": "DOC::article",
           "source_group_id": "sg::doc", "split": "train", "train_admitted": True,
           "component_id": "component::doc", "question_id": "q1",
           "fact_revision_sha256": "e" * 64}
    row["witness_sha256"] = hashlib.sha256(
        json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return row


def protected():
    return {"source_group_id": "sg::doc", "component_id": "component::doc",
            "protected_scope_clear": True, "registry_checks": ["gold_family_registry", "source_block_registry"],
            "registry_hashes": {"gold_family_registry": "c" * 64, "source_block_registry": "d" * 64}}


def relation():
    return {"component::doc": {"component_id": "component::doc", "source_group_id": "sg::doc",
                               "split": "train", "revision": "component-r1"}}


def test_admission_requires_exact_witness_not_parent_boolean():
    row = base_row()
    result = admit_question(row, split_index={}, relation_registry={}, protected_registry={})
    assert result["gate_results"]["split_witness"] is False
    assert result["gate_results"]["protected_scope"] is False
    assert result["train_admitted"] is False
    assert result["disposition"] == "BLOCKED"


def test_exact_train_witness_and_both_protected_registries_clear_gate():
    row = base_row()
    result = admit_question(row, split_index={"q1::DOC::article::chunk": witness()},
                            relation_registry=relation(), protected_registry={"sg::doc": protected()})
    assert result["gate_results"]["split_witness"] is True
    assert result["gate_results"]["protected_scope"] is True
    assert result["gate_results"]["controller_admission"] is False
    assert result["gate_valid"] is True
    assert result["train_admitted"] is False
    assert result["disposition"] == "BLOCKED"
    assert result["blockers"] == ["awaiting_controller_publication"]


def test_protected_overlap_blocks_even_with_train_witness():
    row = base_row()
    evidence = protected() | {"protected_scope_clear": False, "overlap": ["gold-family"]}
    result = admit_question(row, split_index={"q1::DOC::article::chunk": witness()},
                            relation_registry=relation(), protected_registry={"sg::doc": evidence})
    assert result["gate_results"]["split_witness"] is True
    assert result["gate_results"]["protected_scope"] is False
    assert "protected_scope_overlap" in result["blockers"]
