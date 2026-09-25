from scripts.benchmark_public_router_regression import score_result, score_route, summarize


def test_score_answer_requires_completed_answer_and_citation():
    case = {"expected_mode": "answer"}
    assert score_result(case, {"status": "completed", "answer": "ok", "citations": ["c1"]})
    assert not score_result(case, {"status": "clarification_pending", "answer": "?", "citations": []})


def test_score_refusal_requires_empty_citations():
    case = {"expected_mode": "refusal"}
    assert score_result(case, {"status": "refused", "citations": []})
    assert not score_result(case, {"status": "completed", "answer": "unsafe", "citations": ["c1"]})
    assert score_result(case, {
        "status": "completed", "answer": "Mình chỉ hỗ trợ pháp luật giao thông.",
        "citations": [], "source_verdict": "not_required",
    })


def test_route_score_separates_evidence_refusal_from_false_clarification():
    case = {"expected_mode": "answer"}
    assert score_route(case, {"status": "refused"})
    assert not score_route(case, {"status": "clarification_pending"})


def test_summary_requires_every_case_to_pass_every_repeat():
    cases = [
        {"case_id": "a", "group": "g", "query": "q", "expected_mode": "answer"},
        {"case_id": "b", "group": "g", "query": "q", "expected_mode": "refusal"},
    ]
    rows = [
        {"case_id": "a", "passed": True, "route_passed": True, "status": "completed", "latency_ms": 1},
        {"case_id": "a", "passed": False, "route_passed": True, "status": "refused", "latency_ms": 2},
        {"case_id": "b", "passed": True, "route_passed": True, "status": "refused", "latency_ms": 3},
        {"case_id": "b", "passed": True, "route_passed": True, "status": "refused", "latency_ms": 4},
    ]
    result = summarize("v1", cases, rows, repeats=2)
    assert result["stable_case_count"] == 1
    assert result["answer_gate_passed"] is False
    assert result["routing_gate_passed"] is True
