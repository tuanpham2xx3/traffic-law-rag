from traffic_rag.query_understanding.rf15_leaf_verifier import verify_leaf_action_evidence


def test_wrong_lane_answer_may_quote_no_advance_signal_without_cross_action_rejection():
    verdict = verify_leaf_action_evidence(
        profile_intent="wrong_lane_change",
        profile_id="wrong_lane_car",
        answer="Chuyển làn không đúng nơi cho phép, không có tín hiệu báo trước.",
        citations=("ND-168-2024::dieu_6::khoan_2::diem_a::0066",),
    )
    assert verdict["passed"] is True


def test_wrong_lane_answer_with_turn_signal_phrase_remains_cross_action_rejected():
    verdict = verify_leaf_action_evidence(
        profile_intent="wrong_lane_change",
        profile_id="wrong_lane_car",
        answer="Hành vi không bật xi nhan bị xử phạt.",
        citations=("ND-168-2024::dieu_6::khoan_2::diem_a::0066",),
    )
    assert verdict["passed"] is False
    assert verdict["reason_code"] == "rf15_leaf_cross_action_answer"


def test_expired_license_answer_is_not_confused_with_no_license_sibling():
    verdict = verify_leaf_action_evidence(
        profile_intent="expired_driver_license",
        profile_id="expired_license_car_under_one_year",
        answer="GPLX ô tô đã hết hạn dưới một năm; mức phạt là 8 đến 10 triệu đồng.",
        citations=("ND-168-2024::dieu_18::khoan_8::diem_a::0403",),
    )
    assert verdict["passed"] is True
