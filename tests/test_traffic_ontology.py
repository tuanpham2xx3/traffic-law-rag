from traffic_rag.query_understanding.traffic_ontology import lookup_ontology, vehicle_types_for_query


def test_vehicle_ontology_maps_xe_may_to_motorcycle_classes():
    assert vehicle_types_for_query("Tôi đi xe máy") == ("xe mô tô", "xe gắn máy")


def test_signal_ontology_maps_xi_nhan_to_legal_terms():
    matches = lookup_ontology("không bật xi nhan")

    signal = next(match for match in matches if match.surface == "xi nhan")
    assert signal.canonical == "tín hiệu báo rẽ"
    assert "báo hiệu hướng rẽ" in signal.legal_terms


def test_ambiguous_ontology_marks_lost_license_low_confidence():
    matches = lookup_ontology("mất bằng lái xe")

    lost = next(match for match in matches if match.surface == "mất bằng")
    assert lost.ambiguous is True
    assert lost.confidence == "low"
    assert "không có giấy phép lái xe" in lost.legal_terms
