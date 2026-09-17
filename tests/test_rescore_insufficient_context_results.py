from scripts.rescore_insufficient_context_results import rescore_rows


def test_rescore_filters_to_current_unanswerable_and_recomputes_ack():
    rows = [
        {"case_id": "keep", "answer": "Câu hỏi còn thiếu dữ kiện.", "ok": True},
        {"case_id": "moved", "answer": "Mức phạt là 2 triệu.", "ok": True},
    ]
    rescored = rescore_rows(rows, {"keep"})
    assert [row["case_id"] for row in rescored] == ["keep"]
    assert rescored[0]["acknowledges_insufficient_context"] is True
