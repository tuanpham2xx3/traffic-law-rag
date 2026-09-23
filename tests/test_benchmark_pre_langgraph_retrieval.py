from scripts.benchmark_pre_langgraph_retrieval import compare_cases, decide_gate


def _row(case_id: str, *, all_relevant: bool) -> dict:
    return {"id": case_id, "all_relevant_at_10": all_relevant}


def test_gate_rejects_fee_regression():
    gate = decide_gate(
        common={"all_recall_at_10": 0.90, "mean_relevant_chunk_recall_at_10": 0.90, "mrr_at_10": 0.75, "empty_result_rate": 0.0},
        fee={"all_recall_at_10": 0.9583, "empty_result_rate": 0.0},
    )

    assert gate["promote"] is False
    assert "fee_all_recall_at_10" in gate["failures"]


def test_report_lists_fixed_and_regressed_cases():
    baseline = [_row("stable", all_relevant=True), _row("fixed", all_relevant=False), _row("regressed", all_relevant=True)]
    candidate = [_row("stable", all_relevant=True), _row("fixed", all_relevant=True), _row("regressed", all_relevant=False)]

    report = compare_cases(baseline, candidate)

    assert report["fixed_case_ids"] == ["fixed"]
    assert report["regressed_case_ids"] == ["regressed"]
