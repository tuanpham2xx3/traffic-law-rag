from tools.data.verify_train432_replacement_allocation import verify
from tools.data.build_train432_replacement_allocation import component_assignment
import pytest


def test_frozen_allocation_is_exactly_8_validation_6_test_and_regression_only():
    result = verify()
    assert result["gate"] == "PASS_FROZEN_REPLACEMENT_ALLOCATION"
    assert result["validation_replacements"] == 8
    assert result["test_replacements"] == 6
    assert result["regression_only_rows"] == 14
    assert result["component_conflicts"] == 0
    assert result["training_authorized"] is False
    assert result["errors"] == []


def test_allocator_checks_retained_rows_in_addition_to_replacement_rows():
    scopes = ([{"scope_id": f"a{i}", "component_id": "a", "split": "test"} for i in range(8)]
              + [{"scope_id": f"b{i}", "component_id": "b", "split": "validation"} for i in range(6)])
    retained = [{"id": "old", "split": "validation", "evidence_scope_ids": ["old-a"]}]
    slots = [{"scope_id": "old-a", "component_id": "a"}]
    assignment, witnesses = component_assignment(scopes, retained, slots)
    assert assignment == {"a": "validation", "b": "test"}
    assert witnesses[0]["component_ids"] == ["a"]
    retained[0]["split"] = "test"
    with pytest.raises(ValueError, match="no_8_6_allocation"):
        component_assignment(scopes, retained, slots)
