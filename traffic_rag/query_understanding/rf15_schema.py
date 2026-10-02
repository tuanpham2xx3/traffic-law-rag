"""RF15 deterministic legal-situation planning contracts."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

PlanAction = Literal["ask_clarification", "branch_scenarios", "proceed_with_caveat", "refuse_insufficient_source", "unsupported_scope"]
LeafDisposition = Literal["answer", "clarify", "not_applicable", "unsupported_scope"]

@dataclass(frozen=True)
class SlotValue:
    name: str
    value: str | float | None = None
    unit: str | None = None
    extractor: str = "rule"
    confidence: str = "high"
    normalization_error: str | None = None

@dataclass(frozen=True)
class TrafficSituation:
    violation_type: str | None = None
    vehicle_type: str | None = None
    speed_excess_kmh: float | None = None
    actual_speed_kmh: float | None = None
    speed_limit_kmh: float | None = None
    alcohol_value: float | None = None
    alcohol_unit: str | None = None
    speed_excess_lower_kmh: float | None = None
    speed_excess_upper_kmh: float | None = None
    speed_excess_lower_inclusive: bool | None = None
    speed_excess_upper_inclusive: bool | None = None
    missing_slots: tuple[str, ...] = ()
    conflicting_slots: tuple[str, ...] = ()
    slots: tuple[SlotValue, ...] = ()

    @property
    def has_speed_excess(self) -> bool:
        """Whether speed evidence is a scalar or a complete legal range."""
        return self.speed_excess_kmh is not None or (
            self.speed_excess_lower_kmh is not None and self.speed_excess_upper_kmh is not None
        )

@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    label: str
    canonical_order: int
    situation: TrafficSituation
    retrieval_query: str
    evidence_profile_id: str | None = None

@dataclass(frozen=True)
class SituationPlan:
    action: PlanAction
    situation: TrafficSituation
    reason_codes: tuple[str, ...] = ()
    scenarios: tuple[Scenario, ...] = ()
    clarification_question: str | None = None
    caveats: tuple[str, ...] = ()


@dataclass(frozen=True)
class PlannedIssue:
    """Policy decision and deterministic query for one decomposed legal issue."""
    issue_id: str
    action: str
    family: str
    mode: Literal["direct", "branch_common_vehicle", "clarify", "procedure_direct", "bypass", "refuse"]
    retrieval_query: str | None
    blocking_slots: tuple[str, ...] = ()
    evidence_profile_id: str | None = None
    profile_intent: str | None = None
    disposition: LeafDisposition = "answer"
    clarification_key: str | None = None
    policy_reason_code: str | None = None


@dataclass(frozen=True)
class AnswerCase:
    case_id: str
    label: str
    vehicle_type: str
    issues: tuple[PlannedIssue, ...]


@dataclass(frozen=True)
class LegalAnswerPlan:
    decision: Literal["bypass", "direct", "branch_cases", "clarify", "refuse"]
    issues: tuple[PlannedIssue, ...] = ()
    cases: tuple[AnswerCase, ...] = ()
    reason_codes: tuple[str, ...] = ()
    plan_version: str = "rf15-mi-v1"


@dataclass(frozen=True)
class LeafProvenance:
    case_id: str
    issue_id: str
    query_sha256: str
    retrieval_trace_id: str
    citation_ids: tuple[str, ...]
    source_verdict: str
    verifier_pass: bool
    evidence_profile_id: str | None = None
    required_action: str | None = None
    action_evidence_verdict: str | None = None
    failure_subclass: str | None = None
    disposition: LeafDisposition = "answer"
