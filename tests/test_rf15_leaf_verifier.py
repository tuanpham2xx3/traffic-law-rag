from traffic_rag.query_understanding.rf15_leaf_verifier import verify_leaf_action_evidence


def test_excess_passenger_leaf_accepts_statutory_synonym_for_three_or_more_people() -> None:
    verdict = verify_leaf_action_evidence(
        profile_intent="over_passenger_limit",
        profile_id="over_passenger_motorcycle",
        answer="Chở theo từ 03 người trở lên trên xe máy bị xử phạt.",
        citations=("ND-168-2024::dieu_7::khoan_3::diem_b::0145",),
    )
    assert verdict["passed"] is True


def test_profiled_leaf_allows_concise_sanction_without_repeating_action() -> None:
    verdict = verify_leaf_action_evidence(
        profile_intent="over_passenger_limit",
        profile_id="over_passenger_motorcycle",
        answer="Mức phạt áp dụng là từ 600.000 đồng đến 800.000 đồng.",
        citations=("ND-168-2024::dieu_7::khoan_3::diem_b::0145",),
    )
    assert verdict["passed"] is True
