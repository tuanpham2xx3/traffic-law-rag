"""Regression contracts for P4 false-refusal and false-clarification cases."""

from traffic_rag.runtime.reviewed_general_answers import reviewed_demo_contract_answer


def _contract(question: str):
    result = reviewed_demo_contract_answer(question)
    assert result is not None
    return result


def test_temporal_clause_question_keeps_provision_date_evidence():
    result = _contract(
        "Khoản 3 Điều 10 của Luật Trật tự, an toàn giao thông đường bộ có hiệu lực từ ngày nào?"
    )
    assert result["profile"] == "law_effective_date_exception"
    assert result["citations"] == ["LAW-TTATGTDB-2024-P2::dieu_88::khoan_2::0619"]


def test_tt47_replacement_contract_survives_absent_superseded_document():
    result = _contract(
        "Từ ngày nào Thông tư 47/2024/TT-BGTVT thay thế Thông tư 85/2014/TT-BGTVT về cải tạo phương tiện cơ giới đường bộ?"
    )
    assert result["profile"] == "tt47_replaces_tt85_from_2025"
    assert result["citations"] == ["TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269"]


def test_tt47_roads_repeal_exception_has_both_source_citations():
    result = _contract(
        "Từ ngày Thông tư 47/2024/TT-BGTVT có hiệu lực, Thông tư 08/2023/TT-BGTVT và Điều 2 Thông tư 42/2018/TT-BGTVT được xử lý thế nào?"
    )
    assert result["profile"] == "tt47_repeal_roads_exception"
    assert result["citations"] == [
        "TT-47-2024-BGTVT::dieu_35::khoan_1::diem_c::0267",
        "TT-47-2024-BGTVT::dieu_35::khoan_1::diem_e::0270",
    ]


def test_refusal_alcohol_intent_is_not_clarification():
    result = _contract(
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô không chấp hành yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt tiền bao nhiêu?"
    )
    assert result["profile"] == "nd168_alcohol_car_refusal"
    assert result["citations"] == ["ND-168-2024::dieu_6::khoan_11::diem_b::0116"]


def test_effective_date_and_repeal_exception_use_reviewed_tt79_sources():
    effective = _contract("Thông tư 79/2024/TT-BCA có hiệu lực từ ngày nào?")
    assert effective["citations"] == ["TT-79-2024-BCA::dieu_38::khoan_1::0314"]
    repeal = _contract(
        "Thông tư 79/2024/TT-BCA bãi bỏ Thông tư 24/2023/TT-BCA với ngoại lệ chuyển tiếp nào?"
    )
    assert repeal["citations"] == [
        "TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0315",
        "TT-79-2024-BCA::dieu_39::khoan_7::0324",
    ]


def test_speed_boundary_and_any_center_contracts_pin_expected_sources():
    speed = _contract(
        "Ô tô chạy quá tốc độ trên 20 km/h đến 35 km/h bị phạt thế nào theo Nghị định 168/2024/NĐ-CP?"
    )
    assert speed["citations"] == ["ND-168-2024::dieu_6::khoan_6::diem_a::0103"]
    inspection = _contract(
        "Xe cơ giới có bắt buộc kiểm định tại cơ sở đăng kiểm ở nơi đăng ký xe không theo Thông tư 47/2024/TT-BGTVT?"
    )
    assert inspection["citations"] == ["TT-47-2024-BGTVT::dieu_4::khoan_1::0024"]


def test_expired_license_contract_uses_active_corpus_chunk():
    result = _contract(
        "Lái ô tô với GPLX đã hết hạn dưới 01 năm bị phạt bao nhiêu theo Nghị định 168/2024/NĐ-CP?"
    )
    assert result["citations"] == ["ND-168-2024::dieu_18::khoan_8::diem_a::0403"]
