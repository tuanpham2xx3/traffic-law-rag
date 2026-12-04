from tools.data.all33_answer_units import extract_source


def source():
    return {"source_id": "LAW-P1", "instrument_id": "LAW", "markdown_path": "LAW.md", "markdown_sha256": "hash", "pdf_bindings": []}


def test_points_keep_clause_context_and_exact_offsets():
    text = "<!-- tc_page: 2 method: test -->\n## Điều 1. Quy tắc\n1. Khi có điều kiện sau:\na) Người lái xe phải làm việc này.\nb) Người lái xe phải làm việc khác.\n"
    rows = extract_source(source(), text)
    point = next(row for row in rows if row["point"] == "a")
    assert point["article"] == "1" and point["clause"] == "1"
    assert "Khi có điều kiện" in point["inherited_clause_context"]
    assert point["raw_quote"] == text[point["char_start"]:point["char_end"]]
    assert point["physical_pages"] == [2]


def test_appendix_never_inherits_last_article():
    text = "<!-- tc_page: 1 -->\n## Điều 1. Quy định\n1. Cơ quan phải thực hiện đầy đủ các việc.\nPHỤ LỤC II\n1. Họ tên: ..............\n"
    rows = extract_source(source(), text)
    last = rows[-1]
    assert last["article"] is None
    assert last["appendix"] == "II"
    assert last["disposition"] == "quarantined"


def test_inline_reference_is_not_a_heading_and_table_is_quarantined():
    text = "<!-- tc_page: 1 -->\n## Điều 1. Quy định\nĐiều 2, Điều 3 được áp dụng theo quy định này.\n| Loại xe | Mức |\n| Ô tô | 100 |\n"
    rows = extract_source(source(), text)
    assert all(row["article"] in (None, "1") for row in rows)
    assert rows[-1]["type"] == "unverified_table_fact"
    assert rows[-1]["disposition"] == "quarantined"


def test_nonmonotonic_headings_fail_closed():
    text = "<!-- tc_page: 1 -->\n## Điều 2. Quy định\n1. Người lái xe thực hiện việc này.\n## Điều 1. Quy định\n1. Người lái xe thực hiện việc khác.\n"
    rows = extract_source(source(), text)
    assert not any(row["disposition"] == "eligible" for row in rows)


def test_mixed_plain_and_markdown_headings_preserve_all_articles():
    text = "<!-- tc_page: 1 -->\nĐiều 1. Quy định\n1. Người lái xe phải thực hiện việc này.\n## Điều 2. Quy định\n1. Người lái xe phải thực hiện việc khác.\n"
    rows = extract_source(source(), text)
    assert {row["article"] for row in rows if row["disposition"] == "eligible"} == {"1", "2"}


def test_quoted_amendment_clause_keeps_full_multiline_leadin():
    text = "<!-- tc_page: 1 -->\nĐiều 1. Sửa đổi khoản 2 Điều 9\n“2. Cơ quan có trách nhiệm thực hiện\nnhững công việc sau đây:\na) Cung cấp dữ liệu cho đơn vị có thẩm quyền.\n"
    rows = extract_source(source(), text)
    point = next(row for row in rows if row["point"] == "a")
    assert point["clause"] == "2"
    assert "những công việc sau đây:" in point["inherited_clause_context"]


def test_unnumbered_fee_schedule_and_form_close_last_article():
    for caption in ("BIỂU GIÁ DỊCH VỤ", "# Mẫu số 05"):
        text = f"<!-- tc_page: 1 -->\nĐiều 4. Tổ chức thực hiện\n1. Cơ quan thực hiện quy định tại văn bản này.\n{caption}\n1. Nội dung bên trong phần đính kèm.\n"
        rows = extract_source(source(), text)
        assert rows[-1]["article"] is None
        assert rows[-1]["disposition"] == "quarantined"


def test_list_leadin_is_context_not_independent_answer_slot():
    text = "<!-- tc_page: 1 -->\nĐiều 1. Quy định chung\n1. Cơ quan có những nhiệm vụ sau đây:\na) Cung cấp thông tin cho cơ quan có thẩm quyền.\n"
    rows = extract_source(source(), text)
    lead = next(row for row in rows if row["quote"].startswith("1."))
    point = next(row for row in rows if row["point"] == "a")
    assert lead["disposition"] == "excluded"
    assert point["inherited_clause_context"] == lead["quote"]


def test_wrapped_appendix_reference_does_not_start_appendix_or_drop_later_articles():
    text = "<!-- tc_page: 1 -->\nĐiều 1. Thiết bị phát tín hiệu\n1. Yêu cầu kỹ thuật được quy định như sau:\na) Cờ hiệu thực hiện theo quy định tại\nPhụ lục I kèm theo Nghị định này.\nĐiều 2. Quy định khác\n1. Cơ quan phải thực hiện nhiệm vụ này.\n"
    rows = extract_source(source(), text)
    assert not any(row["appendix"] for row in rows)
    point = next(row for row in rows if row["point"] == "a")
    assert "Phụ lục I kèm theo Nghị định này." in point["quote"]
    assert any(row["article"] == "2" and row["disposition"] == "eligible" for row in rows)


def test_wrapped_form_reference_is_not_a_template_heading():
    text = "<!-- tc_page: 1 -->\nĐiều 1. Trách nhiệm\n1. Cơ quan nộp hồ sơ theo\nMẫu số 02 ban hành kèm theo văn bản này.\nĐiều 2. Quy định khác\n1. Người lái xe phải thực hiện nhiệm vụ này.\n"
    rows = extract_source(source(), text)
    assert not any(row["appendix"] for row in rows)
    assert any(row["article"] == "2" for row in rows)
