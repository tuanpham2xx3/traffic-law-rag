from traffic_rag.query_understanding.parser_v2 import QuantityKind, extract_quantities, parse_query


def _quantities(query: str):
    return parse_query(query).issues[0].quantities


def test_speed_actual_minus_limit_is_derived_in_either_clause_order():
    for query in (
        "Tôi chạy 70 km/h ở đường giới hạn 50 km/h.",
        "Đường giới hạn 50 km/h, tôi chạy 70 km/h.",
    ):
        quantities = _quantities(query)

        assert sorted((item.kind, item.value, item.unit) for item in quantities) == sorted([
            (QuantityKind.SPEED_LIMIT, 50.0, "km/h"),
            (QuantityKind.SPEED_ACTUAL, 70.0, "km/h"),
            (QuantityKind.SPEED_EXCESS, 20.0, "km/h"),
        ])


def test_speed_intervals_preserve_real_bounds_and_inclusivity():
    closed = extract_quantities("Xe máy vượt quá tốc độ từ 10 đến 20 km/h")[0]
    open_lower = extract_quantities("Ô tô vượt quá tốc độ trên 20 đến 35 km/h")[0]

    assert (closed.value, closed.lower, closed.upper, closed.lower_inclusive, closed.upper_inclusive) == (
        None,
        10.0,
        20.0,
        True,
        True,
    )
    assert (open_lower.value, open_lower.lower, open_lower.upper, open_lower.lower_inclusive, open_lower.upper_inclusive) == (
        None,
        20.0,
        35.0,
        False,
        True,
    )
    assert all(item.value != 20.001 for item in (closed, open_lower))


def test_alcohol_accepts_spaced_case_varied_unit_and_decimal_comma_with_original_span():
    query = "Tôi có nồng độ cồn 0,3 MG / L khí thở."

    quantity = extract_quantities(query)[0]

    assert (quantity.kind, quantity.value, quantity.unit) == (QuantityKind.ALCOHOL, 0.3, "mg/L_breath")
    assert quantity.source_span.text == "0,3 MG / L"
    assert query[quantity.source_span.start : quantity.source_span.end] == quantity.source_span.text


def test_document_identifier_is_not_a_measurement_and_consumption_is_not_alcohol():
    document_query = "Theo Nghị định 168/2024, ô tô có nồng độ cồn 0,45 mg/L."
    consumption_query = "Tôi uống 2 lon bia rồi lái xe máy."

    document_quantities = extract_quantities(document_query)
    consumption_quantities = extract_quantities(consumption_query)

    assert [(item.kind, item.value) for item in document_quantities] == [(QuantityKind.ALCOHOL, 0.45)]
    assert [(item.kind, item.value, item.unit) for item in consumption_quantities] == [
        (QuantityKind.CONSUMPTION_COUNT, 2.0, "item")
    ]
