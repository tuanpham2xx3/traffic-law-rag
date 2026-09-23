from scripts.promote_fee_table_facts import semantic_key


def test_semantic_key_ignores_cosmetic_subject_spacing() -> None:
    a = {"values": {"TT": "1", "Loại": "  Xe   ô tô ", "Mức giá": "570"}}
    b = {"values": {"TT": "9", "Loại": "xe ô tô", "Mức giá": "570"}}
    assert semantic_key(a) == semantic_key(b)
