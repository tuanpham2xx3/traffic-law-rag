from scripts.build_vision_table_semantics import build_facts, stitch_continuation_facts


def test_category_row_is_carried_into_fact_and_not_embedded_as_price() -> None:
    manifest, facts = build_facts({
        "doc_id": "D", "page": 2, "title": "Bảng", "notes": "Đơn vị: 1.000 đồng",
        "columns": ["TT", "Loại", "Lần đầu", "Định kỳ"],
        "rows": [["II", "Xe chuyên dùng", "", ""], ["1", "Máy khoan", "500", "410"]],
    })
    assert manifest["fact_count"] == 1
    assert facts[0]["category"] == "Xe chuyên dùng"
    assert facts[0]["warnings"] == []


def test_missing_price_stays_pending_with_warning() -> None:
    _, facts = build_facts({
        "doc_id": "D", "page": 1, "columns": ["TT", "Loại", "Mức giá"],
        "rows": [["1", "Xe", ""]],
    })
    assert facts[0]["review_status"] == "needs_semantic_review"
    assert facts[0]["warnings"] == ["missing_value:Mức giá"]


def test_text_only_next_page_row_is_stitched_to_previous_row() -> None:
    base = {"doc_id": "D", "values": {"TT": "8", "Loại": "Máy", "Lần đầu": "570"}, "fact_text": "TT: 8; Loại: Máy; Lần đầu: 570.", "page_start": 6, "page_end": 6}
    continuation = {"doc_id": "D", "values": {"TT": "", "Loại": "xúc đào", "Lần đầu": ""}, "fact_text": "Loại: xúc đào.", "page_start": 7, "page_end": 7}
    result = stitch_continuation_facts([base, continuation])
    assert len(result) == 1
    assert result[0]["values"]["Loại"] == "Máy xúc đào"
    assert result[0]["page_end"] == 7
