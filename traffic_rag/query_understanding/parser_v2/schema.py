"""Typed, immutable output contract for the isolated Parser V2."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


PARSER_VERSION = "2.0.0-alpha.1"


class QueryType(StrEnum):
    NATURAL = "natural"
    EXACT_CITATION = "exact_citation"
    VALIDITY = "validity"
    MIXED = "mixed"
    NON_LEGAL = "non_legal"


class Intent(StrEnum):
    SPEEDING = "speeding"
    ALCOHOL = "alcohol"
    RED_LIGHT = "red_light"
    HELMET = "helmet"
    PASSENGER_LIMIT = "passenger_limit"
    DRIVER_LICENSE = "driver_license"
    WRONG_WAY = "wrong_way"
    TURN_SIGNAL = "turn_signal"
    EXPRESSWAY = "expressway"
    VEHICLE_INSPECTION = "vehicle_inspection"
    EMISSIONS_INSPECTION = "emissions_inspection"
    PRIORITY_VEHICLES = "priority_vehicles"
    PEDESTRIAN = "pedestrian"
    OWNERSHIP_TRANSFER = "ownership_transfer"
    LEGAL_RULE = "legal_rule"
    UNKNOWN = "unknown"


class Assertion(StrEnum):
    OCCURRED = "occurred"
    DENIED = "denied"
    HYPOTHETICAL = "hypothetical"
    QUOTED = "quoted"
    RULE_QUESTION = "rule_question"
    UNKNOWN = "unknown"


class QuantityKind(StrEnum):
    SPEED_ACTUAL = "speed_actual"
    SPEED_LIMIT = "speed_limit"
    SPEED_EXCESS = "speed_excess"
    ALCOHOL = "alcohol"
    PASSENGER_COUNT = "passenger_count"
    VEHICLE_AGE = "vehicle_age"
    CONSUMPTION_COUNT = "consumption_count"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class SourceSpan:
    start: int
    end: int
    text: str

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError("invalid source span")

    @classmethod
    def from_text(cls, source: str, start: int, end: int) -> "SourceSpan":
        return cls(start=start, end=end, text=source[start:end])


@dataclass(frozen=True, slots=True)
class ProvenancedValueV2:
    """A canonical extracted value paired with its original-query evidence."""

    value: str
    source_span: SourceSpan


@dataclass(frozen=True, slots=True)
class AssertionEvidenceV2:
    """The source expression that establishes an issue assertion state."""

    assertion: Assertion
    source_span: SourceSpan


@dataclass(frozen=True, slots=True)
class LegalLocationV2:
    document_number: str | None = None
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    spans: tuple[SourceSpan, ...] = ()


@dataclass(frozen=True, slots=True)
class QuantityV2:
    kind: QuantityKind
    source_span: SourceSpan
    value: float | None = None
    lower: float | None = None
    upper: float | None = None
    lower_inclusive: bool | None = None
    upper_inclusive: bool | None = None
    unit: str | None = None
    derived_from: tuple[SourceSpan, ...] = ()

    def __post_init__(self) -> None:
        scalar = self.value is not None
        interval = self.lower is not None or self.upper is not None
        if scalar == interval:
            raise ValueError("quantity must be exactly one scalar or interval")
        if self.lower is not None and self.upper is not None and self.lower > self.upper:
            raise ValueError("quantity lower bound exceeds upper bound")


@dataclass(frozen=True, slots=True)
class IssueV2:
    issue_id: str
    intent: Intent
    assertion: Assertion
    source_span: SourceSpan
    actors: tuple[str, ...] = ()
    vehicles: tuple[str, ...] = ()
    quantities: tuple[QuantityV2, ...] = ()
    conditions: tuple[str, ...] = ()
    exceptions: tuple[str, ...] = ()
    time_context: tuple[str, ...] = ()
    confidence: float = 0.0
    reason_codes: tuple[str, ...] = ()
    intent_span: SourceSpan | None = None
    actor_provenance: tuple[ProvenancedValueV2, ...] = ()
    vehicle_provenance: tuple[ProvenancedValueV2, ...] = ()
    condition_provenance: tuple[ProvenancedValueV2, ...] = ()
    exception_provenance: tuple[ProvenancedValueV2, ...] = ()
    time_context_provenance: tuple[ProvenancedValueV2, ...] = ()
    assertion_evidence: AssertionEvidenceV2 | None = None


@dataclass(frozen=True, slots=True)
class ParseResultV2:
    version: str
    query_type: QueryType
    legal_location: LegalLocationV2 | None
    issues: tuple[IssueV2, ...]
    global_context: tuple[tuple[str, Any], ...] = ()
    confidence: float = 0.0
    warnings: tuple[str, ...] = ()
    clarification_slots: tuple[str, ...] = ()

    def context_dict(self) -> dict[str, Any]:
        return dict(self.global_context)
