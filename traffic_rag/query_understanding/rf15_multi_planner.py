"""Authoritative RF15-MI issue planner; no runtime execution in M0."""
from __future__ import annotations

import re

from .rf15_planner import CAR_LABEL, MOTORCYCLE_LABEL, extract_situation
from .rf15_schema import AnswerCase, LegalAnswerPlan, PlannedIssue, TrafficSituation
from .legal_evidence_profiles import profile_intent_for_action, profile_intent_for_v2_intent
from .parser_v2.schema import Intent, ParseResultV2
from .rf15_leaf_policy import resolve_leaf_policy
from .scenario_schema import QUERY_EXACT_CITATION, QUERY_VALIDITY, ScenarioParseResult
from .situation_parser import parse_situation
from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

MAX_ISSUES = 3
DIRECT_PENALTY_TERMS = ("đèn", "tốc độ", "tín hiệu", "ngược chiều", "chuyển làn")
ACTOR_FIRST_TERMS = ("mũ", "chở", "người ngồi sau")
LOCATION_FIRST_TERMS = ("cao tốc", "dừng", "đỗ", "hầm", "vượt xe", "nhường")
PROCEDURE_TERMS = ("đăng ký", "biển số", "giấy phép", "phục hồi điểm", "kiểm định", "cải tạo", "kiem dinh")
SUBTYPE_TERMS = ("xe dien", "xe tai", "xe khach", "xe buyt", "may keo")

def _family(action: str, query: str, *, has_actor: bool, profile_intent: str | None = None, quantity_count: int = 0) -> tuple[str, str]:
    folded = action.casefold()
    action_folded = strip_vietnamese_accents(action)
    query_folded = strip_vietnamese_accents(query)
    if "thue xe tu lai" in action_folded and "giay phep lai xe" in action_folded:
        return "reference_direct", "direct"
    if profile_intent == "expired_driver_license":
        return "direct_penalty_common_vehicle", "branch_common_vehicle"
    if "danh sach xe uu tien" in action_folded:
        return "reference_direct", "direct"
    if profile_intent == "alcohol_violation" and (
        quantity_count >= 2
        or (quantity_count < 0 and len(re.findall(r"\d+(?:[,.]\d+)?", query_folded)) >= 2)
    ):
        return "comparison_direct", "direct"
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


def _focused_leaf_query(*, label: str, issue: object) -> str:
    """Build a leaf-only retrieval query without sibling issue wording."""
    vehicle_type = tuple(getattr(issue, "vehicle_type", ()) or ())
    actor = tuple(getattr(issue, "actor", ()) or ())
    conditions = tuple(getattr(issue, "conditions", ()) or ())
    exceptions = tuple(getattr(issue, "exceptions", ()) or ())
    action = str(getattr(issue, "action", "") or "")
    parts = (label, *vehicle_type, *actor, action, *conditions, *exceptions, "muc phat Nghi dinh 168 2024")
    return " ".join(dict.fromkeys(part.strip() for part in parts if isinstance(part, str) and part.strip()))

