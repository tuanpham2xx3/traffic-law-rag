"""Frozen controls for the shadow-only query-intent claim candidate.

These are contract/grammar controls, not legal accuracy or live benchmark cases.
Expected behavior is specified independently of the implementation.
"""

import json

import pytest

from traffic_rag.runtime.legal_claims import EvidenceClaimPlan, build_evidence_claim_plan
from traffic_rag.runtime.query_intent_claims import (
    build_query_intent_plan,
    query_intent_diagnostics,
)


def _semantic_claims(plan):
    claims = plan.as_dict(include_text=True)["claims"]
    return [{key: value for key, value in claim.items() if key != "decomposition_version"}
            for claim in claims]


@pytest.mark.parametrize("query", [
    "Người bị trừ hết điểm GPLX phải kiểm tra nội dung gì?",
    "Người lái xe phải mang giấy tờ nào?",
    "Chủ xe phải nộp lệ phí bao nhiêu?",
    "Người lái xe phải chờ bao lâu để kiểm tra phục hồi điểm GPLX?",
    "Nguoi lai xe phai mang giay to gi?",
])
def test_open_wh_question_does_not_assert_required_modality(query):
    plan = build_query_intent_plan(query)
    assert isinstance(plan, EvidenceClaimPlan)
    assert plan.disposition == "claims"
    assert len(plan.claims) == 1
    assert plan.claims[0].polarity == "affirmative"
    assert "phai" not in plan.claims[0].normalized_text.split()


@pytest.mark.parametrize("query", [
    "Người lái xe phải mang giấy phép lái xe.",
    "Chủ xe phải nộp lệ phí đăng ký xe.",
    "Người lái xe có phải mang giấy tờ không?",
    "Có phải chủ xe phải nộp lệ phí đăng ký xe không?",
    "Người lái xe không phải mang giấy tờ gì?",
    "Người lái xe không được mang giấy tờ nào?",
    "Cấm người lái xe phải mang giấy tờ gì?",
    "Người lái xe phải chờ tối thiểu bao lâu?",
    "Người lái xe phải chờ ít nhất 06 tháng?",
    "Người lái xe phải chờ không dưới 06 tháng?",
    "Chủ xe phải nộp lệ phí tối đa bao nhiêu?",
    "Chủ xe phải nộp lệ phí không quá 100000 đồng?",
    "Người lái xe phải chờ không vượt quá 06 tháng?",
])
def test_declaration_yes_no_negation_and_bounds_are_not_rewritten(query):
    original = build_evidence_claim_plan(query)
    candidate = build_query_intent_plan(query)
    assert candidate.disposition == original.disposition
    assert candidate.reason_codes == original.reason_codes
    assert _semantic_claims(candidate) == _semantic_claims(original)


@pytest.mark.parametrize("tail", [
    "ngưỡng đạt", "số câu", "thời gian", "mức phạt", "kết quả đạt", "thời hạn",
    "ngưỡng đạt thế nào", "số câu bao nhiêu", "thời gian bao nhiêu",
])
def test_exact_subjectless_attribute_tail_keeps_preceding_subject(tail):
    query = f"Người có GPLX A1 kiểm tra phục hồi điểm bằng mô phỏng và {tail}?"
    plan = build_query_intent_plan(query)
    assert plan.disposition == "claims"
    assert len(plan.claims) == 1
    assert "gplx a1" in plan.claims[0].normalized_text
    assert "mo phong" in plan.claims[0].normalized_text
    assert tail.rstrip("?") in plan.claims[0].text_span


@pytest.mark.parametrize("query", [
    "Người lái xe máy phải mang giấy tờ gì và chủ xe ô tô phải nộp lệ phí bao nhiêu?",
    "Người lái xe máy kiểm tra phục hồi điểm và người lái ô tô kiểm tra thời gian bao nhiêu?",
    "Người lái xe máy kiểm tra mô phỏng và thời hạn đăng ký xe ô tô thế nào?",
    "Người lái xe máy kiểm tra mô phỏng và số câu của người lái ô tô bao nhiêu?",
])
def test_independent_subject_action_or_nonexact_tail_is_not_merged(query):
    original = build_evidence_claim_plan(query)
    candidate = build_query_intent_plan(query)
    assert len(original.claims) == 2
    assert len(candidate.claims) == 2
    # Each branch retains its own vehicle/actor rather than borrowing the first.
    for before, after in zip(original.claims, candidate.claims):
        assert set(before.normalized_terms) <= set(after.normalized_terms)
        assert before.legal_location_hints == after.legal_location_hints
        assert before.numeric_constraints == after.numeric_constraints


