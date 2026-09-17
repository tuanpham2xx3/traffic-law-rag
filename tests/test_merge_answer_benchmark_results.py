from scripts.merge_answer_benchmark_results import merge_rows


def test_merge_rows_replaces_base_case_with_retry_and_preserves_order():
    base = [{"case_id": "a", "ok": False}, {"case_id": "b", "ok": True}]
    retry = [{"case_id": "a", "ok": True, "source": "retry"}]

    merged = merge_rows(base, retry)

    assert merged == [{"case_id": "a", "ok": True, "source": "retry"}, {"case_id": "b", "ok": True}]
