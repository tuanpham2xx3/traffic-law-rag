from dataclasses import FrozenInstanceError, asdict

import pytest

from traffic_rag.query_understanding.parser_v2 import parse_query


def test_result_and_nested_extractions_are_immutable_and_all_spans_round_trip():
    query = "Theo Điều 6 Nghị định 168/2024, tôi lái ô tô vượt đèn đỏ và có nồng độ cồn 0,45 mg/L."
    result = parse_query(query)

    with pytest.raises(FrozenInstanceError):
        result.confidence = 0.0

    spans = [*result.legal_location.spans]
    for issue in result.issues:
        spans.append(issue.source_span)
        spans.extend(quantity.source_span for quantity in issue.quantities)
    assert spans
    assert all(query[span.start : span.end] == span.text for span in spans)


def test_every_issue_field_and_intent_trigger_has_immutable_original_provenance():
    query = "Tôi lái ô tô vượt đèn đỏ trên đường cao tốc trước năm 2025, trừ trường hợp có biển cho phép rẽ phải."
    issue = parse_query(query).issues[0]

    provenance = (
        issue.intent_span,
        *issue.actor_provenance,
        *issue.vehicle_provenance,
        *issue.condition_provenance,
        *issue.exception_provenance,
        *issue.time_context_provenance,
    )
    assert provenance
    assert query[issue.intent_span.start : issue.intent_span.end] == issue.intent_span.text
    assert all(query[item.source_span.start : item.source_span.end] == item.source_span.text for item in provenance[1:])
    assert issue.intent_span.text == "vượt đèn đỏ"
    assert [item.value for item in issue.vehicle_provenance] == ["car"]

    with pytest.raises(FrozenInstanceError):
        issue.vehicle_provenance = ()

    with pytest.raises(FrozenInstanceError):
        issue.vehicle_provenance[0].value = "motorcycle"


def test_forbidden_legal_decision_fields_are_absent_at_every_output_level():
    payload = asdict(parse_query("Tôi lái ô tô vượt đèn đỏ thì bị phạt sao?"))
    forbidden = {"penalty", "penalty_amount", "citation_choice", "applicable", "legal_applicability"}

    def _walk(value):
        if isinstance(value, dict):
            assert not forbidden & value.keys()
            for nested in value.values():
                _walk(nested)
        elif isinstance(value, (list, tuple)):
            for nested in value:
                _walk(nested)

    _walk(payload)
