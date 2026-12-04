from traffic_rag.query_understanding.rf15_flags import RF15Flags
from traffic_rag.query_understanding.rf15_planner import CAR_LABEL, MOTORCYCLE_LABEL, extract_situation, plan_situation
from traffic_rag.query_understanding.scenario_router import build_scenario_route


def test_speeding_without_vehicle_branches_deterministically() -> None:
    plan = plan_situation("vuot toc do 12 km/h phat sao")
    assert plan.action == "branch_scenarios"
    assert [item.scenario_id for item in plan.scenarios] == ["speeding_car_12", "speeding_motorcycle_12"]
    assert all("12 km/h" in item.retrieval_query for item in plan.scenarios)


def test_explicit_vuot_dung_kmh_is_a_speed_excess_not_generic_legal_text() -> None:
    plan = plan_situation("Tôi đi xe máy vượt đúng 20 km/h thì xử lý thế nào?")
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.vehicle_type == "motorcycle"
    assert plan.situation.speed_excess_kmh == 20


def test_red_light_without_vehicle_branches_into_labeled_vehicle_cases() -> None:
    plan = plan_situation("vuot den do bi phat sao")
    assert plan.action == "branch_scenarios"
    assert [item.scenario_id for item in plan.scenarios] == ["red_light_car", "red_light_motorcycle"]
    assert [item.label for item in plan.scenarios] == [CAR_LABEL, MOTORCYCLE_LABEL]


def test_generic_vehicle_law_without_vehicle_branches_common_cases() -> None:
    plan = plan_situation("khong bat xi nhan khi re bi phat sao")
    assert plan.action == "branch_scenarios"
    assert [item.scenario_id for item in plan.scenarios] == ["vehicle_law_car", "vehicle_law_motorcycle"]


def test_missing_speed_and_alcohol_unit_are_blocking() -> None:
    assert plan_situation("vuot toc do bi phat sao").action == "ask_clarification"
    assert plan_situation("0.3 con bi phat sao").action == "ask_clarification"


def test_electric_and_heavy_vehicle_terms_never_use_car_motorcycle_branch() -> None:
    for query in ("xe may dien vuot den do phat sao", "xe tai vuot toc do 12 km/h phat sao"):
        plan = plan_situation(query)
        assert plan.action == "unsupported_scope"
        assert "unreviewed_vehicle_subtype" in plan.reason_codes


def test_lai_xe_tai_duong_does_not_false_positive_as_xe_tai() -> None:
    plan = plan_situation("Tôi điều khiển ô tô mà không có giấy phép lái xe tại đường một chiều")
    assert plan.situation.vehicle_type == "car"


def test_alcohol_requires_vehicle_value_and_unit_in_one_clarification() -> None:
    plan = plan_situation("0.3 mg/l con bi phat sao")
    assert plan.action == "ask_clarification"
    assert set(plan.reason_codes) == {"vehicle_type_missing"}
    plan = plan_situation("toi lai o to 0.3 mg/l con bi phat sao")
    assert plan.action == "proceed_with_caveat"


def test_rf15_router_never_delegates_blocking_raw_query() -> None:
    route = build_scenario_route("vuot toc do bi phat sao", rf15_flags=RF15Flags(enabled=True))
    assert route.decision == "rf15_ask_clarification"
    assert route.retrieval_queries == ()


def test_rf15_kill_switch_preserves_existing_router() -> None:
    route = build_scenario_route("vuot toc do bi phat sao", rf15_flags=RF15Flags(enabled=True, kill_switch=True))
    assert route.decision == "fallback_safe_router"


def test_historical_or_transition_question_reaches_evidence_route() -> None:
    plan = plan_situation("vuot toc do truoc nam 2025 phat sao")
    assert plan.action == "proceed_with_caveat"
    assert plan.reason_codes == ("validity_evidence_required",)


def test_exact_legal_location_bypasses_rf15() -> None:
    query = "diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi"
    route = build_scenario_route(query, rf15_flags=RF15Flags(enabled=True))
    assert route.decision == "bypass_legal_location"
    assert route.retrieval_queries == (query,)


