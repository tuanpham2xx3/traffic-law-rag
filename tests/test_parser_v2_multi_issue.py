from dataclasses import asdict

import pytest

from traffic_rag.query_understanding.parser_v2 import Intent, QueryType, QuantityKind, parse_query


def test_citation_and_natural_scenario_are_mixed_without_losing_the_scenario():
    result = parse_query("Theo điểm b khoản 9 Điều 6 Nghị định 168/2024, tôi lái ô tô vượt đèn đỏ.")

    assert result.query_type == QueryType.MIXED
    assert result.legal_location is not None
    assert [issue.intent for issue in result.issues] == [Intent.RED_LIGHT]


def test_multiple_alcohol_measurements_stay_bound_to_their_own_vehicle_issue():
    result = parse_query("Ô tô có nồng độ cồn 0,45 mg/L; xe máy có nồng độ cồn 0,3 mg/L.")

    assert len(result.issues) == 2
    assert [(issue.vehicles, [(q.kind, q.value) for q in issue.quantities]) for issue in result.issues] == [
        (("car",), [(QuantityKind.ALCOHOL, 0.45)]),
        (("motorcycle",), [(QuantityKind.ALCOHOL, 0.3)]),
    ]


def test_comparison_without_punctuation_still_creates_one_alcohol_issue_per_vehicle():
    result = parse_query("So sánh mức phạt ô tô 0,45 mg/L khí thở với xe máy 0,3 mg/L khí thở.")

    assert [(issue.vehicles, [(q.kind, q.value) for q in issue.quantities]) for issue in result.issues] == [
        (("car",), [(QuantityKind.ALCOHOL, 0.45)]),
        (("motorcycle",), [(QuantityKind.ALCOHOL, 0.3)]),
    ]


def test_vehicle_age_word_number_is_not_a_temporal_validity_query_after_normalization():
    result = parse_query("Xe máy của tôi đã sáu năm thì chu kỳ kiểm định khí thải thế nào?")

    assert result.query_type == QueryType.NATURAL
    assert [issue.intent for issue in result.issues] == [Intent.EMISSIONS_INSPECTION]
    assert [(quantity.kind, quantity.value, quantity.unit) for quantity in result.issues[0].quantities] == [
        (QuantityKind.VEHICLE_AGE, 6.0, "year")
    ]


def test_multi_issue_output_is_segmented_and_deterministic_without_cross_issue_context():
    query = "Tôi đi xe máy vượt đèn đỏ; tôi lái ô tô có nồng độ cồn 0,45 mg/L."
    results = [parse_query(query) for _ in range(3)]

    assert all(asdict(result) == asdict(results[0]) for result in results)
    assert [(issue.intent, issue.vehicles, [q.kind for q in issue.quantities]) for issue in results[0].issues] == [
        (Intent.RED_LIGHT, ("motorcycle",), []),
        (Intent.ALCOHOL, ("car",), [QuantityKind.ALCOHOL]),
    ]


def test_parser_output_contains_extraction_data_but_no_penalty_or_legal_decision():
    result = parse_query("Tôi vượt đèn đỏ thì bị phạt sao?")
    payload = asdict(result)

    assert not {"penalty", "penalty_amount", "citation_choice", "applicable", "legal_applicability"} & payload.keys()


def test_exception_and_temporal_context_remain_extraction_data_on_their_issue():
    result = parse_query("Theo luật Mỹ trước năm 2025, tôi vượt đèn đỏ trừ trường hợp có biển cho phép rẽ phải.")

    issue = result.issues[0]
    assert issue.intent == Intent.RED_LIGHT
    assert issue.time_context == ("truoc nam 2025",)
    assert "right_turn_permitted_by_sign" in issue.exceptions
    assert result.query_type == QueryType.MIXED


def test_priority_vehicle_rule_question_is_an_issue_without_runtime_routing():
    result = parse_query("Danh sách xe ưu tiên gồm những loại nào?")

    assert [issue.intent for issue in result.issues] == [Intent.PRIORITY_VEHICLES]


def test_vehicles_do_not_leak_from_a_car_issue_to_a_later_pedestrian_issue():
    result = parse_query("Tôi lái ô tô vượt đèn đỏ; người đi bộ sang đường.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("car",)),
        (Intent.PEDESTRIAN, ()),
    ]


def test_citation_backed_validity_question_is_validity_not_exact_citation():
    result = parse_query("Nghị định 168/2024 còn hiệu lực không?")

    assert result.query_type == QueryType.VALIDITY


def test_accented_conjunction_con_segments_without_splitting_alcohol_con():
    result = parse_query("Tôi lái ô tô vượt đèn đỏ, còn xe máy không đội mũ.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("car",)),
        (Intent.HELMET, ("motorcycle",)),
    ]


def test_shared_subject_vehicle_is_inherited_only_across_coordinated_clause():
    result = parse_query("Tôi đi xe máy vượt đèn đỏ và không đội mũ.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("motorcycle",)),
        (Intent.HELMET, ("motorcycle",)),
    ]


def test_repeated_same_subject_inherits_vehicle_with_original_provenance():
    result = parse_query("Tôi lái ô tô vượt đèn đỏ và tôi không đội mũ.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("car",)),
        (Intent.HELMET, ("car",)),
    ]
    assert [
        [(item.value, item.source_span.text) for item in issue.vehicle_provenance] for issue in result.issues
    ] == [[("car", "ô tô")], [("car", "ô tô")]]


def test_vehicle_only_segment_updates_value_and_provenance_before_inheritance():
    result = parse_query("Tôi đi xe máy và không đội mũ.")

    issue = result.issues[0]
    assert issue.vehicles == ("motorcycle",)
    assert [(item.value, item.source_span.text) for item in issue.vehicle_provenance] == [("motorcycle", "xe máy")]


def test_vehicle_only_segment_cannot_reuse_an_earlier_car_provenance():
    result = parse_query("Tôi lái ô tô vượt đèn đỏ; tôi đi xe máy và không đội mũ.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("car",)),
        (Intent.HELMET, ("motorcycle",)),
    ]
    assert [(item.value, item.source_span.text) for item in result.issues[1].vehicle_provenance] == [
        ("motorcycle", "xe máy")
    ]


@pytest.mark.parametrize("pronoun", ("em", "anh", "chị", "mình"))
def test_explicit_new_pronoun_subject_prevents_vehicle_inheritance(pronoun: str):
    result = parse_query(f"Tôi lái ô tô vượt đèn đỏ và {pronoun} không đội mũ.")

    assert [(issue.intent, issue.vehicles) for issue in result.issues] == [
        (Intent.RED_LIGHT, ("car",)),
        (Intent.HELMET, ()),
    ]
