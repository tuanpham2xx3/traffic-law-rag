from traffic_rag.query_understanding.rf15_scope_policy import classify_legal_scope


def test_profile_gap_uses_verified_retrieval_without_weakening_domain_boundaries() -> None:
    args = dict(violation_type="vehicle_law", issue_count=1, bypass=False,
                plan_action="proceed_with_caveat", release_aware=True,
                reviewed_profile_available=False)
    decision = classify_legal_scope(query="ô tô GPLX hết hạn dưới 01 năm bị phạt bao nhiêu", **args)
    assert decision.disposition == "evidence_candidate"
    assert decision.reason_code == "profile_gap_requires_evidence"
    foreign = classify_legal_scope(query="luật Mỹ phạt ô tô như nào", **args)
    assert foreign.disposition == "unsupported_scope"
    insurance = classify_legal_scope(query="cấp lại bảo hiểm ô tô bị mất", **args)
    assert insurance.classification == "corpus_gap"


def test_license_and_inspection_reference_does_not_require_sanction_profile() -> None:
    for query in (
        "đơn vị cho thuê xe tự lái được giao xe khi GPLX đáp ứng điều kiện gì",
        "GPLX cấp trước khi luật có hiệu lực có phải đổi ngay không",
        "xe mô tô kiểm định khí thải được cấp chứng nhận dạng nào",
        "GPLX quốc tế phải mang kèm giấy tờ gì",
    ):
        decision = classify_legal_scope(query=query, violation_type="vehicle_law", issue_count=1,
                                       bypass=False, plan_action="branch_scenarios", release_aware=True,
                                       allow_reference_retrieval=True)
        assert decision.reason_code == "legal_reference_requires_evidence"
        assert decision.disposition == "evidence_candidate"


def test_lost_insurance_policy_cannot_be_confused_with_inspection_certificate() -> None:
    decision = classify_legal_scope(
        query="thu tuc cap lai bao hiem o to bi mat gom nhung gi",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert (decision.classification, decision.disposition) == ("corpus_gap", "unsupported_scope")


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


def test_insurance_is_classified_as_corpus_gap() -> None:
    decision = classify_legal_scope(
        query="xe may khong co bao hiem bi phat the nao",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
    )
    assert decision.classification == "corpus_gap"
    assert decision.disposition == "unsupported_scope"
    assert decision.reason_code == "corpus_document_missing"


def test_foreign_law_and_live_data_are_distinct_gaps() -> None:
    foreign = classify_legal_scope(
        query="luat my phat vuot toc do the nao", violation_type=None, issue_count=0,
        bypass=False, plan_action="proceed_with_caveat",
    )
    live = classify_legal_scope(
        query="ho so cua toi con chinh xac bao nhieu diem", violation_type=None, issue_count=0,
        bypass=False, plan_action="proceed_with_caveat",
    )
    assert (foreign.classification, foreign.reason_code) == ("jurisdiction_gap", "unsupported_jurisdiction")
    assert (live.classification, live.reason_code) == ("live_data_gap", "live_data_required")


def test_release_known_missing_families_are_corpus_gaps_not_source_abstentions() -> None:
    for query in (
        "phi su dung duong bo nam 2026 cho xe con bao nhieu",
        "phi qua tram BOT Phap Van hom nay bao nhieu",
        "le phi doi bang lai quoc te hien nay bao nhieu",
    ):
        decision = classify_legal_scope(
            query=query, violation_type=None, issue_count=0, bypass=False,
            plan_action="proceed_with_caveat", release_aware=True,
        )
        assert (decision.classification, decision.reason_code) == (
            "corpus_gap", "corpus_document_missing"
        )


def test_known_non_traffic_legal_and_impossible_vehicle_requests_redirect_scope() -> None:
    for query in (
        "hop dong thue nha can nhung dieu khoan gi",
        "Nghi dinh 168 quy dinh o to bay chay tren duong bo the nao",
    ):
        decision = classify_legal_scope(
            query=query, violation_type=None, issue_count=0, bypass=False,
            plan_action="proceed_with_caveat", release_aware=True,
        )
        assert (decision.classification, decision.disposition, decision.reason_code) == (
            "scope_gap", None, "unsupported_domain"
        )


def test_release_scope_signals_preserve_vietnamese_unicode_input() -> None:
    decision = classify_legal_scope(
        query="Phí sử dụng đường bộ năm 2026 cho xe con là bao nhiêu?",
        violation_type=None,
        issue_count=0,
        bypass=False,
        plan_action="proceed_with_caveat",
        release_aware=True,
    )
    assert (decision.classification, decision.reason_code) == (
        "corpus_gap", "corpus_document_missing"
    )
