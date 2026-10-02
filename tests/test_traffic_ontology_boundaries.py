from traffic_rag.query_understanding.traffic_ontology import vehicle_types_for_query


def test_motorcycle_term_does_not_also_match_car_alias() -> None:
    vehicles = vehicle_types_for_query(
        "xe m\u00f4 t\u00f4, xe g\u1eafn m\u00e1y tr\u00ean 05 n\u0103m ki\u1ec3m \u0111\u1ecbnh kh\u00ed th\u1ea3i \u1edf \u0111\u00e2u"
    )

    assert "xe \u00f4 t\u00f4" not in vehicles
