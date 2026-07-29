"""Deterministic RF15 query assessment shared by API intake and runtime."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from traffic_rag.query_understanding.rf15_multi_planner import build_legal_answer_plan
from traffic_rag.query_understanding.rf15_planner import extract_situation, plan_situation
from traffic_rag.query_understanding.rf15_scope_policy import (
    LEGAL_CLAIM_TERMS,
    classify_legal_scope,
)
from traffic_rag.runtime.rf15_rollout import RF15CandidateEligibility


RF15_QUERY_ASSESSMENT_SCHEMA_VERSION = "rf15-query-assessment-v1"


@dataclass(frozen=True, slots=True)
class RF15QueryAssessment:
    eligibility: RF15CandidateEligibility
    multi_plan_decision: str
    situation_plan_action: str
    scope_classification: str
    scope_disposition: str | None
    scope_reason_code: str
    issue_count: int
    case_count: int
    answer_leaf_count: int
    policy_leaf_count: int
    evidence_profile_count: int

    def to_safe_dict(self) -> dict[str, Any]:
        """Return aggregate planner facts without query or identity material."""
        return {
            "schema_version": RF15_QUERY_ASSESSMENT_SCHEMA_VERSION,
            "candidate_eligible": self.eligibility.candidate_eligible,
            "eligibility_reasons": list(self.eligibility.rejection_reasons),
            "protected_bypass": self.eligibility.protected_bypass,
            "provider_budget_reserved": self.eligibility.provider_budget_reserved,
            "multi_plan_decision": self.multi_plan_decision,
            "situation_plan_action": self.situation_plan_action,
            "scope_classification": self.scope_classification,
            "scope_disposition": self.scope_disposition,
            "scope_reason_code": self.scope_reason_code,
            "issue_count": self.issue_count,
            "case_count": self.case_count,
            "answer_leaf_count": self.answer_leaf_count,
            "policy_leaf_count": self.policy_leaf_count,
            "evidence_profile_count": self.evidence_profile_count,
        }


def assess_rf15_query(
    query: str,
    *,
    max_scenarios: int = 2,
    max_candidate_leaves: int = 4,
    provider_budget_reserved: bool = True,
) -> RF15QueryAssessment:
    """Classify the bounded reviewed/policy scope before cohort assignment.

    Exact-citation and validity requests stay on their protected route. A
    legal-looking but unreviewed request remains eligible for RF15's
    fail-closed policy terminal; it is not eligible for an evidentiary answer.
    Non-legal traffic conversation stays with the control runtime.
    """
    situation = extract_situation(query)
    multi_plan = build_legal_answer_plan(
        query,
        assisted_vehicle_type=situation.vehicle_type,
    )
    situation_plan = plan_situation(
        query,
        max_scenarios=max_scenarios,
        situation_override=situation,
    )
    protected_bypass = multi_plan.decision in {"bypass", "refuse"}
    scope = classify_legal_scope(
        query=query,
        violation_type=situation.violation_type,
        issue_count=len(multi_plan.issues),
        bypass=multi_plan.decision == "bypass",
        plan_action=situation_plan.action,
    )

    answer_leaves = tuple(
        issue
        for case in multi_plan.cases
        for issue in case.issues
        if issue.disposition == "answer"
    )
    policy_leaves = tuple(
        issue
        for case in multi_plan.cases
        for issue in case.issues
        if issue.disposition != "answer"
    )
    profiles = {
        str(issue.evidence_profile_id)
        for case in multi_plan.cases
        for issue in case.issues
        if issue.evidence_profile_id
    }
    folded = strip_vietnamese_accents(query)
    legal_looking = bool(
        situation.violation_type
        or multi_plan.issues
        or any(term in folded for term in LEGAL_CLAIM_TERMS)
    )
    recognized_action = any(issue.profile_intent for issue in multi_plan.issues)
    policy_terminal = scope.disposition == "unsupported_scope"
    reviewed_scope = bool(
        not protected_bypass
        and legal_looking
        and (
            recognized_action
            or multi_plan.decision == "branch_cases"
            or situation_plan.action == "branch_scenarios"
            or policy_terminal
        )
    )
    planner_ready = bool(
        policy_terminal
        or recognized_action
        or multi_plan.decision == "branch_cases"
        or situation_plan.action == "branch_scenarios"
    )
    execution_leaf_count = len(answer_leaves) + len(policy_leaves)
    if not multi_plan.cases and recognized_action:
        execution_leaf_count = max(1, len(multi_plan.issues))
    within_contract_bounds = (
        1 <= int(max_candidate_leaves) <= 16
        and execution_leaf_count <= int(max_candidate_leaves)
        and len(multi_plan.issues) <= int(max_candidate_leaves)
    )
    eligibility = RF15CandidateEligibility(
        reviewed_scope=reviewed_scope,
        protected_bypass=protected_bypass,
        planner_ready=planner_ready,
        within_contract_bounds=within_contract_bounds,
        provider_budget_reserved=bool(provider_budget_reserved),
    )
    return RF15QueryAssessment(
        eligibility=eligibility,
        multi_plan_decision=multi_plan.decision,
        situation_plan_action=situation_plan.action,
        scope_classification=scope.classification,
        scope_disposition=scope.disposition,
        scope_reason_code=scope.reason_code,
        issue_count=len(multi_plan.issues),
        case_count=len(multi_plan.cases),
        answer_leaf_count=len(answer_leaves),
        policy_leaf_count=len(policy_leaves),
        evidence_profile_count=len(profiles),
    )
