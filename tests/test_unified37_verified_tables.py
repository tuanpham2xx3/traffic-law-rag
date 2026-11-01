import copy
import importlib

import pytest


def api():
    module = importlib.util.find_spec("tools.data.unified37_verified_tables")
    assert module is not None, "visual-source-bound table renderer missing"
    return importlib.import_module("tools.data.unified37_verified_tables")


def fixture():
    source = {"source_id": "TT-155-2025-BTC", "markdown_sha256": "a" * 64,
              "part_id": None, "pdf_bindings": [{"sha256": "b" * 64, "page_count": 6, "path": "sources/pdfs/b.pdf"}]}
    table = {"table_id": "table155", "source": source, "page": 6,
        "caption": "Biểu mức thu lệ phí", "header": ["Mục/điểm", "Nội dung thu lệ phí", "Khu vực I", "Khu vực II"],
        "unit_evidence": ["đồng/lần/xe."], "notes": "Định nghĩa xem Điều 4; áp dụng xem Điều 5.",
        "data_rows": [{"row_index": 2, "cells": ["I.1", "Xe ô tô trừ mục I.2 và I.3", "350.000", "100.000"]},
                      {"row_index": 3, "cells": ["I.2", "Xe ô tô chở người từ 9 chỗ trở xuống", "14.000.000", "140.000"]},
                      {"row_index": 4, "cells": ["I.3", "Rơ moóc đăng ký rời", "140.000", "105.000"]}]}
    review = {"table_id": "table155", "source_id": "TT-155-2025-BTC", "reviewer": "Codex /root",
        "provider_calls": 0, "markdown_sha256": "a" * 64, "pdf_sha256": "b" * 64,
        "physical_pdf_page": 6, "visual_fidelity_verdict": "PASS_TABLE_PAGE_6", "headers": list(table["header"]),
        "row_value_witnesses": {"I.1": ["350.000", "100.000"], "I.2": ["14.000.000", "140.000"], "I.3": ["140.000", "105.000"]}}
    text = "<!-- tc_page: 2 -->\n## Điều 4. Giải thích\nKhu vực I và II.\n<!-- tc_page: 3 -->\n## Điều 5. Áp dụng\nTheo nơi cư trú.\n## Điều 6. Miễn phí\nMiễn phí theo trường hợp."
    return table, review, text


def test_numeric_statement_preserves_subject_region_unit_and_exceptions():
    table, review, text = fixture()
    units = api().render_verified_units(table, review, text)
    unit = units[0]
    assert "350.000 đồng/lần/xe" in unit["statement"]
    assert "Khu vực I" in unit["statement"]
    assert "9 chỗ" in unit["statement"] and "Rơ moóc" in unit["statement"]
    assert unit["source_relative_usable"] is True
    assert unit["train_admitted"] is False
    assert unit["context_dependencies"][0]["article_number"] == 4
    assert unit["context_dependencies"][0]["pages"] == [2, 3]
    assert len(units) == 6


@pytest.mark.parametrize("change", ["value", "pdf", "page", "header", "unit", "missing_dependency"])
def test_visual_review_cannot_certify_changed_values_source_or_context(change):
    table, review, text = fixture()
    if change == "value":
        table["data_rows"][0]["cells"][2] = "35.000"
    elif change == "pdf":
        review["pdf_sha256"] = "c" * 64
    elif change == "page":
        review["physical_pdf_page"] = 5
    elif change == "header":
        table["header"][2] = "Khu vực II"
    elif change == "unit":
        table["unit_evidence"] = ["1.000 đồng/lần/xe"]
    else:
        text = text.replace("## Điều 5.", "## Điều 8.")
    with pytest.raises(ValueError):
        api().render_verified_units(table, review, text)


def test_renderer_does_not_mutate_raw_table_or_prior_visual_review():
    table, review, text = fixture()
    original = copy.deepcopy((table, review))
    api().render_verified_units(table, review, text)
    assert (table, review) == original
