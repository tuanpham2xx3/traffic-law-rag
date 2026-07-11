"""RF15 deterministic legal-situation planning contracts."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

PlanAction = Literal["ask_clarification", "branch_scenarios", "proceed_with_caveat", "refuse_insufficient_source"]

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
    missing_slots: tuple[str, ...] = ()
    conflicting_slots: tuple[str, ...] = ()
    slots: tuple[SlotValue, ...] = ()

@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    label: str
    canonical_order: int
    situation: TrafficSituation
    retrieval_query: str

@dataclass(frozen=True)
class SituationPlan:
    action: PlanAction
    situation: TrafficSituation
    reason_codes: tuple[str, ...] = ()
    scenarios: tuple[Scenario, ...] = ()
    clarification_question: str | None = None
    caveats: tuple[str, ...] = ()
