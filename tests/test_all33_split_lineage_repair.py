from tools.data.all33_split_lineage_repair import repair_split


def components():
    return [{"component_id": "a", "families": ["A::dieu_1"], "instruments": ["A"], "candidate_units": 1, "disposition": "candidate"},
            {"component_id": "b", "families": ["B::dieu_2"], "instruments": ["B"], "candidate_units": 1, "disposition": "candidate"}]


def test_baseline_negative_family_cannot_stay_in_new_test():
    proposed = [{"component_id": "a", "split": "test"}, {"component_id": "b", "split": "validation"}]
    metadata = [{"family": "A::dieu_1", "label": "negative", "location_status": "exact_chunk_family"}]
    _, split, audit = repair_split(components(), proposed, metadata, [])
    assert split[0]["split"] == "train"
    assert split[1]["split"] == "validation"
    assert audit["baseline_lineage_overlap_after_repair"] == []


def test_unlocated_history_protects_actual_instrument():
    proposed = [{"component_id": "a", "split": "test"}, {"component_id": "b", "split": "validation"}]
    metadata = [{"family": "B::unlocated_baseline_chunk", "location_status": "unlocated_chunk_requires_instrument_level_eval_protection"}]
    _, split, _ = repair_split(components(), proposed, metadata, [])
    assert next(row for row in split if "B::dieu_2" in row["families"])["split"] == "train"


def test_reviewed_alias_merges_whole_component_without_freezing_authoring():
    proposed = [{"component_id": "a", "split": "train"}, {"component_id": "b", "split": "test"}]
    merged, split, audit = repair_split(components(), proposed, [], [["A::dieu_1", "B::dieu_2"]])
    assert len(merged) == len(split) == 1
    assert split[0]["split"] == "train"
    assert audit["split_frozen_for_authoring"] is False
