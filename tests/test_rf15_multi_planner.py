from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan

def test_multi_direct_penalty_uses_two_shared_vehicle_cases() -> None:
    plan = build_legal_answer_plan("vuot den do va khong bat xi nhan bi phat sao")
    assert plan.decision == "branch_cases"
    assert [case.case_id for case in plan.cases] == ["vehicle_car", "vehicle_motorcycle"]
    assert all(len(case.issues) == 2 for case in plan.cases)

def test_actor_first_issue_blocks_vehicle_branch() -> None:
    plan = build_legal_answer_plan("nguoi ngoi sau khong doi mu bao hiem phat sao")
    assert plan.decision == "direct"
    assert plan.issues[0].family == "actor_first"


def test_mixed_helmet_and_passenger_issues_share_the_known_motorcycle_case() -> None:
    plan = build_legal_answer_plan("toi lai xe may cho 5 nguoi va khong doi mu bao hiem", assisted_vehicle_type="motorcycle")
    assert plan.decision == "branch_cases"
    assert [case.case_id for case in plan.cases] == ["vehicle_motorcycle"]
    assert len(plan.cases[0].issues) == 2
    assert all("khong doi mu" not in issue.retrieval_query or "cho qua so nguoi" not in issue.retrieval_query for issue in plan.cases[0].issues)
    assert plan.cases[0].issues[1].evidence_profile_id == "over_passenger_motorcycle"


def test_multi_issue_leaf_query_does_not_retain_sibling_red_light_words() -> None:
    plan = build_legal_answer_plan("toi cho xe may 5 nguoi va vuot den do", assisted_vehicle_type="motorcycle")
    passenger = next(issue for issue in plan.cases[0].issues if issue.profile_intent == "over_passenger_limit")
    assert "den do" not in passenger.retrieval_query.casefold()
    assert passenger.evidence_profile_id == "over_passenger_motorcycle"

def test_vehicle_subtype_blocks_common_vehicle_branch() -> None:
    plan = build_legal_answer_plan("xe tai vuot den do bi phat sao")
    assert plan.decision == "clarify"
    assert plan.issues[0].family == "subtype_first"

def test_procedure_is_direct_not_common_vehicle_branch() -> None:
    plan = build_legal_answer_plan("thu tuc dang ky xe nhu the nao")
    assert plan.decision == "direct"
    assert plan.issues[0].family == "procedure_direct"

def test_exact_location_bypasses_multi_issue_planner() -> None:
    assert build_legal_answer_plan("diem b khoan 1 Dieu 32 Nghi dinh 168 quy dinh gi").decision == "bypass"


def test_car_helmet_leaf_is_omitted_by_reviewed_not_applicable_policy() -> None:
    plan = build_legal_answer_plan("khong doi mu va vuot den do bi phat sao")
    car = next(case for case in plan.cases if case.vehicle_type == "car")
    assert [issue.profile_intent for issue in car.issues] == ["traffic_light_violation"]


def test_speeding_without_excess_is_clarify_before_retrieval() -> None:
    plan = build_legal_answer_plan("xe may vuot den do va chay qua toc do")
    motorcycle = next(case for case in plan.cases if case.vehicle_type == "motorcycle")
    speeding = next(issue for issue in motorcycle.issues if issue.profile_intent == "speeding")
    assert speeding.disposition == "clarify"
    assert speeding.blocking_slots == ("speed_excess_kmh",)
    assert speeding.retrieval_query is None


def test_single_turn_signal_question_requires_vehicle_type() -> None:
    plan = build_legal_answer_plan("Khong bat xi nhan khi re thi bi phat khong?")
    assert plan.decision == "clarify"
    assert plan.reason_codes == ("vehicle_type_required_for_reviewed_profile",)


def test_unreviewed_subtype_is_blocked_before_branching() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    plan = plan_situation("toi lai xe may keo vuot den do")
    assert plan.action == "unsupported_scope"


