from scripts.remap_gold_to_corpus import remap_value, validate_remap


def test_remaps_chunk_ids_recursively_without_touching_text():
    raw = {"cases": [{"question": "keep OLD in prose", "relevant_chunk_ids": ["OLD"], "facts": [{"supported_by": ["OLD"]}]}]}

    updated = remap_value(raw, {"OLD": "NEW"})

    assert updated["cases"][0]["question"] == "keep OLD in prose"
    assert updated["cases"][0]["relevant_chunk_ids"] == ["NEW"]
    assert updated["cases"][0]["facts"][0]["supported_by"] == ["NEW"]


def test_remap_requires_old_missing_and_new_present():
    assert validate_remap({"A", "NEW"}, {"OLD": "NEW"}) == []
    assert validate_remap({"OLD", "NEW"}, {"OLD": "NEW"}) == ["old_id_still_exists:OLD"]
