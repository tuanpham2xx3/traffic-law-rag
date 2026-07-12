"""Authoritative RF15-MI issue planner; no runtime execution in M0."""
from __future__ import annotations

from .rf15_planner import CAR_LABEL, MOTORCYCLE_LABEL
from .rf15_schema import AnswerCase, LegalAnswerPlan, PlannedIssue
from .legal_evidence_profiles import resolve_evidence_profile
from .scenario_schema import QUERY_EXACT_CITATION, QUERY_VALIDITY
from .situation_parser import parse_situation
from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

MAX_ISSUES = 3
DIRECT_PENALTY_TERMS = ("đèn", "tốc độ", "tín hiệu", "ngược chiều", "chuyển làn")
ACTOR_FIRST_TERMS = ("mũ", "chở", "người ngồi sau")
LOCATION_FIRST_TERMS = ("cao tốc", "dừng", "đỗ", "hầm", "vượt xe", "nhường")
PROCEDURE_TERMS = ("đăng ký", "biển số", "giấy phép", "phục hồi điểm", "kiểm định", "cải tạo")
SUBTYPE_TERMS = ("xe dien", "xe tai", "xe khach", "xe buyt", "chuyen dung", "may keo", "xe dap")

def _family(action: str, query: str, *, has_actor: bool) -> tuple[str, str]:
    folded = action.casefold()
    action_folded = strip_vietnamese_accents(action)
    query_folded = strip_vietnamese_accents(query)
    if any(term in query_folded for term in SUBTYPE_TERMS): return "subtype_first", "clarify"
    # Carrying passengers requires a liable actor but the applicable sanction
    # also varies by vehicle class. It therefore shares the bounded vehicle
    # axis with other traffic violations; other actor-first families retain
    # their established direct treatment.
    if any(term in folded for term in ACTOR_FIRST_TERMS):
        return "actor_first", ("branch_common_vehicle" if "cho" in action_folded else "direct") if has_actor else "clarify"
    if any(term in folded for term in LOCATION_FIRST_TERMS): return "location_first", "clarify"
    if any(term in folded for term in PROCEDURE_TERMS): return "procedure_direct", "procedure_direct"
    if any(term in folded for term in DIRECT_PENALTY_TERMS): return "direct_penalty_common_vehicle", "branch_common_vehicle"
    return "direct_penalty_common_vehicle", "branch_common_vehicle"

def build_legal_answer_plan(query: str, *, query_date: str | None = None, assisted_vehicle_type: str | None = None) -> LegalAnswerPlan:
    parsed = parse_situation(query, query_date=query_date)
    if parsed.query_type in {QUERY_EXACT_CITATION, QUERY_VALIDITY}:
        return LegalAnswerPlan("bypass", reason_codes=("exact_or_validity_bypass",))
    if len(parsed.issues) > MAX_ISSUES:
        return LegalAnswerPlan("clarify", reason_codes=("issue_cap_exceeded",))
    issues = tuple(PlannedIssue(issue.issue_id, issue.action, *_family(issue.action, query, has_actor=bool(issue.actor)), issue.retrieval_query) for issue in parsed.issues)
    if not issues and any(term in strip_vietnamese_accents(query) for term in ("thu tuc", "dang ky", "bien so", "nop phat", "tra cuu")):
        return LegalAnswerPlan("direct", issues=(PlannedIssue("procedure_1", "procedure", "procedure_direct", "procedure_direct", query),), reason_codes=("procedure_direct",))
    if not issues:
        return LegalAnswerPlan("clarify", reason_codes=("no_decomposed_issue",))
    modes = {issue.mode for issue in issues}
    if modes == {"branch_common_vehicle"}:
        vehicle_cases = (
            ((f"vehicle_{assisted_vehicle_type}", CAR_LABEL if assisted_vehicle_type == "car" else MOTORCYCLE_LABEL, assisted_vehicle_type),)
            if assisted_vehicle_type in {"car", "motorcycle"}
            else (("vehicle_car", CAR_LABEL, "car"), ("vehicle_motorcycle", MOTORCYCLE_LABEL, "motorcycle"))
        )
        cases = tuple(
            AnswerCase(case_id, label, vehicle, tuple(
                PlannedIssue(
                    issue.issue_id, issue.action, issue.family, issue.mode,
                    f"{label} {issue.retrieval_query}",
                    evidence_profile_id=profile.profile_id if (profile := resolve_evidence_profile(None, vehicle, f"{label} {issue.retrieval_query}")) else None,
                )
                for issue in issues
            ))
            for case_id, label, vehicle in vehicle_cases
        )
        return LegalAnswerPlan("branch_cases", issues=issues, cases=cases, reason_codes=("shared_vehicle_axis",))
    if "clarify" in modes:
        return LegalAnswerPlan("clarify", issues=issues, reason_codes=("actor_or_location_blocking_slot",))
    return LegalAnswerPlan("direct", issues=issues, reason_codes=("procedure_or_direct",))
