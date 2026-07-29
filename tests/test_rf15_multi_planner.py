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


def test_speeding_excess_survives_focused_leaf_query() -> None:
    plan = build_legal_answer_plan(
        "Toi di xe may vuot qua toc do 25 km/h, can ap dung quy dinh nao?",
        assisted_vehicle_type="motorcycle",
    )

    assert plan.decision == "branch_cases"
    assert len(plan.cases) == 1
    speeding = plan.cases[0].issues[0]
    assert speeding.disposition == "answer"
    assert speeding.evidence_profile_id == "speeding_motorcycle_over_20"
    assert speeding.retrieval_query is not None
    assert "vuot toc do 25 km/h" in speeding.retrieval_query


def test_alcohol_measurement_survives_focused_leaf_query() -> None:
    plan = build_legal_answer_plan(
        "o to co nong do con 0,5 mg/l bi phat sao",
        assisted_vehicle_type="car",
    )

    assert plan.decision == "branch_cases"
    assert len(plan.cases) == 1
    alcohol = plan.cases[0].issues[0]
    assert alcohol.disposition == "answer"
    assert alcohol.evidence_profile_id == "alcohol_car_high"
    assert alcohol.retrieval_query is not None
    assert "nong do con 0.5 mg/l" in alcohol.retrieval_query


def test_unreviewed_subtype_is_blocked_before_branching() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    plan = plan_situation("toi lai xe may keo vuot den do")
    assert plan.action == "unsupported_scope"


def test_validity_wording_blocks_penalty_branching() -> None:
    from traffic_rag.query_understanding.rf15_planner import plan_situation

    assert plan_situation("tu nam nao quy dinh vuot den do nay ap dung").action == "refuse_insufficient_source"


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
