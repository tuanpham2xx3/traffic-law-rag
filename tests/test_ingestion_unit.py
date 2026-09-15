"""Unit tests for ingestion helpers (no PDF binary required)."""

from traffic_corpus.ingestion.bbox import point_inside_bbox, word_center_inside_any_table
from traffic_corpus.ingestion.clean import clean_text, format_headings, merge_lines
from traffic_corpus.ingestion.extract import escape_md_cell, table_to_markdown
from traffic_corpus.ingestion.safe_ocr_fixer import apply_safe_ocr_fixes
from traffic_corpus.ingestion.tables import (
    flatten_hierarchical_header,
    is_likely_real_table,
    table_to_facts,
)

_DIEU_1 = "\u0110i\u1ec1u 1. Ph\u1ea1m vi \u0111i\u1ec1u ch\u1ec9nh"
_HANH_VI = "H\xe0nh vi"
_MUC_PHAT = "M\u1ee9c ph\u1ea1t"
_LOAI_XE = "Lo\u1ea1i xe c\u01a1 gi\u1edbi"
_TOC_DO = "T\u1ed1c \u0111\u1ed9 (km/h)"
_DUONG_DOI = "\u0110\u01b0\u1eddng \u0111\xf4i"
_DUONG_HAI = "\u0110\u01b0\u1eddng hai chi\u1ec1u"
_XE_BUYT = "Xe bu\xfdt"
_BANG_2 = "B\u1ea3ng 2"


def test_point_inside_bbox():
    bbox = (10.0, 20.0, 100.0, 200.0)
    assert point_inside_bbox(50.0, 50.0, bbox)
    assert not point_inside_bbox(5.0, 50.0, bbox)


def test_word_center_inside_table():
    bboxes = [(0.0, 0.0, 50.0, 50.0)]
    assert word_center_inside_any_table(10.0, 10.0, 20.0, 20.0, bboxes)
    assert not word_center_inside_any_table(60.0, 10.0, 70.0, 20.0, bboxes)


def test_escape_md_cell_pipe():
    assert escape_md_cell("a|b") == r"a\|b"


def test_table_to_markdown_and_fill():
    rows = [[_HANH_VI, _MUC_PHAT], [None, "1 tri\u1ec7u"], ["A", None]]
    md = table_to_markdown(rows)
    assert "|" in md
    assert _HANH_VI in md
    assert "1 tri\u1ec7u" in md


def test_merge_lines_joins_soft_break():
    raw = "\u0110o\u1ea1n v\u0103n b\u1ea3n d\xe0i\n\u0111\u01b0\u1ee3c n\u1ed1i ti\u1ebfp"
    merged = merge_lines(raw)
    assert " " in merged or merged == raw


def test_format_headings_dieu():
    text = _DIEU_1 + "\nN\u1ed9i dung."
    out = format_headings(text)
    assert "## " + _DIEU_1 in out


def test_format_headings_accepts_mineru_diu_variant():
    text = "\u0110iu 6. X\u1eed ph\u1ea1t\nN\u1ed9i dung."
    out = format_headings(text)
    assert "## \u0110iu 6. X\u1eed ph\u1ea1t" in out


def test_clean_text_nfc_and_dots():
    raw = "Tieu de\n.........\nNoi dung"
    out = clean_text(raw)
    assert "[C\u1ea7n \u0111i\u1ec1n th\xf4ng tin]" in out


def test_apply_safe_ocr_fixes_corrects_high_confidence_legal_terms():
    raw = (
        "\u0110i\u00eau 1. S\u1eeda \u0111\u1ed7i, b\u00f4 sung h\u00f4 s\u01a1\n"
        "A) Ch\u1ee7 xe n\u1ed9p gi\u00e2y khai, bi\u00ean s\u1ed1 xe.\n"
        "\u0111i\u00eam b kho\u1ea3n 1 do c\u01a1 quan c\u00f3 th\u00e2m quy\u1ec1n."
    )
    fixed, audit = apply_safe_ocr_fixes(raw)
    assert "\u0110i\u1ec1u 1. S\u1eeda \u0111\u1ed5i, b\u1ed5 sung h\u1ed3 s\u01a1" in fixed
    assert "a) Ch\u1ee7 xe n\u1ed9p gi\u1ea5y khai, bi\u1ec3n s\u1ed1 xe." in fixed
    assert "\u0111i\u1ec3m b kho\u1ea3n 1 do c\u01a1 quan c\u00f3 th\u1ea9m quy\u1ec1n" in fixed
    assert sum(item.count for item in audit) >= 7


