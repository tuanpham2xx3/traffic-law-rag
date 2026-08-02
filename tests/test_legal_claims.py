from traffic_rag.runtime.legal_claims import (
    CLAIM_DECOMPOSITION_VERSION,
    EvidenceClaimPlan,
    build_evidence_claim_plan,
)


def test_empty_query_is_ambiguous() -> None:
    plan = build_evidence_claim_plan("  ")
    assert isinstance(plan, EvidenceClaimPlan)
    assert plan.disposition == "ambiguous"
    assert plan.reason_codes == ("empty_query",)


def test_two_top_level_claims_are_split_and_bounded() -> None:
    plan = build_evidence_claim_plan(
        "GPLX quốc tế có thời hạn tối đa bao lâu và phải mang giấy tờ gì?"
    )
    assert plan.disposition == "claims"
    assert [claim.claim_id for claim in plan.claims] == ["claim_1", "claim_2"]
    assert plan.claims[0].claim_type == "deadline"
    assert plan.claims[1].claim_type == "procedure"


def test_claim_preserves_max_bound_and_numeric_constraint() -> None:
    plan = build_evidence_claim_plan("GPLX quốc tế có thời hạn không quá 03 năm")
    claim = plan.claims[0]
    assert claim.polarity == "max_bound"
    assert "03 nam" in claim.numeric_constraints


def test_condition_and_exception_relations_are_explicit() -> None:
    plan = build_evidence_claim_plan(
        "Quy tắc chung khi cấp mới đăng ký xe là đưa xe đến kiểm tra và ngoại lệ đăng ký trực tuyến"
    )
    assert len(plan.claims) == 2
    assert plan.claims[1].relation == "exception_to"
    assert plan.claims[1].related_claim_id == "claim_1"


def test_legal_location_hints_are_extracted() -> None:
    plan = build_evidence_claim_plan("Điều 14 khoản 3 quy định điều kiện vượt xe thế nào?")
    assert plan.claims[0].legal_location_hints == ("dieu 14", "khoan 3")


def test_three_claims_are_supported() -> None:
    plan = build_evidence_claim_plan("thời hạn và giấy tờ và thủ tục đăng ký xe")
    assert len(plan.claims) == 3
    assert plan.claims[-1].claim_id == "claim_3"


def test_more_than_three_claims_fails_closed() -> None:
    plan = build_evidence_claim_plan("A và B và C và D")
    assert plan.disposition == "ambiguous"
    assert plan.reason_codes == ("claim_cap_exceeded",)


def test_short_fragments_are_not_falsely_decomposed() -> None:
    plan = build_evidence_claim_plan("xe máy và mũ")
    assert len(plan.claims) == 1
    assert plan.claims[0].text_span == "xe máy và mũ"


def test_as_dict_can_redact_text() -> None:
    plan = build_evidence_claim_plan("thời hạn GPLX là 03 năm")
    assert "text_span" not in plan.as_dict()["claims"][0]
    payload = plan.as_dict(include_text=False)
    assert payload["version"] == CLAIM_DECOMPOSITION_VERSION
    assert "text_span" not in payload["claims"][0]


def test_negative_required_phrase_is_preserved_as_negative_polarity() -> None:
    plan = build_evidence_claim_plan("không cần mang xe đến kiểm tra")
    assert plan.claims[0].polarity == "negative"
