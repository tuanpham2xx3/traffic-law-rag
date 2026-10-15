"""Regression coverage for P4 cases that must not stop at clarification."""

import pytest

from traffic_rag.runtime.reviewed_general_answers import reviewed_demo_contract_answer


@pytest.mark.parametrize(
    ("query", "profile", "citation"),
    [
        ("o to nong do con vuot qua 80 miligam/100 mililit mau bi phat bao nhieu?", "nd168_alcohol_car_over_80", "ND-168-2024::dieu_6::khoan_11::diem_a::0115"),
        ("o to khong chap hanh yeu cau kiem tra nong do con bi phat bao nhieu?", "nd168_alcohol_car_refusal", "ND-168-2024::dieu_6::khoan_11::diem_b::0116"),
        ("don vi cho thue xe tu lai giao xe khi nguoi thue co giay phep lai xe con diem con hieu luc va phu hop loai xe khong?", "law39_rental_driver_license", "LAW-DUONGBO-2024::dieu_78::khoan_2::diem_a::0708"),
        ("lai o to voi gplx da het han duoi 01 nam bi phat bao nhieu?", None, None),
        ("thong tu 47/2024/tt-bgtvt thay the thong tu 85/2014/tt-bgtvt tu ngay nao?", "tt47_replaces_tt85_from_2025", "TT-47-2024-BGTVT::dieu_35::khoan_1::diem_dd::0269"),
    ],
)
def test_p4_known_false_refusal_contracts_are_answerable(query, profile, citation):
    result = reviewed_demo_contract_answer(query)
    assert result is not None
    if profile is not None:
        assert result["profile"] == profile
    if citation is not None:
        assert citation in result["citations"]
    assert result["answer"]


def test_expired_license_profile_is_resolved_by_leaf_contract():
    from traffic_rag.query_understanding.legal_evidence_profiles import resolve_evidence_profile

    query = "lai o to voi gplx da het han duoi 01 nam bi phat bao nhieu?"
    profile = resolve_evidence_profile("expired_driver_license", "car", query)
    assert profile is not None
    assert profile.profile_id == "expired_license_car_under_one_year"
    assert profile.target_chunk_ids == ("ND-168-2024::dieu_18::khoan_8::diem_a::0456",)
