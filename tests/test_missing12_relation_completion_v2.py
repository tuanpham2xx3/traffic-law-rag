import pytest

from tools.data.missing12_relation_completion_v2 import exact_partition, operative_items


def test_partition_covers_preamble_root_and_trailing_form_characters_once():
    text = "PREAMBLE\r\nROOT\r\nFORM"
    parts = exact_partition(text, [10, 16])
    assert "".join(quote for _, _, quote in parts) == text
    assert all(left[1] == right[0] for left, right in zip(parts, parts[1:]))


def test_partition_rejects_outside_source_boundary():
    with pytest.raises(ValueError, match="invalid_partition_boundary"):
        exact_partition("abc", [4])


def test_operative_partition_excludes_quoted_target_numbering():
    source = "1. Sửa đổi điều sau:\r\n“8. Nội dung mới”;\r\n2. Bãi bỏ khoản 3.\r\n"
    parts = operative_items(source, [1, 2])
    assert [item[0] for item in parts] == [1, 2]
    assert "“8." in source[parts[0][1]:parts[0][2]]


def test_missing_extra_or_duplicate_operative_item_fails_closed():
    with pytest.raises(ValueError, match="operative_item_set_mismatch"):
        operative_items("1. Thay thế điều 2.\n3. Bổ sung điều 5.", [1, 2])


def test_v2_stage_contains_actual_utf8_and_all_old_aliases():
    from pathlib import Path
    from tools.data.all33_answer_units import load_jsonl
    from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

    stage = Path("reports/missing12-relation-completion-v2")
    assert _verify_stage_manifest(stage) == []
    items = load_jsonl(stage / "reviewed-operative-item-obligations.jsonl")
    assert len(items) == 23
    assert all("?" not in row["exact_quote"][:30] for row in items)
    assert len(load_jsonl(stage / "carried-semantic-alias-receipts.jsonl")) == 5
    assert all(not row["authoring_authorized"] for row in items)
