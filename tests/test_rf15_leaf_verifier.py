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
