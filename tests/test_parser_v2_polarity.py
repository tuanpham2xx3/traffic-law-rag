import pytest

from traffic_rag.query_understanding.parser_v2 import Assertion, parse_query


@pytest.mark.parametrize(
    ("query", "expected"),
    (
        ("Tôi không vượt đèn đỏ, chỉ dừng quá vạch.", Assertion.DENIED),
        ("Nếu tôi vượt đèn đỏ thì bị phạt thế nào?", Assertion.HYPOTHETICAL),
        ("Nhân chứng nói 'tôi vượt đèn đỏ'.", Assertion.QUOTED),
        ("Quy định về vượt đèn đỏ là gì?", Assertion.RULE_QUESTION),
    ),
)
def test_parser_makes_assertion_polarity_explicit(query: str, expected: Assertion):
    result = parse_query(query)

    assert result.issues[0].assertion == expected


def test_quoted_assertion_takes_precedence_over_surrounding_hypothetical_language():
    result = parse_query("Nếu nhân chứng nói 'tôi vượt đèn đỏ' thì có đủ kết luận không?")

    assert result.issues[0].assertion == Assertion.QUOTED


@pytest.mark.parametrize(
    ("query", "expected"),
    (
        ("Tôi có nồng độ cồn 0,3 mg/L.", Assertion.OCCURRED),
        ("Tôi không có nồng độ cồn 0,3 mg/L.", Assertion.DENIED),
    ),
)
def test_alcohol_phrase_with_folded_con_is_not_a_segment_boundary(query: str, expected: Assertion):
    result = parse_query(query)

    assert len(result.issues) == 1
    assert result.issues[0].assertion == expected


@pytest.mark.parametrize(
    ("query", "expected", "evidence_text"),
    (
        ("Tôi không vượt đèn đỏ.", Assertion.DENIED, "không"),
        ("Nếu tôi vượt đèn đỏ thì sao?", Assertion.HYPOTHETICAL, "Nếu"),
        ("Nhân chứng nói 'tôi vượt đèn đỏ'.", Assertion.QUOTED, "'tôi vượt đèn đỏ'"),
        ("Quy định về vượt đèn đỏ là gì?", Assertion.RULE_QUESTION, "Quy định"),
    ),
)
def test_non_occurred_assertions_have_immutable_original_evidence(
    query: str, expected: Assertion, evidence_text: str
):
    issue = parse_query(query).issues[0]

    assert issue.assertion == expected
    assert issue.assertion_evidence is not None
    assert issue.assertion_evidence.assertion == expected
    assert issue.assertion_evidence.source_span.text == evidence_text
    span = issue.assertion_evidence.source_span
    assert query[span.start : span.end] == evidence_text