def build_legal_answer_plan(
    query: str,
    *,
    query_date: str | None = None,
    assisted_vehicle_type: str | None = None,
    parse_result: ScenarioParseResult | None = None,
    situation: TrafficSituation | None = None,
    v2_result: ParseResultV2 | None = None,
) -> LegalAnswerPlan:
    """Build a plan from supplied request-scoped parses when available.

    The optional objects are the single-parse plumbing contract.  Legacy
    callers remain compatible, while runtime callers can guarantee that no
    planner reparses the same raw query.
    """
    parsed = parse_result or parse_situation(query, query_date=query_date)
    # The deterministic RF15 parser is authoritative for an explicit vehicle
    # in the raw request. The optional assistant may supply the same canonical
    # slot when rules could not recognise a user-provided vehicle alias.
    root_situation = situation or extract_situation(query)
    effective_vehicle_type = assisted_vehicle_type or root_situation.vehicle_type
    if parsed.query_type == QUERY_EXACT_CITATION:
        return LegalAnswerPlan("bypass", reason_codes=("exact_or_validity_bypass",))
    if parsed.query_type == QUERY_VALIDITY:
        return LegalAnswerPlan(
            "direct",
            issues=(PlannedIssue(
                "validity_1",
                query,
                "validity_direct",
                "direct",
                query,
                profile_intent="validity_transition",
            ),),
            reason_codes=("validity_evidence_required",),
        )
    if len(parsed.issues) > MAX_ISSUES:
        return LegalAnswerPlan("clarify", reason_codes=("issue_cap_exceeded",))
    v2_by_id = {issue.issue_id: issue for issue in v2_result.issues} if v2_result is not None else {}
    query_folded = strip_vietnamese_accents(query)
    issues_list = []
    for issue in parsed.issues:
        typed_issue = v2_by_id.get(issue.issue_id)
        if typed_issue is not None:
            profile_intent = profile_intent_for_v2_intent(typed_issue.intent)
            if typed_issue.intent == Intent.DRIVER_LICENSE:
                if any(term in query_folded for term in ("con hieu luc", "het hieu luc", "mat hieu luc")) and not any(
                    term in query_folded for term in ("bi phat", "xu phat", "phat tien", "muc phat")
                ):
                    profile_intent = None
                elif "het han" in query_folded:
                    profile_intent = "expired_driver_license"
        else:
            profile_intent = profile_intent_for_action(issue.action)
        issues_list.append(PlannedIssue(
            issue.issue_id,
            issue.action,
            *_family(
                issue.action,
                query,
                has_actor=bool(issue.actor),
                profile_intent=profile_intent,
                quantity_count=len(typed_issue.quantities) if typed_issue is not None else -1,
            ),
            issue.retrieval_query,
            profile_intent=profile_intent,
        ))
    issues = tuple(issues_list)
    if not issues and any(term in strip_vietnamese_accents(query) for term in ("thu tuc", "dang ky", "bien so", "nop phat", "tra cuu")):
        return LegalAnswerPlan("direct", issues=(PlannedIssue("procedure_1", "procedure", "procedure_direct", "procedure_direct", query),), reason_codes=("procedure_direct",))
    if not issues:
        # Natural-language traffic questions are often terse, colloquial, or
        # omit a slot that is not required for a useful first answer (for
        # example: "boc dau phat may", "cho 5 nguoi", or a greeting followed
        # by a legal topic).  Do not interrupt the conversation with an empty
        # clarification payload.  The scope firewall still rejects explicit
        # unsupported domains; this branch only opts into the normal evidence
        # route so the assistant can answer generally and invite details.
        return LegalAnswerPlan(
            "direct",
            issues=(PlannedIssue("conversation_fallback", "unclassified", "conversation_fallback", "direct", query),),
            reason_codes=("soft_intent_fallback",),
        )
    modes = {issue.mode for issue in issues}
    if "clarify" in modes:
        return LegalAnswerPlan("clarify", issues=issues, reason_codes=("actor_or_location_blocking_slot",))
    # A multi-action case with one reviewed vehicle-dependent leaf must keep
    # compatible direct leaves in the same bounded vehicle case. Otherwise a
    # helmet/passenger pair falls through to one generic direct retrieval.
    if "branch_common_vehicle" in modes and modes <= {"branch_common_vehicle", "direct"}:
        # A single turn-signal question has no safe vehicle-independent
        # answer in the reviewed registry: only the motorcycle profile is
        # approved.  Ask for the missing axis instead of silently selecting
        # the motorcycle leaf.  Multi-issue questions retain the existing
        # partial branch behavior so a verified red-light leaf is not lost.
        if (
            effective_vehicle_type is None
            and len(issues) == 1
            and issues[0].profile_intent == "missing_turn_signal_penalty"
        ):
            return LegalAnswerPlan(
                "clarify",
                issues=issues,
                reason_codes=("vehicle_type_required_for_reviewed_profile",),
            )
        vehicle_cases = (
            ((f"vehicle_{effective_vehicle_type}", {"car": CAR_LABEL, "motorcycle": MOTORCYCLE_LABEL, "bicycle": "Đối với xe đạp", "specialized": "Đối với xe chuyên dùng"}[effective_vehicle_type], effective_vehicle_type),)
            if effective_vehicle_type in {"car", "motorcycle", "bicycle", "specialized"}
            else (("vehicle_car", CAR_LABEL, "car"), ("vehicle_motorcycle", MOTORCYCLE_LABEL, "motorcycle"))
        )

        parsed_by_id = {issue.issue_id: issue for issue in parsed.issues}
        def case_issue(issue: PlannedIssue, *, label: str, vehicle: str) -> PlannedIssue:
            focused_query = _focused_leaf_query(label=label, issue=parsed_by_id[issue.issue_id])
            if issue.profile_intent == "expired_driver_license" and re.search(r"\bduoi\s+(?:0?1|mot)\s+nam\b", query_folded):
                focused_query = f"{focused_query} giay phep lai xe het han duoi 01 nam"
            if issue.profile_intent == "speeding" and root_situation.speed_excess_kmh is not None:
                focused_query = f"{focused_query} vuot toc do {root_situation.speed_excess_kmh:g} km/h"
            elif (
                issue.profile_intent == "speeding"
                and root_situation.speed_excess_lower_kmh is not None
                and root_situation.speed_excess_upper_kmh is not None
            ):
                lower_word = "tu" if root_situation.speed_excess_lower_inclusive else "tren"
                upper_word = "den" if root_situation.speed_excess_upper_inclusive else "duoi"
                focused_query = (
                    f"{focused_query} vuot toc do {lower_word} "
                    f"{root_situation.speed_excess_lower_kmh:g} km/h {upper_word} "
                    f"{root_situation.speed_excess_upper_kmh:g} km/h"
                )
            elif (
                issue.profile_intent == "speeding"
                and root_situation.speed_excess_lower_kmh is not None
            ):
                lower_word = "tu" if root_situation.speed_excess_lower_inclusive else "tren"
                focused_query = (
                    f"{focused_query} vuot toc do {lower_word} "
                    f"{root_situation.speed_excess_lower_kmh:g} km/h"
                )
            policy = resolve_leaf_policy(
                intent=issue.profile_intent,
                vehicle_type=vehicle,
                query=focused_query,
                situation=root_situation,
            )
            return PlannedIssue(
                issue.issue_id,
                issue.action,
                issue.family,
                issue.mode,
                focused_query if policy.disposition == "answer" else None,
                blocking_slots=policy.missing_slots,
                profile_intent=issue.profile_intent,
                evidence_profile_id=policy.evidence_profile_id,
                disposition=policy.disposition,
                clarification_key=policy.clarification_key,
                policy_reason_code=policy.reason_code,
            )

        cases = tuple(
            AnswerCase(case_id, label, vehicle, case_issues)
            for case_id, label, vehicle in vehicle_cases
            if (case_issues := tuple(
                planned for issue in issues
                if (planned := case_issue(issue, label=label, vehicle=vehicle)).disposition != "not_applicable"
            ))
        )
        return LegalAnswerPlan("branch_cases", issues=issues, cases=cases, reason_codes=("shared_vehicle_axis",))
    return LegalAnswerPlan("direct", issues=issues, reason_codes=("procedure_or_direct",))
