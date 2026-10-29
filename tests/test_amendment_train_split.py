import hashlib
import json
from pathlib import Path

from tools.data.amendment_train_split import audit_split, audit_split_files


def test_clean_family_assignments_pass():
    rows = [
        {"chunk_id": "a", "canonical_family": "f1", "component_id": "c1", "split": "train", "train_admitted": False},
        {"chunk_id": "b", "canonical_family": "f2", "component_id": "c2", "split": "validation", "train_admitted": False},
        {"chunk_id": "c", "canonical_family": "f3", "component_id": "c3", "split": "test", "train_admitted": False},
        {"chunk_id": "d", "canonical_family": "f4", "component_id": "c4", "split": "gold_blocked", "train_admitted": False},
    ]
    components = [
        {"component_id": "c1", "families": ["f1"], "split": "train", "gold_members": []},
        {"component_id": "c2", "families": ["f2"], "split": "validation", "gold_members": []},
        {"component_id": "c3", "families": ["f3"], "split": "test", "gold_members": []},
        {"component_id": "c4", "families": ["f4"], "split": "gold_blocked", "gold_members": ["f4"]},
    ]
    result = audit_split(rows, components)
    assert result["gate"] == "PASS_SPLIT_ISOLATION"
    assert result["gold_train_overlap"] == 0


def test_gold_family_in_train_fails_closed():
    rows = [{"chunk_id": "a", "canonical_family": "f1", "component_id": "c1", "split": "train", "train_admitted": False}]
    components = [{"component_id": "c1", "families": ["f1"], "split": "train", "gold_members": ["f1"]}]
    result = audit_split(rows, components)
    assert result["gate"] == "STOP_NOT_MET_SPLIT_ISOLATION"
    assert result["gold_train_overlap"] == 1


def test_component_cannot_span_train_and_heldout():
    rows = [
        {"chunk_id": "a", "canonical_family": "f1", "component_id": "c1", "split": "train", "train_admitted": False},
        {"chunk_id": "b", "canonical_family": "f2", "component_id": "c1", "split": "test", "train_admitted": False},
    ]
    components = [{"component_id": "c1", "families": ["f1", "f2"], "split": "train", "gold_members": []}]
    result = audit_split(rows, components)
    assert result["gate"] == "STOP_NOT_MET_SPLIT_ISOLATION"
    assert result["test_train_overlap"] == 1


def test_train_family_must_be_assigned_to_component():
    rows = [{"chunk_id": "a", "canonical_family": "f1", "component_id": None, "split": "train", "train_admitted": False}]
    result = audit_split(rows, [])
    assert result["unassigned_train_families"] == 1
    assert result["gate"] == "STOP_NOT_MET_SPLIT_ISOLATION"


def test_string_false_is_not_valid_boolean():
    rows = [{"chunk_id": "a", "canonical_family": "f1", "component_id": "c1", "split": "train", "train_admitted": "false"}]
    components = [{"component_id": "c1", "families": ["f1"], "split": "train", "gold_members": []}]
    assert audit_split(rows, components)["gate"] == "ERROR_INTEGRITY"


def test_noncanonical_exclusion_does_not_count_as_unassigned_train():
    rows = [{"chunk_id": "a", "canonical_family": None, "component_id": None,
             "split": "excluded_noncanonical", "train_admitted": False}]
    result = audit_split(rows, [])
    assert result["gate"] == "PASS_SPLIT_ISOLATION"


def test_file_hash_drift_is_integrity_error(tmp_path: Path):
    decisions = tmp_path / "split.json"
    components = tmp_path / "components.json"
    decisions.write_text("[]", encoding="utf-8")
    components.write_text("[]", encoding="utf-8")
    result = audit_split_files(
        {"path": str(decisions), "sha256": "0" * 64},
        {"path": str(components), "sha256": hashlib.sha256(components.read_bytes()).hexdigest()},
        root=tmp_path,
    )
    assert result["gate"] == "ERROR_INTEGRITY"