@pytest.mark.parametrize("query", [
    "Người bị trừ hết điểm GPLX kiểm tra phục hồi điểm thế nào?",
    "Hành vi trừ điểm GPLX được quy định thế nào?",
    "Thời hạn đăng ký xe và bị trừ hết điểm GPLX xử lý thế nào?",
])
def test_point_subtraction_is_not_an_exception(query):
    plan = build_query_intent_plan(query)
    assert plan.disposition == "claims"
    subtraction = [claim for claim in plan.claims if "tru" in claim.normalized_text.split()]
    assert subtraction
    assert all(claim.claim_type != "exception" for claim in subtraction)
    assert all(claim.relation != "exception_to" for claim in subtraction)
    assert all("tru" in claim.normalized_text.split() for claim in subtraction)


@pytest.mark.parametrize("query", [
    "Người lái xe phải mang giấy tờ, trừ trường hợp đăng ký trực tuyến?",
    "Người lái xe phải mang giấy tờ, ngoại trừ xe đăng ký trực tuyến?",
    "Thời hạn đăng ký xe và ngoại trừ trường hợp xe đăng ký trực tuyến?",
])
def test_real_exception_is_retained(query):
    original = build_evidence_claim_plan(query)
    candidate = build_query_intent_plan(query)
    assert _semantic_claims(candidate) == _semantic_claims(original)
    assert any(claim.claim_type == "exception" for claim in candidate.claims)


def test_wh_rewrite_retains_locations_numeric_values_and_distinctive_terms():
    query = "Người có GPLX A1 theo Điều 6 khoản 4 phải chờ 06 tháng và thời hạn?"
    plan = build_query_intent_plan(query)
    assert len(plan.claims) == 1
    assert plan.claims[0].legal_location_hints == ("dieu 6", "khoan 4")
    assert plan.claims[0].numeric_constraints == ("06 thang",)
    assert "gplx a1" in plan.claims[0].normalized_text
    assert "thoi han" in plan.claims[0].normalized_text


def test_wh_word_does_not_make_every_phai_token_a_modal():
    query = "Xe máy đi bên phải đường phải mang giấy tờ gì?"
    plan = build_query_intent_plan(query)
    assert "ben phai" in plan.claims[0].normalized_text
    assert plan.claims[0].normalized_text.split().count("phai") == 1


@pytest.mark.parametrize("query", ["", "  ", "A và B và C và D"])
def test_ambiguous_original_stays_fail_closed(query):
    original = build_evidence_claim_plan(query)
    candidate = build_query_intent_plan(query)
    assert original.disposition == "ambiguous"
    assert candidate.disposition == "ambiguous"
    assert candidate.reason_codes == original.reason_codes


def test_diagnostics_preserve_original_and_serializable_candidate_without_mutation():
    query = "Người có GPLX A1 phải kiểm tra nội dung gì và ngưỡng đạt?"
    before = build_evidence_claim_plan(query).as_dict(include_text=True)
    diagnostics = query_intent_diagnostics(query)
    assert {"version", "original_plan", "candidate_plan", "changes"} <= set(diagnostics)
    assert diagnostics.get("shadow_only", True) is True
    assert isinstance(diagnostics["version"], str) and diagnostics["version"]
    assert diagnostics["original_plan"] == before
    assert diagnostics["candidate_plan"] == build_query_intent_plan(query).as_dict(include_text=True)
    assert diagnostics["changes"]
    assert all("text_span" in claim and "normalized_text" in claim
               for plan_name in ("original_plan", "candidate_plan")
               for claim in diagnostics[plan_name]["claims"])
    json.dumps(diagnostics, ensure_ascii=False)
    assert build_evidence_claim_plan(query).as_dict(include_text=True) == before


def test_unchanged_query_has_no_diagnostic_change():
    diagnostics = query_intent_diagnostics("Người lái xe phải mang giấy phép lái xe.")
    assert not diagnostics["changes"]
