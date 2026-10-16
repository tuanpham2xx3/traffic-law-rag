from traffic_rag.runtime.reviewed_general_answers import reviewed_demo_contract_answer


def test_inspection_any_center_uses_live_clause_citation():
    result = reviewed_demo_contract_answer(
        "Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không?"
    )
    assert result is not None
    assert result["profile"] == "tt47_inspection_any_center"
    assert result["citations"] == [
        "TT-47-2024-BGTVT::dieu_4::khoan_1::0023"
    ]


def test_tt65_effective_date_contract_uses_live_chunk() -> None:
    result = reviewed_demo_contract_answer("Thông tư 65/2024/TT-BCA bắt đầu có hiệu lực từ ngày nào?")
    assert result is not None
    assert "01/01/2025" in result["answer"]
    assert result["citations"] == ["TT-65-2024-BCA::dieu_10::0051"]


def test_a1_restore_contract_covers_score_and_elimination_rule() -> None:
    result = reviewed_demo_contract_answer(
        "Người có GPLX hạng A1 đạt 21/25 nhưng trả lời sai câu điểm liệt thì phục hồi điểm chưa?"
    )
    assert result is not None
    assert "GPLX mô tô bị trừ hết điểm được phục hồi" in result["answer"]
    assert "vẫn không đạt yêu cầu" in result["answer"]
    assert len(result["citations"]) == 2


def test_a1_restore_gold_wording_wins_over_generic_all_points_branch() -> None:
    result = reviewed_demo_contract_answer(
        "Người có GPLX hạng A1 bị trừ hết điểm đạt 21/25 điểm lý thuyết nhưng trả lời sai câu điểm liệt thì đã đủ điều kiện phục hồi điểm chưa?"
    )

    assert result is not None
    assert result["profile"] == "a1_restore_points_elimination_question"
    assert "21/25" in result["answer"]
    assert "sai câu điểm liệt" in result["answer"]
    assert result["citations"] == [
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
        "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0028",
    ]


def test_a1_d1_exam_comparison_gold_wording_has_both_reviewed_rows() -> None:
    result = reviewed_demo_contract_answer(
        "Bài kiểm tra lý thuyết phục hồi điểm của GPLX hạng A1 khác bài cho hạng D1 thế nào về thời gian, số câu và ngưỡng đạt?"
    )

    assert result is not None
    assert result["profile"] == "license_points_exam_a1_d1_comparison"
    for expected in ("19 phút", "25 câu", "21/25", "26 phút", "45 câu", "41/45", "điểm liệt"):
        assert expected in result["answer"]
    assert result["citations"] == [
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027",
    ]


def test_online_registration_contract_is_narrow_and_complete() -> None:
    result = reviewed_demo_contract_answer(
        "Quy tắc chung yêu cầu đưa xe kiểm tra; đăng ký trực tuyến toàn trình có ngoại lệ gì và khi nhận kết quả nộp gì?"
    )
    assert result is not None
    assert "điều kiện tài khoản" in result["answer"]
    assert "bản chà số máy, số khung" in result["answer"]
    assert len(result["citations"]) == 2


def test_single_hop_online_registration_uses_only_supporting_clause() -> None:
    result = reviewed_demo_contract_answer(
        "Công dân Việt Nam đăng ký trực tuyến toàn trình có phải đưa xe đến kiểm tra không?"
    )
    assert result is not None
    assert result["citations"] == ["TT-79-2024-BCA::dieu_6::khoan_3::0045"]


def test_single_hop_online_registration_matches_gold_wording() -> None:
    result = reviewed_demo_contract_answer(
        "Công dân Việt Nam làm thủ tục cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc xe nhập khẩu bằng dịch vụ công trực tuyến toàn trình có phải đưa xe đến kiểm tra không, và cần đáp ứng điều kiện gì?"
    )
    assert result is not None
    assert result["citations"] == ["TT-79-2024-BCA::dieu_6::khoan_3::0045"]


def test_online_registration_contract_accepts_noisy_wording() -> None:
    result = reviewed_demo_contract_answer("dang ki xe online co can mang xe toi k")

    assert result is not None
    assert result["profile"] == "online_new_vehicle_registration"
    assert result["citations"] == ["TT-79-2024-BCA::dieu_6::khoan_3::0045"]


def test_wheelie_motorcycle_gets_reviewed_confiscation_and_license_sanctions() -> None:
    result = reviewed_demo_contract_answer("Bốc đầu xe máy phạt bao nhiêu?")

    assert result is not None
    assert result["profile"] == "one_wheel_motorcycle"
    assert "tịch thu phương tiện" in result["answer"].lower()
    assert "22 tháng đến 24 tháng" in result["answer"]
    assert result["citations"] == [
        "ND-168-2024::dieu_7::khoan_11::diem_b::0214",
        "ND-168-2024::dieu_7::khoan_12::diem_c::0218",
    ]


def test_wheelie_reviewed_contract_accepts_natural_slang_variants() -> None:
    for query in (
        "bốc đầu xe máy phạt mấy",
        "xe 2 bánh chạy một bánh bị sao",
        "đi xe máy bằng một bánh",
        "wheelie xe máy bị xử lý thế nào",
        "nhấc đầu xe mô tô có bị phạt không",
    ):
        result = reviewed_demo_contract_answer(query)
        assert result is not None
        assert result["profile"] == "one_wheel_motorcycle"




def test_unrelated_question_does_not_match_reviewed_contract() -> None:
    assert reviewed_demo_contract_answer("Thủ tục cấp hộ chiếu thế nào?") is None
