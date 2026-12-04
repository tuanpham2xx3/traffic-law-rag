import pytest

from traffic_rag.runtime.reviewed_general_answers import reviewed_demo_contract_answer
from traffic_rag.query_understanding.legal_evidence_profiles import resolve_evidence_profile


@pytest.mark.parametrize("question", [
    "GPLX o to bi tru het diem phai dat nhung noi dung kiem tra nao va cac moc dat ly thuyet/mo phong?",
    "GPLX mo to bi tru het diem can nguong dat ly thuyet hang A1 hoac A/B1 bao nhieu?",
])
def test_exam_threshold_request_does_not_return_generic_points_overview(question):
    assert reviewed_demo_contract_answer(question) is None


def test_alcohol_refusal_with_legal_filler_keeps_car_profile():
    profile = resolve_evidence_profile(
        "alcohol_violation", "car",
        "Nguoi lai o to khong chap hanh yeu cau kiem tra ve nong do con cua nguoi thi hanh cong vu",
    )
    assert profile is not None
    assert profile.profile_id == "alcohol_car_test_refusal"
    assert "::dieu_6::" in profile.target_chunk_ids[0]


def test_live_car_restore_question_selects_exam_contract():
    result = reviewed_demo_contract_answer(
        "GPLX ô tô bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm, "
        "và các mốc đạt lý thuyết/mô phỏng được quy định ra sao?"
    )
    assert result is not None
    assert result["profile"] == "tt65_car_restore_points_exam"
    assert len(result["citations"]) == 6
