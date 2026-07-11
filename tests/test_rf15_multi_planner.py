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
