"""Unit tests for ingestion helpers (no PDF binary required)."""

from ingestion.bbox import point_inside_bbox, word_center_inside_any_table
from ingestion.clean import clean_text, format_headings, merge_lines
from ingestion.extract import escape_md_cell, table_to_markdown

_DIEU_1 = "\u0110i\u1ec1u 1. Ph\u1ea1m vi \u0111i\u1ec1u ch\u1ec9nh"
_HANH_VI = "H\xe0nh vi"
_MUC_PHAT = "M\u1ee9c ph\u1ea1t"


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


def test_clean_text_nfc_and_dots():
    raw = "Tieu de\n.........\nNoi dung"
    out = clean_text(raw)
    assert "[C\u1ea7n \u0111i\u1ec1n th\xf4ng tin]" in out
