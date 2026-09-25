from traffic_rag.query_understanding.rf15_scope_policy import classify_legal_scope


def test_reviewed_leaf_contract_bypasses_generic_named_document_firewall() -> None:
    decision = classify_legal_scope(
        query="Đối với xe máy không bật tín hiệu báo rẽ mức phạt Nghị định 168/2024",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="ask_clarification",
        reviewed_contract=True,
    )
    assert decision.classification == "reviewed"
    assert decision.disposition is None
    assert decision.reason_code == "reviewed_leaf_contract"


def test_unrecognized_legal_claim_becomes_evidence_candidate_not_generic_route() -> None:
    decision = classify_legal_scope(
        query="Nguoi lai xe hoi khong cai day an toan bi xu phat ra sao?",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "legal_candidate"
    assert decision.disposition == "evidence_candidate"


def test_nonlegal_traffic_conversation_remains_eligible_for_generic_route() -> None:
    decision = classify_legal_scope(
        query="Xe may mau nao dep?", violation_type=None, issue_count=0, bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "non_legal"
    assert decision.disposition is None


def test_recognized_or_bypass_requests_are_not_reclassified_as_unknown() -> None:
    recognized = classify_legal_scope(
        query="toi vuot den do", violation_type="red_light", issue_count=1, bypass=False,
        plan_action="proceed_with_caveat",
    )
    bypass = classify_legal_scope(
        query="Dieu 7 Nghi dinh 168", violation_type=None, issue_count=0, bypass=True,
        plan_action="proceed_with_caveat",
    )
    assert recognized.classification == "reviewed_candidate"
    assert bypass.classification == "reviewed"


def test_recognized_action_without_issue_contract_is_not_generic_fallback() -> None:
    decision = classify_legal_scope(
        query="xe may dang kiem co can khong",
        violation_type="vehicle_law",
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "legal_candidate"
    assert decision.disposition == "evidence_candidate"


def test_vietnamese_compulsory_insurance_uses_evidence_candidate() -> None:
    decision = classify_legal_scope(
        query="xe may khong co bao hiem bi phat the nao",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "legal_candidate"
    assert decision.disposition == "evidence_candidate"


def test_explicit_foreign_law_stays_hard_blocked() -> None:
    decision = classify_legal_scope(
        query="luat my quy dinh bao hiem xe may the nao",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "hard_unsupported"
    assert decision.disposition == "unsupported_scope"


def test_named_law_lookup_without_decomposed_action_uses_evidence_candidate() -> None:
    for query in (
        "Theo Luật Đường bộ 2024, hãy liệt kê các thành phần của đường bộ và công trình đường bộ?",
        "Theo Thông tư 65/2024/TT-BCA, tổ chức cá nhân báo cáo về cơ quan nào?",
        "Khái niệm trật tự an toàn giao thông được định nghĩa như thế nào trong Luật 2024?",
    ):
        decision = classify_legal_scope(
            query=query,
            violation_type=None,
            issue_count=0,
            bypass=False,
            plan_action="proceed_with_caveat",
        )
        assert decision.classification == "legal_candidate"
        assert decision.disposition == "evidence_candidate"


def test_hard_unsupported_precedes_planner_clarification() -> None:
    decision = classify_legal_scope(
        query="Luật Mỹ quy định xe máy không có bảo hiểm thế nào?",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="ask_clarification",
    )
    assert decision.classification == "hard_unsupported"
    assert decision.disposition == "unsupported_scope"


def test_named_amendment_lookup_uses_evidence_instead_of_pre_retrieval_refusal() -> None:
    decision = classify_legal_scope(
        query="Thông tư 79/2024/TT-BCA bãi bỏ điều khoản nào của Thông tư 28/2024/TT-BCA?",
        violation_type=None,
        issue_count=1,
        bypass=True,
        plan_action="refuse_insufficient_source",
    )
    assert decision.classification == "legal_candidate"
    assert decision.disposition == "evidence_candidate"
    assert decision.reason_code == "named_legal_lookup_requires_evidence"


def test_named_law_list_with_parser_issue_does_not_force_clarification() -> None:
    decision = classify_legal_scope(
        query="Theo Luật Trật tự an toàn giao thông, liệt kê các trường hợp phải giảm tốc độ.",
        violation_type=None,
        issue_count=1,
        bypass=False,
        plan_action="ask_clarification",
    )
    assert decision.classification == "legal_candidate"
    assert decision.disposition == "evidence_candidate"
    assert decision.reason_code == "named_legal_lookup_requires_evidence"


def test_road_infrastructure_questions_are_evidence_candidates() -> None:
    for query in (
        "Hệ thống quản lý giao thông thông minh phục vụ vận hành kết cấu hạ tầng đường bộ thế nào?",
        "Trồng cây trong hành lang an toàn đường bộ cần làm gì để tránh cây gãy đổ?",
    ):
        decision = classify_legal_scope(
            query=query, violation_type=None, issue_count=0, bypass=False,
            plan_action="proceed_with_caveat",
        )
        assert decision.disposition == "evidence_candidate"


def test_unprofiled_specialized_and_passenger_transport_topics_use_evidence_candidate() -> None:
    for query in (
        "xe may chuyen dung co toc do thiet ke thap di vao cao toc bi phat bao nhieu",
        "xe o to cho hanh khach tren 300 km cho qua so nguoi bi phat bao nhieu",
        "xe may kinh doanh van tai khong mang bao hiem bat buoc bi phat bao nhieu",
    ):
        decision = classify_legal_scope(
            query=query,
            violation_type="vehicle_law",
            issue_count=1,
            bypass=False,
            plan_action="proceed_with_caveat",
        )
        assert decision.classification == "legal_candidate"
        assert decision.disposition == "evidence_candidate"
