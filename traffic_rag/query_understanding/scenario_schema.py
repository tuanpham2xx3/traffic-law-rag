"""Typed schemas for deterministic scenario parsing."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


CONFIDENCE_HIGH = "high"
CONFIDENCE_MEDIUM = "medium"
CONFIDENCE_LOW = "low"

QUERY_NATURAL_SCENARIO = "natural_scenario_lookup"
QUERY_EXACT_CITATION = "exact_citation_lookup"
QUERY_VALIDITY = "validity_lookup"
QUERY_MIXED = "mixed"


@dataclass(frozen=True)
class OntologyMatch:
    surface: str
    canonical: str | None
    legal_terms: tuple[str, ...] = ()
    confidence: str = CONFIDENCE_HIGH
    ambiguous: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class LegalIssue:
    issue_id: str
    action: str
    vehicle_type: tuple[str, ...] = ()
    actor: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    exceptions: tuple[str, ...] = ()
    retrieval_query: str = ""
    source_span: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScenarioParseResult:
    query_type: str = QUERY_NATURAL_SCENARIO
    query_date: str | None = None
    vehicle_type: tuple[str, ...] = ()
    actor: tuple[str, ...] = ()
    actions: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    exceptions: tuple[str, ...] = ()
    location_context: tuple[str, ...] = ()
    time_context: tuple[str, ...] = ()
    legal_issues: tuple[str, ...] = ()
    issues: tuple[LegalIssue, ...] = ()
    normalized_terms: tuple[OntologyMatch, ...] = ()
    retrieval_queries: tuple[str, ...] = ()
    confidence: str = CONFIDENCE_MEDIUM
    needs_clarification: bool = False
    missing_fields: tuple[str, ...] = ()
    parser_warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScenarioRoutePlan:
    decision: str
    reason: str
    parse: ScenarioParseResult | None = None
    retrieval_queries: tuple[str, ...] = ()
    delegated_variant: str | None = None
    sanitized_issues: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_runtime_filters(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "decision": self.decision,
            "reason": self.reason,
            "delegated_variant": self.delegated_variant,
            "retrieval_query_count": len(self.retrieval_queries),
        }
        if self.parse is not None:
            payload.update(
                {
                    "query_type": self.parse.query_type,
                    "confidence": self.parse.confidence,
                    "needs_clarification": self.parse.needs_clarification,
                    "missing_fields": list(self.parse.missing_fields),
                    "parser_warnings": list(self.parse.parser_warnings),
                    "vehicle_type": list(self.parse.vehicle_type),
                    "issue_count": len(self.parse.issues),
                    "issues": list(self.sanitized_issues),
                }
            )
        return payload

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        if self.parse is not None:
            payload["parse"] = self.parse.to_dict()
        return payload
