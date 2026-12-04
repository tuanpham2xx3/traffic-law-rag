from tools.data.all33_split_v2 import assign_components


def components():
    return [{"component_id": f"c{i}", "families": [f"DOC::dieu_{i}"], "instruments": ["DOC"],
             "candidate_units": 1, "disposition": "candidate"} for i in range(100)]


def test_proposal_is_deterministic_and_old_training_never_enters_eval():
    old = [{"canonical_family": "DOC::dieu_4", "split": "train"}]
    first, _, audit = assign_components(components(), old)
    second, _, _ = assign_components(components(), old)
    assert first == second
    assert next(row for row in first if row["component_id"] == "c4")["split"] == "train"
    assert not audit["prior_training_family_eval_leaks"]
    assert audit["passed"] is False
    assert audit["split_frozen_for_authoring"] is False


def test_old_gold_becomes_exposed_regression_if_new_train_uses_it():
    rows = components()
    old = [{"canonical_family": row["families"][0], "split": "gold_blocked"} for row in rows]
    proposals, exposures, _ = assign_components(rows, old)
    train = {row["families"][0] for row in proposals if row["split"] == "train"}
    assert {row["family"] for row in exposures} == train
    assert all(row["old_evaluation_status_for_this_revision"] == "exposed_regression" for row in exposures)


def test_quarantined_component_is_never_allocated_to_train_or_eval():
    rows = components()
    rows[0]["disposition"] = "quarantined"
    proposed, _, _ = assign_components(rows, [])
    assert next(row for row in proposed if row["component_id"] == "c0")["split"] == "quarantine"
