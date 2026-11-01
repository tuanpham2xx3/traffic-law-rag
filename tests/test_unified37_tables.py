import hashlib

from tools.data.unified37_tables import extract_tables, render_table_units


def source(text):
    return {"doc_id": "D-PART2", "part_id": "PART2", "markdown_sha256": hashlib.sha256(text.encode()).hexdigest()}


def table(body, context="Unit: dong/vehicle"):
    text = "# Fees\n<!-- tc_page: 3 -->\n" + context + "\n" + body
    return extract_tables(text, source(text))[0]


def test_numeric_context_and_physical_page_preserved():
    t = table("| Vehicle | Price |\n| --- | --- |\n| Car | 100 |\n")
    u = render_table_units(t)[0]
    assert all(x in u["statement"] for x in ("Fees", "Car", "Price", "100", "dong/vehicle"))
    assert u["source"]["part_id"] == "PART2" and u["page"] == 3
    assert not u["semantic_admitted"]  # no current PDF verification


def test_missing_or_ambiguous_unit_blocks():
    body = "| Vehicle | Price |\n| --- | --- |\n| Car | 100 |"
    assert "unit_missing" in table(body, "")["blocked_reasons"]
    assert "unit_ambiguous" in table(body, "Unit: dong\nUnit: kg")["blocked_reasons"]


def test_blank_is_not_zero_and_merged_cells_not_inherited():
    t = table("| Vehicle | Price |\n| --- | --- |\n| Car | |\n| | 100 |")
    assert "empty_cells_unresolved" in t["blocked_reasons"]
    assert t["raw_cells"][2][1] == " "
    assert all("0 dong" not in u["statement"] for u in render_table_units(t))


def test_duplicate_header_removed_but_raw_unchanged():
    body = "| Vehicle | Price |\n| --- | --- |\n| Car | 100 |\n| Vehicle | Price |\n| Bike | 50 |"
    t = table(body)
    assert t["raw_table"] == body
    assert len(render_table_units(t)) == 2
    assert t["repeated_header_rows"] == [3]


def test_multilevel_header_not_forward_filled():
    t = table("| Vehicle | Region | |\n| | I | II |\n| --- | --- | --- |\n| Car | 100 | 50 |")
    assert "multirow_header_unresolved" in t["blocked_reasons"]
    assert not any(u["semantic_admitted"] for u in render_table_units(t))


def test_form_is_schema_only_even_with_digits():
    t = table("| Name | Birth year |\n| --- | --- |\n| ........ | 2020 |", "Form: application")
    units = render_table_units(t)
    assert len(units) == 1 and units[0]["kind"] == "form_schema"
    assert "2020" not in units[0]["statement"]


def test_hash_mismatch_rejected():
    import pytest
    with pytest.raises(ValueError, match="hash"):
        extract_tables("text", {"markdown_sha256": "wrong"})


def test_notes_and_article_dependencies_are_preserved_but_not_resolved():
    t = table("| Vehicle | Price |\n| --- | --- |\n| Car | 100 |\n\nNote: see Article 4 for regions.\n# Next table")
    assert "Article 4" in render_table_units(t)[0]["statement"]
    assert "Next table" not in t["notes"]
    assert "external_context_dependency_unresolved" in t["blocked_reasons"]


def test_source_slice_preserves_crlf_bytes():
    text = "# Fees\r\n<!-- tc_page: 1 -->\r\nUnit: dong\r\n| A | B |\r\n| --- | --- |\r\n| car | 1 |\r\n"
    t = extract_tables(text, source(text))[0]
    assert bytes.fromhex(t["raw_source_slice_utf8_hex"]).endswith(b"\r\n")


def test_historical_caption_unit_ambiguity_not_promoted():
    from tools.data.unified37_tables import inherited_disposition
    record = {"doc_id": "D", "caption": "Biểu 3b và Biểu 4", "notes": "Đơn vị tính: kg. Đơn vị tính: đồng."}
    reasons = inherited_disposition(record, {"D"})
    assert "inherited_caption_multiple_table_contexts" in reasons
    assert "inherited_notes_multiple_unit_contexts" in reasons