def test_rf15_is_disabled_by_default(monkeypatch) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ENABLED", raising=False)
    assert RF15Flags.from_env().enabled is False


def test_rf15_serve_mode_enables_runtime_when_legacy_switch_is_omitted(monkeypatch) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_RF15_ENABLED", raising=False)
    monkeypatch.setenv("TRAFFIC_RAG_RF15_MODE", "serve")
    assert RF15Flags.from_env().enabled is True


def test_rf15_explicit_disable_overrides_serve_mode(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_ENABLED", "false")
    monkeypatch.setenv("TRAFFIC_RAG_RF15_MODE", "serve")
    assert RF15Flags.from_env().enabled is False


def test_rf15_legal_candidate_is_default_off(monkeypatch) -> None:
    monkeypatch.delenv("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE", raising=False)
    flags = RF15Flags.from_env()
    assert flags.legal_candidate_mode == "off"
    assert flags.legal_candidate_enabled is False


def test_rf15_legal_candidate_serve_and_kill_switch(monkeypatch) -> None:
    monkeypatch.setenv("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE", "serve")
    monkeypatch.setenv("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_KILL_SWITCH", "true")
    flags = RF15Flags.from_env()
    assert flags.legal_candidate_mode == "serve"
    assert flags.legal_candidate_enabled is False


def test_speed_band_wording_extracts_strict_lower_bound() -> None:
    query = "Người điều khiển xe ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt bao nhiêu?"
    plan = plan_situation(query)
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.vehicle_type == "car"
    assert 20 < plan.situation.speed_excess_kmh < 21


def test_speed_band_is_a_complete_slot_for_leaf_policy() -> None:
    from traffic_rag.query_understanding.rf15_leaf_policy import _first_missing_material_slots
    from traffic_rag.query_understanding.rf15_schema import TrafficSituation

    situation = TrafficSituation(
        violation_type="speeding",
        vehicle_type="car",
        speed_excess_lower_kmh=20,
        speed_excess_upper_kmh=35,
        speed_excess_lower_inclusive=False,
        speed_excess_upper_inclusive=True,
    )
    assert situation.has_speed_excess is True
    assert _first_missing_material_slots((type("P", (), {"minimum_speed_excess_kmh": 20, "maximum_speed_excess_kmh": 35})(),), "", situation=situation) == ()


def test_alcohol_threshold_comparison_is_not_misclassified_as_speeding() -> None:
    situation = extract_situation(
        "Ô tô có nồng độ cồn chưa vượt 50 mg/100 ml máu khác ngưỡng vượt 80 mg/100 ml máu thế nào?"
    )
    assert situation.violation_type == "alcohol"
    assert situation.speed_excess_kmh is None


def test_official_alcohol_threshold_words_ignore_decree_number_and_keep_unit() -> None:
    plan = plan_situation(
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô có nồng độ cồn "
        "vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở "
        "bị phạt tiền bao nhiêu?"
    )
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.violation_type == "alcohol"
    assert plan.situation.vehicle_type == "car"
    assert plan.situation.alcohol_value == 80
    assert plan.situation.alcohol_unit == "blood_mg_100ml"


def test_refusing_alcohol_test_does_not_require_a_measurement() -> None:
    plan = plan_situation(
        "Theo Nghị định 168/2024/NĐ-CP, người điều khiển xe ô tô không chấp hành "
        "yêu cầu kiểm tra nồng độ cồn của người thi hành công vụ bị phạt bao nhiêu?"
    )
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.violation_type == "alcohol"
    assert plan.situation.vehicle_type == "car"


def test_non_speed_license_limit_wording_is_not_a_speeding_case() -> None:
    plan = plan_situation(
        "GPLX hạng A1 cấp trước ngày Luật mới có hiệu lực khi đổi, cấp lại sẽ thành "
        "hạng nào và bị giới hạn ra sao?"
    )
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.violation_type != "speeding"


def test_qua_toc_do_dung_value_is_extracted() -> None:
    plan = plan_situation(
        "Nếu ô tô chạy quá tốc độ đúng 20 km/h thì áp dụng mức nào?"
    )
    assert plan.action == "proceed_with_caveat"
    assert plan.situation.speed_excess_kmh == 20
