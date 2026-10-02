from traffic_corpus.ingestion.table_semantics import build_generic_semantic_facts, build_semantic_facts, stitch_table_pages


def test_stitch_table_pages_appends_continuation_and_drops_repeated_header():
    pages = [
        [["TT", "Hạng mục", "Nội dung", "Kết luận"], ["6", "Hệ thống lái", "Phần đầu", ""]],
        [["TT", "Hạng mục", "Nội dung", "Kết luận"], ["", "", "Phần tiếp", ""]],
    ]
    rows, operations = stitch_table_pages(pages)
    assert rows == [
        ["TT", "Hạng mục", "Nội dung", "Kết luận"],
        ["6", "Hệ thống lái", "Phần đầu Phần tiếp", ""],
    ]
    assert {item["action"] for item in operations} >= {"drop_repeated_header", "append_to_previous_row"}


def test_build_semantic_facts_keeps_blank_form_as_schema_fact():
    rows = [
        ["TT", "Hạng mục", "Nội dung", "Kết luận"],
        ["I. THÔNG SỐ", "", "", ""],
        ["2", "Thông số đặc trưng", "", ""],
    ]
    manifest, facts = build_semantic_facts(
        table_id="doc::p1::t1",
        doc_id="doc",
        pages=[1],
        caption="Biểu mẫu",
        rows=rows,
        semantic_headers=["TT", "Hạng mục", "Nội dung", "Kết luận"],
        context="Trong biểu mẫu:",
    )
    assert manifest["fact_count"] == 1
    assert facts[0].section == "I. THÔNG SỐ"
    assert "vùng biểu mẫu" in facts[0].fact_text
    assert facts[0].source_cells["Nội dung"] == ""


def test_visual_correction_is_explicit_and_raw_cell_is_retained():
    _, facts = build_semantic_facts(
        table_id="doc::p1::t1",
        doc_id="doc",
        pages=[1],
        caption="Bảng",
        rows=[["TT", "Hạng mục", "Nội dung", "Kết luận"], ["1", "Môi trường", "Đồi với xe", ""]],
        semantic_headers=["TT", "Hạng mục", "Nội dung", "Kết luận"],
        visual_corrections={"Đồi với": "Đối với"},
    )
    assert facts[0].source_cells["Nội dung"] == "Đối với xe"
    assert facts[0].raw_cells["Nội dung"] == "Đồi với xe"


def test_non_numeric_layout_rows_do_not_become_facts():
    _, facts = build_semantic_facts(
        table_id="doc::p1::t1",
        doc_id="doc",
        pages=[1],
        caption="Bảng",
        rows=[["TT", "Hạng mục", "Nội dung", "Kết luận"], ["ghi chú", "", "", ""]],
        semantic_headers=["TT", "Hạng mục", "Nội dung", "Kết luận"],
    )
    assert facts == []


def test_duplicate_row_numbers_get_stable_occurrence_suffixes():
    _, facts = build_generic_semantic_facts(
        table_id="doc::p1::t1",
        doc_id="doc",
        pages=[1],
        caption="Bảng",
        rows=[["TT", "Hạng mục", "Nội dung", "Kết luận"], ["1", "A", "x", ""], ["1", "B", "y", ""]],
        semantic_headers=["TT", "Hạng mục", "Nội dung", "Kết luận"],
    )
    assert facts[0].fact_id.endswith("::1")
    assert facts[1].fact_id.endswith("::1::n2")
