from scripts.replace_markdown_tables_with_semantic_refs import replace_tables


def test_verified_table_is_replaced_once_per_contiguous_block() -> None:
    text = "<!-- tc_page: 3 method: ocr -->\n| A | B |\n|---|---|\n| 1 | 2 |\nAfter\n"
    result, blocks, lines = replace_tables(text, {3})
    assert blocks == 1 and lines == 3
    assert "dữ kiện semantic đã kiểm chứng" in result
    assert "| A |" not in result
