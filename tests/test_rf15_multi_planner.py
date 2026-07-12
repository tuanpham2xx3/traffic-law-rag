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
