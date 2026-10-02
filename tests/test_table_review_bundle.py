from scripts.build_table_review_bundle import _cell, _display_fact_text, _render_semantic_rows, _review_rows


def test_review_render_normalizes_private_use_checkbox_glyph() -> None:
    assert _cell("Có / Không") == "[ ] Có / [ ] Không"


def test_review_fact_display_uses_colon_and_marks_empty_cells() -> None:
    assert _display_fact_text("Bảng: Tên=A; Mã=;") == "Bảng: Tên: A; Mã: [trống]"


def test_render_semantic_rows_labels_each_value_by_source_column() -> None:
    rows = [
        ["TT", "Loại phương tiện", "Chu kỳ đầu (1)", "Chu kỳ định kỳ (2)"],
        ["1", "Xe chở người", "36", ""],
        ["1.1", "Đến 07 năm", "---", "24"],
    ]

    rendered = _render_semantic_rows(
        ["TT", "Loại phương tiện", "Chu kỳ đầu (1)", "Chu kỳ định kỳ (2)"],
        rows,
    )

    text = "\n".join(rendered)
    assert "Hàng 1: TT=1; Loại phương tiện=Xe chở người; Chu kỳ đầu (1)=36; Chu kỳ định kỳ (2)=(trống trong bản gốc)" in text
    assert "Hàng 1.1: TT=1.1; Loại phương tiện=Đến 07 năm; Chu kỳ đầu (1)=không áp dụng (ký hiệu --- trong bản gốc); Chu kỳ định kỳ (2)=24" in text
    assert "Hàng layout/header" not in text


def test_render_semantic_rows_labels_section_rows_as_layout_groups() -> None:
    rendered = _render_semantic_rows(
        ["STT", "Nội dung", "Xe ô tô", "Rơ moóc"],
        [["a)", "Nhóm kỹ thuật", "", ""], ["1", "Mục 1", "x", "---"]],
    )

    text = "\n".join(rendered)
    assert "Dòng nhóm: STT=a); Nội dung=Nhóm kỹ thuật" in text
    assert "Hàng 1: STT=1; Nội dung=Mục 1" in text


def test_review_rows_splits_nested_xi_tec_subrows() -> None:
    manifest = {"doc_id": "TT-47-2024-BGTVT", "table_id": "TT-47-2024-BGTVT::p63-64::t1"}
    rows = [["10", "Xi téc Vỏ xi téc... Mối hàn giữa xi téc và chân đỡ", "x", "x"]]

    corrected = _review_rows(manifest, rows)

    assert corrected[0][0] == "10.1" and corrected[1][0] == "10.2"
    assert "Vỏ xi téc" in corrected[0][1]
    assert "Mối hàn" in corrected[1][1]