def test_validity_wording_enters_evidence_route_instead_of_hard_refusal() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    assert plan_situation("tu nam nao quy dinh vuot den do nay ap dung").action != "refuse_insufficient_source"


def test_validity_question_is_admitted_to_legal_answer_plan() -> None:
    plan = build_legal_answer_plan("Thông tư 79/2024/TT-BCA bãi bỏ Thông tư 24/2023 từ ngày nào?")
    assert plan.decision != "refuse"


def test_motorcycle_alias_never_matches_car_substring() -> None:
    from traffic_rag.query_understanding.rf15_planner import extract_situation

    assert extract_situation("toi chay mo to vuot den do").vehicle_type == "motorcycle"


def test_red_signal_and_written_passenger_count_are_detected() -> None:
    from traffic_rag.query_understanding.rf15_planner import extract_situation
    from traffic_rag.query_understanding.query_decomposer import detect_actions

    query = "Tôi chở xe máy năm người và vượt tín hiệu đỏ."
    assert set(detect_actions(query)) == {
        "chở quá số người quy định",
        "không chấp hành hiệu lệnh đèn tín hiệu giao thông",
    }
    assert extract_situation(query).violation_type == "red_light"


def test_bare_legal_reference_requires_document_clarification() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    assert plan_situation("Điều 7 khoản 3 điểm b ghi gì?").action == "ask_clarification"


def test_alcohol_without_measurement_requires_clarification() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    assert plan_situation("Tôi uống rượu và đi xe máy.").action == "ask_clarification"


def test_gold_reference_and_comparison_queries_do_not_request_vehicle_clarification() -> None:
    queries = (
        "Theo Nghị định 168, ô tô chạy quá tốc độ quy định trên 20 km/h đến 35 km/h bị phạt bao nhiêu?",
        "Ô tô có nồng độ cồn chưa vượt 50 mg/100 ml máu khác ngưỡng vượt 80 mg/100 ml máu thế nào?",
        "Xe mô tô có thời gian từ năm sản xuất trên 05 năm kiểm định khí thải ở đâu?",
        "Theo Luật Trật tự an toàn giao thông đường bộ, xe ưu tiên gồm đầy đủ những loại nào?",
    )
    plans = [build_legal_answer_plan(query) for query in queries]
    assert plans[0].decision == "branch_cases"
    assert plans[0].cases[0].issues[0].evidence_profile_id == "speeding_car_over_20_to_35"
    assert all(plan.decision == "direct" for plan in plans[1:])
    assert plans[1].issues[0].family == "comparison_direct"
    assert plans[1].issues[0].mode == "direct"
    assert plans[2].issues[0].mode == "procedure_direct"
    assert plans[3].issues[0].family == "reference_direct"
    assert plans[3].issues[0].mode == "direct"


def test_rental_license_condition_is_one_direct_reference_not_vehicle_branches() -> None:
    query = "Đơn vị cho thuê xe tự lái được giao xe cho người thuê khi giấy phép lái xe của họ đáp ứng điều kiện gì?"
    plan = build_legal_answer_plan(query)
    assert plan.decision == "direct"
    assert len(plan.issues) == 1
    assert plan.issues[0].family == "reference_direct"
    assert plan.issues[0].mode == "direct"

    from traffic_rag.query_understanding.rf15_planner import plan_situation
    situation_plan = plan_situation(query)
    assert situation_plan.action == "proceed_with_caveat"
    assert situation_plan.reason_codes == ("rental_license_reference",)


def test_expired_license_is_not_collapsed_into_no_license() -> None:
    query = "Lái ô tô với GPLX đã hết hạn dưới 01 năm bị phạt bao nhiêu theo Nghị định 168/2024/NĐ-CP?"
    plan = build_legal_answer_plan(query)
    assert plan.decision == "branch_cases"
    assert plan.issues[0].profile_intent == "expired_driver_license"
    assert plan.cases[0].issues[0].evidence_profile_id == "expired_license_car_under_one_year"