def test_license_points_restore_after_twelve_months_contract() -> None:
    result = reviewed_demo_contract_answer("GPLX bi tru diem, sau 12 thang co duoc phuc hoi du 12 diem khong?")
    assert result is not None
    assert result["profile"] == "license_points_12_month_restore"
    assert "12 điểm" in result["answer"]
    assert result["citations"] == [
        "LAW-TTATGTDB-2024-P2::dieu_58::khoan_1::0359",
        "LAW-TTATGTDB-2024-P2::dieu_58::khoan_2::0360",
    ]


def test_license_points_all_deducted_contract_is_separate() -> None:
    result = reviewed_demo_contract_answer("GPLX bi tru het diem thi bao lau duoc phuc hoi?")
    assert result is not None
    assert result["profile"] == "license_points_all_deducted"
    assert "06 tháng" in result["answer"]
    assert result["citations"] == [
        "LAW-TTATGTDB-2024-P2::dieu_58::khoan_3::0361",
        "ND-168-2024::dieu_51::khoan_3::diem_a::1055",
    ]


def test_not_fully_deducted_wording_does_not_match_all_points_branch() -> None:
    result = reviewed_demo_contract_answer("GPLX chưa bị trừ hết điểm và 12 tháng không bị trừ thêm thì xử lý thế nào?")
    assert result is not None
    assert result["profile"] == "license_points_12_month_restore"


def test_license_points_recovery_overview_contract() -> None:
    result = reviewed_demo_contract_answer("phuc hoi diem GPLX nhu the nao")
    assert result is not None
    assert result["profile"] == "license_points_recovery_overview"
    assert len(result["citations"]) == 3


def test_tt65_scope_contract_does_not_fall_into_generic_points_answer() -> None:
    result = reviewed_demo_contract_answer("Thông tư 65 quy định việc gì liên quan đến người bị trừ hết điểm giấy phép lái xe?")
    assert result is not None
    assert result["profile"] == "tt65_license_points_scope"
    assert result["citations"] == ["TT-65-2024-BCA::dieu_1::0002"]


def test_alcohol_over_80_is_answerable_without_exact_measurement_unit() -> None:
    result = reviewed_demo_contract_answer("Ô tô có nồng độ cồn trên 80 thì phạt như nào?")
    assert result is not None
    assert result["profile"] == "nd168_alcohol_car_over_80"
    assert result["citations"] == ["ND-168-2024::dieu_6::khoan_11::diem_a::0115"]


def test_alcohol_test_refusal_is_answerable_without_measurement() -> None:
    result = reviewed_demo_contract_answer("Ô tô từ chối kiểm tra nồng độ cồn bị phạt thế nào?")
    assert result is not None
    assert result["profile"] == "nd168_alcohol_car_refusal"
    assert result["citations"] == ["ND-168-2024::dieu_6::khoan_11::diem_b::0116"]


def test_rental_driver_license_contract_is_answerable() -> None:
    result = reviewed_demo_contract_answer("Người thuê xe cần giấy phép lái xe còn điểm, còn hiệu lực không?")
    assert result is not None
    assert result["profile"] == "law39_rental_driver_license"
    assert result["citations"] == ["LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708"]


def test_tt47_replacement_contract_is_answerable() -> None:
    result = reviewed_demo_contract_answer(
        "Thông tư 47/2024/TT-BGTVT thay thế Thông tư 85/2014/TT-BGTVT từ ngày nào?"
    )
    assert result is not None
    assert result["profile"] == "tt47_replaces_tt85_from_2025"
    assert result["citations"] == ["TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269"]


def test_tt79_partial_online_plate_issue_pins_procedure_clause() -> None:
    result = reviewed_demo_contract_answer(
        "Đăng ký xe trực tuyến một phần thì khi nào được cấp biển số?"
    )
    assert result is not None
    assert result["profile"] == "tt79_partial_online_plate_issue"
    assert result["citations"] == [
        "TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098"
    ]


def test_tt79_registration_recall_contract_pins_next_step() -> None:
    result = reviewed_demo_contract_answer(
        "Khi làm thủ tục thu hồi chứng nhận đăng ký xe và biển số xe, chủ xe có thể kê khai ở đâu và phải làm gì tiếp theo?"
    )
    assert result is not None
    assert result["profile"] == "tt79_registration_recall_procedure"
    assert result["citations"] == [
        "TT-79-2024-BCA::dieu_17::khoan_1::diem_a::0116"
    ]


def test_tt65_motorbike_restore_contract_contains_three_required_units() -> None:
    result = reviewed_demo_contract_answer(
        "Người có GPLX mô tô bị trừ hết điểm cần đạt nội dung nào để được phục hồi điểm, và ngưỡng đạt lý thuyết tương ứng với hạng A1 hoặc hạng A/B1 là bao nhiêu?"
    )
    assert result is not None
    assert result["profile"] == "tt65_motorbike_restore_points_exam"
    assert result["citations"] == [
        "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023",
    ]


def test_tt65_car_restore_contract_contains_all_exam_threshold_units() -> None:
    result = reviewed_demo_contract_answer(
        "GPLX ô tô bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm, và các mức đạt lý thuyết/mô phỏng được quy định ra sao?"
    )
    assert result is not None
    assert result["profile"] == "tt65_car_restore_points_exam"
    assert result["citations"] == [
        "TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027",
        "TT-65-2024-BCA::dieu_6::khoan_4::0028",
    ]


def test_tt65_c1_c_comparison_contract_preserves_both_thresholds() -> None:
    result = reviewed_demo_contract_answer(
        "Trong bài lý thuyết phục hồi điểm, người hạng C1 đạt 32/35 nhưng sai câu điểm liệt, còn người hạng C đạt 35/40 và không sai điểm liệt; ai đạt yêu cầu?"
    )
    assert result is not None
    assert result["profile"] == "tt65_license_points_c1_c_comparison"
    assert result["citations"] == [
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025",
        "TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026",
    ]
