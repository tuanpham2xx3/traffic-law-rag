from traffic_rag.query_understanding.legal_evidence_profiles import (
    PROFILES,
    profile_citation_issue,
    resolve_evidence_profile,
)
from traffic_rag.query_understanding.rf15_planner import plan_situation
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER, RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime import _pin_reviewed_profile_targets


def test_rental_vehicle_license_conditions_have_reviewed_source() -> None:
    profile = resolve_evidence_profile(
        "rental_driver_license", "car",
        "Đơn vị cho thuê xe tự lái giao xe khi người thuê có giấy phép lái xe còn điểm, còn hiệu lực và phù hợp loại xe",
    )
    assert profile is not None
    assert profile.profile_id == "rental_driver_license_conditions"


def test_expired_license_query_maps_to_reviewed_expiry_profile() -> None:
    profile = resolve_evidence_profile(
        "no_driver_license", "car",
        "Lái ô tô với GPLX đã hết hạn dưới 01 năm bị phạt bao nhiêu?",
    )
    assert profile is not None
    assert profile.profile_id == "expired_license_car_under_one_year"


def test_reviewed_profiles_have_unique_ids_and_target_citations() -> None:
    assert len({profile.profile_id for profile in PROFILES}) == len(PROFILES)
    assert all(profile.target_chunk_ids for profile in PROFILES)


def test_alcohol_test_refusal_requires_no_measured_value() -> None:
    from traffic_rag.query_understanding.rf15_leaf_policy import resolve_leaf_policy
    for query in ("ô tô không chấp hành yêu cầu kiểm tra nồng độ cồn", "ô tô từ chối kiểm tra nồng độ cồn"):
        decision = resolve_leaf_policy(intent="alcohol_violation", vehicle_type="car", query=query)
        assert decision.disposition == "answer"
        assert decision.evidence_profile_id == "alcohol_car_test_refusal"
    assert resolve_evidence_profile("alcohol_violation", "car", "ô tô có nồng độ cồn") is None


def test_spelled_out_alcohol_thresholds_preserve_strict_boundary() -> None:
    for query in ("ô tô nồng độ cồn vượt quá 80 miligam/100 mililít máu", "ô tô nồng độ cồn trên 0,4 miligam/1 lít khí thở"):
        assert resolve_evidence_profile("alcohol_violation", "car", query).profile_id == "alcohol_car_high"
    for query in ("ô tô nồng độ cồn dưới 80 miligam/100 mililít máu", "ô tô nồng độ cồn bằng 80 miligam/100 mililít máu", "ô tô nồng độ cồn chưa vượt quá 80 miligam/100 mililít máu"):
        assert resolve_evidence_profile("alcohol_violation", "car", query) is None


def test_vehicle_profile_requires_the_correct_approved_target() -> None:
    profile = resolve_evidence_profile("traffic_light_violation", "car", "o to vuot den do")
    assert profile is not None
    assert profile.profile_id == "traffic_light_car"
    assert profile_citation_issue(profile.profile_id, ["ND-168-2024::dieu_8::khoan_7::diem_c::0218"])
    assert profile_citation_issue(profile.profile_id, list(profile.target_chunk_ids)) is None


def test_profile_citation_accepts_same_legal_unit_from_another_chunk_build() -> None:
    assert profile_citation_issue(
        "speeding_car_over_20_to_35",
        ["ND-168-2024::dieu_6::khoan_6::diem_a::0121"],
    ) is None


def test_runtime_pins_same_legal_unit_when_chunk_sequence_changes() -> None:
    live_id = "ND-168-2024::dieu_6::khoan_6::diem_a::0121"
    retriever = type("Retriever", (), {"chunks_by_id": {live_id: {"chunk_id": live_id, "doc_id": "ND-168-2024"}}})()
    result = _pin_reviewed_profile_targets(
        {"retrieved_chunk_ids": [], "ranked_chunks": []},
        retriever=retriever,
        target_chunk_ids=("ND-168-2024::dieu_6::khoan_6::diem_a::0103",),
    )
    assert result["retrieved_chunk_ids"][0] == live_id
    assert result["filters"]["reviewed_profile_contract"]["target_chunk_ids"] == [live_id]


def test_runtime_resolves_each_profile_target_when_only_some_exact_ids_survive() -> None:
    exact_id = "LAW-TTATGTDB-2024-P1::dieu_9::khoan_2::0068"
    rebuilt_id = "ND-168-2024::dieu_6::khoan_6::diem_c::0140"
    retriever = type(
        "Retriever",
        (),
        {
            "chunks_by_id": {
                exact_id: {"chunk_id": exact_id, "doc_id": "LAW-TTATGTDB-2024-P1"},
                rebuilt_id: {"chunk_id": rebuilt_id, "doc_id": "ND-168-2024"},
            }
        },
    )()
    result = _pin_reviewed_profile_targets(
        {"retrieved_chunk_ids": [], "ranked_chunks": []},
        retriever=retriever,
        target_chunk_ids=(
            exact_id,
            "ND-168-2024::dieu_6::khoan_6::diem_c::0123",
        ),
    )
    assert result["filters"]["reviewed_profile_contract"]["target_chunk_ids"] == [exact_id, rebuilt_id]