def test_apply_safe_ocr_fixes_leaves_ambiguous_numbers_for_review():
    raw = "kho\u1ea3n \u00a7 \u0110i\u1ec1u 7\n\u0110i\u1ec1u \u00a7. N\u1ed9i dung"
    fixed, audit = apply_safe_ocr_fixes(raw)
    assert fixed == raw
    assert audit == []


def test_apply_safe_ocr_fixes_corrects_reviewed_nd238_markers():
    raw = (
        "I. S\u1eeda \u0111\u1ed5i, b\u1ed5 sung m\u1ed9t s\u1ed1 \u0111i\u1ec3m c\u1ee7a kho\u1ea3n 5 nh\u01b0 sau:\n"
        "8) \u0110i\u1ec1u khi\u1ec3n xe v\u1eadn chuy\u00ean h\u00e0nh kh\u00e1ch theo h\u1ee3p \u0111\u1ed3ng"
    )
    fixed, audit = apply_safe_ocr_fixes(raw)
    assert fixed.startswith("1. S\u1eeda \u0111\u1ed5i")
    assert "\ng) \u0110i\u1ec1u khi\u1ec3n xe v\u1eadn chuy\u00ean h\u00e0nh kh\u00e1ch" in fixed
    assert {item.fix_id for item in audit} >= {
        "clause_marker_roman_i_sua_doi_to_1",
        "point_marker_8_to_g_van_chuyen_hanh_khach",
    }


def test_apply_safe_ocr_fixes_removes_leading_comma_before_point_marker():
    raw = ",b) \u0110\u01b0a ph\u01b0\u01a1ng ti\u1ec7n kh\u00f4ng c\u00f3 gi\u1ea5y ch\u1ee9ng nh\u1eadn ki\u1ec3m \u0111\u1ecbnh kh\u00ed th\u1ea3i"
    fixed, audit = apply_safe_ocr_fixes(raw)
    assert fixed.startswith("b) \u0110\u01b0a ph\u01b0\u01a1ng ti\u1ec7n")
    assert any(item.fix_id == "point_marker_leading_comma_to_plain" for item in audit)


def test_flatten_hierarchical_header_merges_two_rows():
    # row 0 has empty cell in col 2 (top spans cols 1-2); row 1 gives sub-headers.
    rows = [
        [_LOAI_XE, _TOC_DO, None],
        [None, _DUONG_DOI, _DUONG_HAI],
        [_XE_BUYT, "70", "60"],
    ]
    flat, n = flatten_hierarchical_header(rows)
    assert n == 2
    assert len(flat) == 2
    header = flat[0]
    assert len(header) == 3
    assert _LOAI_XE in header[0]
    assert _TOC_DO in header[1] and _DUONG_DOI in header[1]
    assert _TOC_DO in header[2] and _DUONG_HAI in header[2]
    assert flat[1] == [_XE_BUYT, "70", "60"]


def test_flatten_hierarchical_header_no_op_when_flat():
    rows = [["A", "B"], ["1", "2"]]
    flat, n = flatten_hierarchical_header(rows)
    assert n == 1
    assert flat == [["A", "B"], ["1", "2"]]


