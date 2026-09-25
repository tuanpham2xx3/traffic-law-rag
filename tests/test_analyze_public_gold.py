from scripts.analyze_public_gold import classify_row, compare_reports, enrich_report
from scripts.benchmark_public_gold import evaluation_mode, score_result


def row(**overrides):
    value = {
        "case_id": "case-1",
        "expected_refusal": False,
        "status": "completed",
        "answer": "answer",
        "citations": ["DOC::dieu_1::0001"],
        "citation_any_hit": True,
        "citation_all_hit": True,
    }
    value.update(overrides)
    return value


def test_classifies_false_refusal_with_verifier_reason():
    result = classify_row(row(
        status="refused",
        answer="",
        citations=[],
        citation_any_hit=False,
        citation_all_hit=False,
        error={"class": "source_verification_failed", "subclass": "provider_empty_citations"},
    ))
    assert result["primary_failure"] == "false_refusal"
    assert "verifier:provider_empty_citations" in result["failure_labels"]


def test_classifies_expected_refusal_that_was_answered():
    result = classify_row(row(expected_refusal=True, evaluation_mode="strict_refusal"))
    assert result["primary_failure"] == "over_answer"


def test_correct_refusal_stays_pass_when_reason_is_exposed():
    result = classify_row(row(
        expected_refusal=True,
        evaluation_mode="strict_refusal",
        status="refused",
        answer="",
        citations=[],
        error={"class": "source_verification_failed", "subclass": "source_required_fact_unsupported"},
    ))
    assert result["primary_failure"] == "pass"
    assert result["needs_review"] is False
    assert "verifier:source_required_fact_unsupported" in result["failure_labels"]


def test_legacy_refusal_with_reviewed_answer_is_conditional_answer():
    case = {
        "expected_refusal": True,
        "expected_answer": "Nếu là cá nhân... nếu là tổ chức...",
        "expected_citations": ["DOC::dieu_1::0001"],
    }
    assert evaluation_mode(case) == "conditional_answer"
    assert score_result(case, row())["outcome_pass"] is True


def test_classifies_partial_and_wrong_citations():
    assert classify_row(row(citation_all_hit=False))["primary_failure"] == "partial_citation"
    assert classify_row(row(citation_any_hit=False, citation_all_hit=False))["primary_failure"] == "citation_miss"


def test_compare_reports_tracks_case_transition_and_metric_delta():
    baseline_row = row(status="refused", answer="", citations=[], citation_any_hit=False, citation_all_hit=False)
    candidate_row = row()
    baseline = {"outcome_pass": 0, "citation_any_hit": 0, "citation_all_hit": 0, "p95_latency_ms": 9000, "rows": [baseline_row]}
    candidate = {"outcome_pass": 1, "citation_any_hit": 1, "citation_all_hit": 1, "p95_latency_ms": 8000, "rows": [candidate_row]}
    result = compare_reports(baseline, candidate)
    assert result["outcome_pass_delta"] == 1
    assert result["p95_latency_ms_delta"] == -1000
    assert result["transition_counts"] == {"false_refusal -> pass": 1}


def test_enrich_report_rescores_legacy_conditional_answer_case():
    case = {
        "case_id": "case-1",
        "expected_refusal": True,
        "expected_answer": "Trình bày hai trường hợp",
        "expected_citations": ["DOC::dieu_1::0001"],
    }
    analysis = enrich_report({"rows": [row(expected_refusal=True)]}, {"case-1": case})
    assert analysis["metrics"] == {
        "outcome_pass": 1,
        "answer_case_count": 1,
        "citation_any_hit": 1,
        "citation_all_hit": 1,
        "strict_refusal_case_count": 0,
        "strict_refusal_pass": 0,
    }