def test_conditional_profiles_do_not_guess_missing_or_wrong_bands() -> None:
    assert resolve_evidence_profile("speeding", "motorcycle", "xe may vuot toc do 20 km/h") is None
    assert resolve_evidence_profile("speeding", "motorcycle", "xe may vuot toc do 21 km/h").profile_id == "speeding_motorcycle_over_20"
    assert resolve_evidence_profile("alcohol_violation", "car", "o to nong do con 0.5 mg/100mL mau") is None
    assert resolve_evidence_profile("alcohol_violation", "car", "o to nong do con 0.5 mg/L khi tho").profile_id == "alcohol_car_high"


def test_gold60_reviewed_penalty_bands_select_exact_profiles() -> None:
    speed_query = "Người điều khiển ô tô chạy quá tốc độ quy định từ 10 km/h đến 20 km/h bị phạt bao nhiêu?"
    speed_plan = plan_situation(speed_query)
    speed = resolve_evidence_profile("speeding", "car", speed_query, situation=speed_plan.situation)
    assert speed is not None
    assert speed.profile_id == "speeding_car_10_to_20"
    # The active corpus build uses sequence 0109 for this legal unit.  The
    # older 0095 id belonged to the pre-rebuild Gold snapshot.
    assert speed.target_chunk_ids == ("ND-168-2024::dieu_6::khoan_5::diem_dd::0109",)

    expired = resolve_evidence_profile(
        "expired_driver_license",
        "car",
        "Lái ô tô với GPLX đã hết hạn dưới một năm bị phạt bao nhiêu?",
    )
    assert expired is not None
    assert expired.profile_id == "expired_license_car_under_one_year"
    assert expired.target_chunk_ids == ("ND-168-2024::dieu_18::khoan_8::diem_a::0456",)
    assert resolve_evidence_profile(
        "expired_driver_license", "car", "GPLX ô tô hết hạn từ một năm trở lên"
    ) is None


def test_gold60_alcohol_intake_selects_reviewed_profiles_without_clarification() -> None:
    high = (
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô có nồng độ cồn "
        "vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở bị phạt bao nhiêu?"
    )
    refusal = (
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô không chấp hành "
        "yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt bao nhiêu?"
    )
    for query, expected_profile in (
        (high, "alcohol_car_high"),
        (refusal, "alcohol_car_test_refusal"),
    ):
        plan = plan_situation(query)
        assert plan.action == "proceed_with_caveat"
        profile = resolve_evidence_profile(
            "alcohol_violation", plan.situation.vehicle_type, query, situation=plan.situation
        )
        assert profile is not None
        assert profile.profile_id == expected_profile


def test_alcohol_low_high_comparison_owns_all_required_legal_units() -> None:
    profile = resolve_evidence_profile(
        "alcohol_violation",
        "car",
        "o to nong do con chua vuot 50 mg 100 ml mau khac vuot 80 mg 100 ml mau",
    )
    assert profile is not None
    assert profile.profile_id == "alcohol_car_low_high_comparison"
    assert len(profile.target_chunk_ids) == 3
    assert profile_citation_issue(profile.profile_id, [profile.target_chunk_ids[0]]) == "branch_wrong_evidence_profile"
    assert profile_citation_issue(profile.profile_id, list(profile.target_chunk_ids)) is None


def test_rf15_attaches_profile_only_when_the_branch_is_reviewed() -> None:
    red_light = plan_situation("vuot den do bi phat sao")
    assert [scenario.evidence_profile_id for scenario in red_light.scenarios] == ["traffic_light_car", "traffic_light_motorcycle"]
    speeding = plan_situation("vuot toc do 12 km/h phat sao")
    assert all(scenario.evidence_profile_id is None for scenario in speeding.scenarios)


def test_safe_retriever_exposes_profile_and_forces_its_target_chunk(tmp_path) -> None:
    target = "ND-168-2024::dieu_7::khoan_3::diem_a::0144"
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text(
        '\n'.join((
            '{"chunk_id":"%s","doc_id":"ND-168-2024","title":"ND 168","text":"xe may khong bat xi nhan khi re"}' % target,
            '{"chunk_id":"other","doc_id":"ND-168-2024","title":"ND 168","text":"noi dung khac"}',
        )) + '\n',
        encoding="utf-8",
    )
    retriever = RuntimeRetriever(RuntimeRetrieverConfig(variant=RETRIEVER_BM25_SAFE_ROUTER, chunks_path=chunks_path, top_k=2))

    result = retriever.retrieve("xe may khong bat xi nhan khi re bi phat sao")

    assert result["filters"]["evidence_profile_id"] == "turn_signal_motorcycle"
    assert result["filters"]["target_chunk_ids"] == [target]
    assert result["retrieved_chunk_ids"][0] == target
