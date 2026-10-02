from traffic_rag.runtime.reviewed_general_answers import reviewed_demo_contract_answer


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


def test_unrelated_question_does_not_match_reviewed_contract() -> None:
    assert reviewed_demo_contract_answer("Bốc đầu xe máy phạt bao nhiêu?") is None