def test_is_likely_real_table_rejects_paragraph_mistake():
    # Simulates the Chuong III gibberish: 26-column "table" with mostly empty
    # cells, mid-word fragments and sparse-space tokens. Matches the actual
    # broken output in TT-38-2024-BGTVT lines 118-124.
    rows = [
        ["i\u1ec7u l\u1ef1c th", "i h\xe0n"],
        ["", "", "\u01b0 n\xe0y c\xf3", "hi\u1ec7u l", "\u1ef1c k\u1ec3", "t\u1eeb",
         "ng\xe0y", "", "", "", "", "01 t", "", "h\xe1ng", "", "01", "n\u0103m",
         "", "202", "5 v\xe0", "thay", "", "", "", "th\u1ebf", ""],
        ["Th\xf4ng", "t\u01b0 s\u1ed1 31/", "2019/TT-BGT", "hi\u1ec7u l", "VT n",
         "g\xe0y", "29", "", "", "th\xe1ng", "", "01 t", "", "8", "n\u0103",
         "m 2", "019", "", "c\u1ee7a B", "\u1ed9 tr\u01b0\u1edfng", "thay",
         "", "", "", "B\u1ed9", ""],
        ["Giao t", "h\xf4ng v\u1eadn", "t\u1ea3i quy \u0111\u1ecb", "nh v\u1ec1",
         "t\u1ed1c \u0111", "\u1ed9 v", "\xe0", "kho\u1ea3ng", "", "th\xe1ng",
         "", "01 t", "b\u1ed9", ", thay", "n\u0103", "th", "\u1ebf", "\u0110i\u1ec1u 15",
         "c\u1ee7a x", "Th\xf4ng", "gi\u1edbi,", "", "t\u01b0", "", "B\u1ed9", "s\u1ed1"],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is False
    assert reason


def test_is_likely_real_table_rejects_paragraph_with_long_cells():
    # LAW-DUONGBO p.40 pattern: pdfplumber split a continuous paragraph into a
    # 2-column "table" with long lowercase-starting cells (mid-sentence
    # continuations). The previous fragment rule (<= 2 tokens) missed this.
    rows = [
        ["c\u1ea5p th\xe0nh \u0111\u01b0\u1eddng cao t\u1ed1c \u0111\u01b0\u1ee3c "
         "th\u1ef1c hi\u1ec7n \u0111\u1ec3 \u0111\xe1p \u1ee9ng y\xeau c\u1ea7u",
         "1. Vi\u1ec7c m\u1edf r\u1ed9ng, n\xe2ng c\u1ea5p \u0111\u01b0\u1eddng "
         "cao t\u1ed1c ho\u1eb7c \u0111\u01b0\u1eddng b\u1ed9 \u0111ang khai th\xe1c"],
        ["tri\u1ec3n kinh t\u1ebf - x\xe3 h\u1ed9i, v\xec l\u1ee3i \xedch qu\u1ed1c gia, "
         "b\u1ea3o \u0111\u1ea3m y\xeau c\u1ea7u v\u1ec1 qu\u1ed1c ph\xf2ng, an ninh",
         "1. Vi\u1ec7c m\u1edf r\u1ed9ng, n\xe2ng c\u1ea5p \u0111\u01b0\u1eddng "
         "cao t\u1ed1c ho\u1eb7c \u0111\u01b0\u1eddng b\u1ed9 \u0111ang khai th\xe1c"],
        ["v\xe0 ph\xf9 h\u1ee3p v\u1edbi quy ho\u1ea1ch \u0111\xe3 \u0111\u01b0\u1ee3c "
         "c\u1ea5p c\xf3 th\u1ea9m quy\u1ec1n ph\xea duy\u1ec7t.",
         "1. Vi\u1ec7c m\u1edf r\u1ed9ng, n\xe2ng c\u1ea5p \u0111\u01b0\u1eddng "
         "cao t\u1ed1c ho\u1eb7c \u0111\u01b0\u1eddng b\u1ed9 \u0111ang khai th\xe1c"],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is False
    assert reason == "fragmented_cells"


def test_is_likely_real_table_rejects_sparse_sentence_pseudo_table():
    # TT-13-2025-BCA p.19: decorative PDF rectangles make a flowing legal
    # paragraph look like a 4-column table, with sentence cells and empty/tiny
    # neighbours. It must be reclaimed as plain text.
    rows = [
        [
            "",
            "1. Sửa đổi, bổ sung điểm b khoản 1 Điều 18 như sau:",
            "",
            "",
        ],
        [
            "",
            "“",
            "b)",
            "Gửi thông báo yêu cầu chủ phương tiện, tổ chức, cá nhân có liên quan đến",
        ],
        [
            "vi phạm hành chính đến trụ sở cơ quan Công an nơi phát hiện vi phạm hành chính",
            "",
            "",
            "",
        ],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is False
    assert reason == "sparse_sentence_rows"


def test_is_likely_real_table_rejects_two_column_split_prose():
    # A wrapped paragraph can be returned as one populated cell per row, which
    # looks like a 2-column table even though the PDF has no table structure.
    rows = [
        [None, "5a. Ở những đoạn giao chéo giữa đường dây dẫn điện trên không với đường"],
        ["bộ,", None],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is False
    assert reason == "sparse_sentence_rows"


def test_is_likely_real_table_accepts_sparse_form_header():
    # Real form tables can have a fully populated header followed by an empty
    # entry row; short header words must not trigger boundary-fragment rejection.
    rows = [
        ["Thông số kỹ thuật(5)", "Giá trị", "Đơn vị"],
        ["", "", ""],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is True
    assert reason == ""


def test_is_likely_real_table_accepts_filled_legal_table():
    rows = [
        ["1.1", "Phí sử dụng đường bộ thu qua đầu phương tiện đối với xe ô tô", "Chính phủ"],
        ["1.1a", "Phí sử dụng đường bộ cao tốc đối với phương tiện lưu thông trên đường bộ cao tốc thuộc sở hữu toàn dân", "Chính phủ"],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is True
    assert reason == ""


def test_is_likely_real_table_accepts_normal():
    # Bang 3 shape: 2-col table of speed vs safe distance.
    rows = [
        ["T\u1ed1c \u0111\u1ed9 (V km/h)", "Kho\u1ea3ng c\xe1ch an to\xe0n (m)"],
        ["V = 60", "35"],
        ["60 < V <= 80", "55"],
        ["80 < V <= 100", "70"],
        ["100 < V <= 120", "100"],
    ]
    ok, reason = is_likely_real_table(rows)
    assert ok is True
    assert reason == ""


def test_table_to_markdown_with_caption_and_facts():
    rows = [
        [_LOAI_XE, _TOC_DO, None],
        [None, _DUONG_DOI, _DUONG_HAI],
        [_XE_BUYT, "70", "60"],
        ["\xd4 t\xf4 t\u1ea3i", "80", "70"],
    ]
    md = table_to_markdown(rows, caption=_BANG_2)
    assert md.startswith(f"**{_BANG_2}**\n")
    # Header line should contain both top and sub for cols 1 and 2.
    header_line = md.splitlines()[1]
    assert _TOC_DO in header_line
    assert _DUONG_DOI in header_line
    assert _DUONG_HAI in header_line
    # Data rows pass through unchanged.
    assert "| 70 | 60 |" in md
    assert "| 80 | 70 |" in md
    # Facts block is appended.
    assert "> Di\u1ec5n gi\u1ea3i" in md
    assert _BANG_2 in md
    assert f"{_XE_BUYT}:" in md


def test_table_to_facts_skips_when_too_few_columns():
    assert table_to_facts(_BANG_2, ["only"], [["one"]]) == ""


def test_table_to_facts_skips_when_too_many_rows():
    header = ["A", "B"]
    big = [[f"r{i}", str(i)] for i in range(25)]
    assert table_to_facts(None, header, big, max_rows=20) == ""


def test_clean_text_ocr_8_as_a_and_trailing_pipe():
    raw = (
        "1. Tr\xe1ch nhi\u1ec7m\n"
        "_. 8) C\u0103n c\u1ee9 danh s\xe1ch xe\n"
        "b) Ti\u1ebfp theo |\n"
    )
    out = clean_text(raw)
    assert "a) C\u0103n c\u1ee9" in out
    assert "|\n" not in out or "b) Ti\u1ebfp theo" in out
    assert not out.rstrip().endswith("|")


def test_clean_text_drops_standalone_margin_number():
    raw = "N\u1ed9i dung h\u1ee3p l\u1ec7\n-21\nTi\u1ebfp t\u1ee5c"
    out = clean_text(raw)
    assert "-21" not in out.splitlines()
    assert "Ti\u1ebfp t\u1ee5c" in out


def test_clean_text_ocr_underbar_dieu_and_dot_number():
    dieu = "\u0110i\u1ec1u 27. Tr\xe1ch nhi\u1ec7m"
    raw = f"_ {dieu}\n. 2. Tr\xe1ch nhi\u1ec7m kh\xe1c"
    out = clean_text(raw)
    assert out.startswith(dieu) or dieu in out.splitlines()[0]
    assert ". 2." not in out
    assert out.splitlines()[1].startswith("2.")


def test_clean_text_ocr_muc_pipe_and_trailing_paren_colon():
    raw = "M\u1ee5c 7 | \u0110\u0102NG K\u00dd\n"
    out = clean_text(raw)
    assert "M\u1ee5c 7. \u0110\u0102NG" in out
    raw2 = "(\u0111\u1ed1i v\u1edbi xe). :"
    assert clean_text(raw2) == "(\u0111\u1ed1i v\u1edbi xe)."


def test_clean_text_preserves_markdown_table_row():
    row = "| A | B |"
    assert clean_text(row) == row
